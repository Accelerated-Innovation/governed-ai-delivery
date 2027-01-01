"""Fresh public installs and replay of actual pre-refactor files, including setup ownership."""

import json
from pathlib import Path

import pytest

from cli import paths, version
from cli.agent_layout import AGENT_LAYOUTS
from cli.installation import RECEIPT, encode_receipt, read_receipt
from cli.pack_store import verify_lock
from tests.agent_reference import AGENTS, PRESETS, observe_preset, observe_setup
from tests.preset_reference import _run
from tests.test_unapply import actions, preview, put, snapshot
from tests.test_unapply_execute import execute

BASELINE = json.loads(
    (Path(__file__).parent / "fixtures/agent-compatibility-0.29.0.json").read_bytes()
)


@pytest.mark.parametrize("agent", AGENTS)
def test_setup_bytes_and_receipt(tmp_path, agent, monkeypatch):
    # Receipts and locks stamp this field. Compare the same inputs across CLI releases.
    monkeypatch.setattr(version, "GOVKIT_VERSION", BASELINE["version"])
    skill, receipt = observe_setup(tmp_path, agent, _run)
    assert skill == BASELINE["setup_skill"]
    assert receipt == BASELINE["setup_receipts"][agent]


@pytest.mark.e2e
@pytest.mark.parametrize("agent", AGENTS)
@pytest.mark.parametrize("preset", PRESETS)
def test_fresh_preset_matches_wheel(tmp_path, agent, preset, monkeypatch):
    monkeypatch.setattr(version, "GOVKIT_VERSION", BASELINE["version"])
    assert (
        observe_preset(tmp_path / "orders", agent, preset, _run)
        == BASELINE["presets"][agent][preset]
    )


def restore_setup(root, agent):
    receipt = BASELINE["setup_receipts"][agent].encode()
    record = read_receipt(receipt)
    (path,) = record["files"]
    put(root, RECEIPT, receipt)
    put(root, path, BASELINE["setup_skill"].encode()).chmod(record["files"][path]["installed_mode"])
    return path


@pytest.mark.parametrize("agent", AGENTS)
def test_frozen_setup_is_still_removable(tmp_path, agent):
    skill = restore_setup(tmp_path, agent)
    plan = preview(tmp_path)
    assert plan.document["agents"] == [agent]
    assert actions(plan)[skill] == "remove"


def test_frozen_lock_and_receipt_replay_offline(tmp_path, monkeypatch):
    for name, content in BASELINE["manual_install"].items():
        put(tmp_path, name, content.encode())
    receipt = read_receipt((tmp_path / RECEIPT).read_bytes())
    for name, entry in receipt["files"].items():
        (tmp_path / name).chmod(entry["installed_mode"])
    monkeypatch.setattr(paths, "AGENTS_DIR", tmp_path / "no-agents")
    monkeypatch.setattr(paths, "EXTENSION_PACKS_DIR", tmp_path / "no-packs")
    before = snapshot(tmp_path)
    verification = verify_lock(tmp_path)
    assert verification.ready, verification.decisions
    plan = preview(tmp_path)
    assert actions(plan)[".agents/skills/sample-help/SKILL.md"] == "remove"
    assert snapshot(tmp_path) == before


@pytest.fixture(params=["first", "last"])
def shared_path(request, monkeypatch):
    from cli import unapply_inventory

    extra = {"test-agent": AGENT_LAYOUTS["codex"]}
    originals = dict(AGENT_LAYOUTS)
    layouts = extra | originals if request.param == "first" else originals | extra
    monkeypatch.setattr(unapply_inventory, "AGENT_LAYOUTS", layouts)


@pytest.mark.parametrize("preset", [False, True])
def test_codex_setup_ownership_is_independent_of_registration_order(tmp_path, shared_path, preset):
    skill = restore_setup(tmp_path, "codex")
    team = put(tmp_path, "AGENTS.md", b"Team instructions\r\n")
    extra = put(tmp_path, ".agents/skills/team/SKILL.md", b"team")
    if preset:
        status, output = _run(
            tmp_path,
            "apply",
            "--agent",
            "codex",
            "--preset",
            "spec-driven",
            "--type",
            "api",
            "--stack",
            "python-fastapi",
            "--ci",
            "github",
        )
        assert status == 0, output
    plan = preview(tmp_path)
    assert plan.document["agents"] == ["codex"]
    assert [op["action"] for op in plan.document["operations"] if op["path"] == skill] == ["remove"]
    execute(tmp_path)
    assert not (tmp_path / skill).exists()
    assert team.read_bytes() == b"Team instructions\r\n"
    assert extra.read_bytes() == b"team"


def test_shared_setup_requires_unambiguous_receipt(tmp_path, monkeypatch):
    from cli import unapply_inventory

    skill = restore_setup(tmp_path, "codex")
    record = read_receipt((tmp_path / RECEIPT).read_bytes())
    record["agents"] = ["codex", "copilot"]
    (tmp_path / RECEIPT).write_bytes(encode_receipt(record))
    # Simulate two valid IDs claiming the same setup path in one receipt.
    monkeypatch.setattr(
        unapply_inventory, "AGENT_LAYOUTS", {**AGENT_LAYOUTS, "copilot": AGENT_LAYOUTS["codex"]}
    )
    plan = preview(tmp_path, ready=False)
    assert plan.document["diagnostics"] == [
        f"{skill} — Setup ownership conflicts with the installation receipt."
    ]
