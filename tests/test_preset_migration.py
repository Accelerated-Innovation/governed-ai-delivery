"""Exercise the full preset migration against actual level installations."""

import json
import os

import pytest

from cli import migration_store
from cli.conformance import inspect_repository
from cli.migration import apply_migration, preview_migration, rollback_migration
from cli.project_settings import project_settings
from tests.preset_reference import _run
from tests.test_pack_store import snapshot


def legacy(root, level, agent):
    root.mkdir()
    assert (
        _run(
            root,
            "apply",
            "--level",
            level,
            "--agent",
            agent,
            "--type",
            "api",
            "--stack",
            "python-fastapi",
            "--ci",
            "github",
        )[0]
        == 0
    )
    marker = root / ".govkit/marker.json"
    data = json.loads(marker.read_bytes())
    data["authority"] = {"source": "pdg"}
    marker.write_text(json.dumps(data))
    for path in (
        ".github/workflows/gate.yml",
        ".govkit/calibration.json",
        "ci/github/quality-gate.yml",
        "governance/approval_policy.yaml",
    ):
        file = root / path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text("{}\n")
    return marker


def reviewed(root, preset):
    before = snapshot(root)
    args = ["migrate", "preview", "--preset", preset, "--json"]
    code, output = _run(root, *args)
    assert code == 0, output
    draft = json.loads(output)["proposed_profile"]
    assert draft["authority"]["source"] == "pdg"
    assert not draft["integrations"].get("pdg", {}).get("publishing")
    caps = {c["id"] for c in draft["capabilities"]}
    assert {"pdg-integration", "delivery-assurance", "gherkin-delivery"} <= caps
    assert ("llm-application" in caps) == (preset == "genai")
    assert "skill-oriented-agent-architecture" not in caps
    accepted = root.parent / "accepted.json"
    accepted.write_text(json.dumps(draft))
    proposal = preview_migration(root, profile_path=accepted, preset=preset)
    assert proposal.document["ready"], proposal.document["decisions"]
    assert snapshot(root) == before
    return proposal


@pytest.mark.parametrize(
    "level,agent,preset",
    [("4", "claude-code", "spec-driven"), ("5", "codex", "genai"), ("5", "copilot", "genai")],
)
def test_preserve_legacy_and_rollback(tmp_path, level, agent, preset):
    root = tmp_path / "orders"
    marker = legacy(root, level, agent)
    from tests.test_extensions import _write_valid_extension

    _write_valid_extension(root, "team-extension")
    _write_valid_extension(root, "skill-oriented-agent-architecture")
    original = snapshot(root)
    proposal = reviewed(root, preset)
    args = [
        "migrate",
        "apply",
        "--preset",
        preset,
        "--profile",
        str(proposal.profile_path),
        "--expected-digest",
    ]
    assert _run(root, *args, "0" * 64)[0] == 1
    assert snapshot(root) == original
    code, out = _run(root, *args, proposal.digest, "--json")
    assert code == 0, out
    assert not json.loads(out)["enforcement_parity"]
    assert original.items() <= snapshot(root).items()
    settings = project_settings(root)
    assert settings.delivery and settings.marker["level"] == level
    assert settings.facts.authority["source"] == "pdg"
    assert (root / "ci/github/pdg-authority-gate.yml").exists()
    assert not (root / "ci/github/baseline.yml").exists()
    required = {r.spec.id for r in inspect_repository(root).results if r.spec.required}
    assert {
        "legacy:features",
        "legacy:approval-policy",
        "migration:authority",
        "migration:ci-enforcement",
    } <= required
    raw = marker.read_bytes()
    stamp = marker.stat().st_mtime_ns
    marker.write_text(json.dumps({**settings.marker, "level": "3"}))
    with pytest.raises(ValueError, match="reconcile"):
        project_settings(root)
    marker.write_bytes(raw)
    os.utime(marker, ns=(stamp, stamp))
    edited = root / "ci/github/pdg-authority-gate.yml"
    edited.write_text("my edited gate")
    assert rollback_migration(root, expected_digest=proposal.digest)["rolled_back"]
    assert edited.read_text() == "my edited gate"
    assert original.items() <= snapshot(root).items()
    assert not (root / ".govkit/pack-lock.json").exists()


def test_migration_failure_and_edited_owned_files(tmp_path, monkeypatch):
    root = tmp_path / "orders"
    legacy(root, "4", "codex")
    proposal = reviewed(root, "spec-driven")
    before = snapshot(root)
    stage = migration_store.stage_bytes

    def fail(path, content):
        if path.name == "migration.json":
            raise OSError("interrupted")
        return stage(path, content)

    with monkeypatch.context() as patch:
        patch.setattr(migration_store, "stage_bytes", fail)
        with pytest.raises(ValueError, match="rolled back"):
            apply_migration(proposal)
    assert snapshot(root) == before
    apply_migration(proposal)
    owned = root / ".govkit/migration-source.json"
    owned.write_text(owned.read_text() + "\n")
    with pytest.raises(ValueError):
        rollback_migration(root, expected_digest=proposal.digest)
    assert owned.is_file()


def test_conflicting_model_contract_and_downgrade(tmp_path):
    root = tmp_path / "orders"
    legacy(root, "5", "codex")
    (root / "extensions/llm-application").mkdir(parents=True)
    before = snapshot(root)
    with pytest.raises(ValueError, match="Level 5"):
        preview_migration(root, preset="spec-driven")
    result = preview_migration(root, preset="genai").document
    assert any("extensions/llm-application" in d for d in result["decisions"])
    assert not result["ready"] and snapshot(root) == before
