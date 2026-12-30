"""Exercise delivery through the CLI on real marker-free consumer installs."""

import json
import sys

import pytest

from cli.apply_preset import preview_preset
from cli.govkit import main
from cli.pack_loading import bundled_catalog
from cli.preset_install import apply_setup, preview_setup


@pytest.fixture(scope="module")
def catalog():
    return bundled_catalog()


def install(target, catalog, preset="spec-driven", **options):
    choices = dict(
        repository="orders",
        agent="claude-code",
        project_type="api",
        stack="python-fastapi",
        ci="github",
    )
    selection = preview_preset(preset, catalog=catalog, **{**choices, **options})
    apply_setup(preview_setup(target, selection))


@pytest.fixture
def run(monkeypatch, capsys, tmp_path):
    def invoke(*args, code=0):
        marker = tmp_path / ".govkit/marker.json"
        prior = marker.read_bytes() if marker.exists() else None
        monkeypatch.setattr(sys, "argv", ["govkit", *args, "--target", str(tmp_path)])
        try:
            main()
            status = 0
        except SystemExit as exc:
            status = exc.code
        out, err = capsys.readouterr()
        assert status == code, (out, err)
        assert (marker.read_bytes() if marker.exists() else None) == prior
        return out + err

    return invoke


@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
def test_marker_free_feature_and_fix(tmp_path, catalog, run, preset):
    install(tmp_path, catalog, preset)
    run("validate")
    run("conform")
    for cmd in [("validate",), ("init", "checkout"), ("fix", "init", "checkout-defect")]:
        assert "override" in run(*cmd, "--level", "3", code=1)
    history = tmp_path / ".govkit/installation.json"
    initial = history.read_bytes()
    run("init", "checkout", "--starter", "backend")
    assert history.read_bytes() == initial
    assert (tmp_path / "features/checkout/acceptance.feature").is_file()
    run("validate", code=1)
    assert "feature:eval-criteria[checkout]" in run("conform", code=1)
    (tmp_path / "features/checkout").rename(tmp_path / "draft")
    run("fix", "init", "checkout-defect")
    assert "checkout-defect" in run("validate", code=1)
    assert "checkout-defect" in run("conform", code=1)


@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
def test_calibration_survives_upgrade_and_ages_after_stack_change(
    tmp_path, catalog, run, preset, monkeypatch
):
    import yaml

    from cli.pack_store import verify_lock

    install(tmp_path, catalog, preset, agent="claude-code")
    root = tmp_path / ".govkit"
    profile = root / "profile.yaml"
    profile.write_text("# Orders service\n" + profile.read_text())
    document = tmp_path / "docs/backend/architecture/TECH_STACK.md"
    document.write_text("Reviewed team version\n")
    assert "authority: none" in run("doctor", code=1)
    assert "9 step(s)" in run("calibrate", "--non-interactive")
    checklist = (tmp_path / "GOVKIT_CALIBRATION_CHECKLIST.md").read_text()
    assert "marker.json" not in checklist and ".govkit/profile.yaml" in checklist
    record = root / "calibration.json"
    assert not record.exists()
    monkeypatch.setattr("builtins.input", lambda _: "q")
    run("calibrate")
    assert not record.exists()
    monkeypatch.setattr("builtins.input", lambda _: "y")
    run("calibrate")
    previous = record.read_bytes()
    assert len(json.loads(previous)["decisions"]) == 9
    history = root / "installation.json"
    calibrated = json.loads(history.read_bytes())
    assert calibrated["files"][".govkit/calibration.json"]["restoration"] == "preserve"
    run("upgrade")
    upgraded = json.loads(history.read_bytes())
    assert upgraded["installation_id"] == calibrated["installation_id"]
    assert upgraded["files"]["docs/backend/architecture/TECH_STACK.md"]["observed_edit"]
    assert upgraded["files"][".govkit/profile.yaml"]["restoration"] == "preserve"
    assert "D023" not in run("doctor", code=1)
    run("stack", "apply", "python-dbt", code=1)
    assert "stale" in run("stack", "apply", "go-gin")
    assert profile.read_text().startswith("# Orders service\n")
    assert "D023" in run("doctor", code=1)
    assert record.read_bytes() == previous
    assert document.read_text() == "Reviewed team version\n"
    assert yaml.safe_load((root / "skill_context.yaml").read_bytes())["stack"]["id"] == "go-gin"
    assert verify_lock(tmp_path).ready
    inventory = json.loads(run("extension", "list", "--installed", "--json"))
    assert inventory["ready"]
    assert ("llm-application" in {e["id"] for e in inventory["extensions"]}) == (preset == "genai")
    run("calibrate")
    assert "D023" not in run("doctor", code=1)


@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
def test_reviewed_evaluations_across_upgrade(tmp_path, catalog, run, preset, monkeypatch):
    import hashlib
    import subprocess

    from cli import baseline_drift, version
    from tests.test_evidence_report import _junit, _measured, _report
    from tests.test_shared_evaluation import EXPECTED, fixture
    from tests.test_validate import make_l5_feature

    install(tmp_path, catalog, preset)
    name = EXPECTED["package"]
    folder = tmp_path / "features" / name
    make_l5_feature(folder)
    with (folder / "nfrs.md").open("a") as nfrs:
        nfrs.write("\n## Repository Scope\nOrders API\n## Out of scope\nBilling\n")
    criteria = folder / "eval_criteria.yaml"
    for case, expected in EXPECTED["cases"].items():
        raw = fixture(case)
        assert hashlib.sha256(raw).hexdigest() == expected["sha256"]
        criteria.write_bytes(raw)
        ready = expected["ready"]
        needs_pack = preset == "spec-driven" and case in ("probabilistic", "mixed")
        code = 0 if ready and not needs_pack else 1
        output = run("validate", "--feature", name, code=code)
        if needs_pack:
            assert "llm-evaluation" in output
        report = json.loads(run("conform", "--json", code=code))
        checks = {
            item["id"].split("[")[0]: item
            for item in report["results"]
            if item["id"].startswith("feature:")
        }
        assert len(checks) == (12 if preset == "genai" else 7)
        assert checks["feature:eval-criteria"]["state"].lower() == ("fail" if code else "pass")
        assert not checks["feature:eval-prediction"]["required"]
        assert criteria.read_bytes() == raw
        index = baseline_drift.index(name, None, raw)
        assert (sorted(index) == sorted(expected["ids"])) if ready else index is None

    case = "mixed" if preset == "genai" else "deterministic"
    raw = fixture(case)
    criteria.write_bytes(raw)
    ids = EXPECTED["cases"][case]["ids"]
    _junit(tmp_path, [("test_fast", "pass", None), ("test_secure", "pass", None)])

    def measured(fail=None):
        results = []
        for key in ids:
            m = EXPECTED["measurements"][key.split(":")[-1]]
            results.append(
                dict(
                    requirement_id=key,
                    metric=m["metric"],
                    unit=m["unit"],
                    value=m["fail" if key == fail else "pass"],
                )
            )
        _measured(tmp_path, *results)

    assert _report(tmp_path, name)["outcome"] == "INCONCLUSIVE"
    for key in ids:
        measured(key)
        assert _report(tmp_path, name)["outcome"] == "FAIL"
    measured()
    # Use a real tree for the provenance comparison. An actual upgrade changes
    # the tree even when every criterion and every result file stays identical.
    for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "Reviewed orders"]):
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=GovKit",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "core.hooksPath=/dev/null",
                *args,
            ],
            cwd=tmp_path,
            check=True,
        )
    run("evidence", "--record")
    before = json.loads(run("evidence", "--feature", name, "--json"))
    assert before["outcome"] == "PASS", before["results"]
    assert [
        r["requirement_id"] for r in before["results"] if "#evaluation:" in r["requirement_id"]
    ] == ids
    record = tmp_path / "govkit-evidence-record.json"
    recorded = record.read_bytes()
    from packaging.version import Version

    current = Version(version.GOVKIT_VERSION)
    upgrade = f"{current.major}.{current.minor}.{current.micro + 1}"
    monkeypatch.setattr(version, "GOVKIT_VERSION", upgrade)
    run("upgrade")
    assert (
        json.loads((tmp_path / ".govkit/pack-lock.json").read_bytes())["govkit_version"] == upgrade
    )
    assert criteria.read_bytes() == raw and record.read_bytes() == recorded
    after = json.loads(run("evidence", "--feature", name, "--json", code=1))
    assert after["provenance"]["state"] == "stale"
    assert [r["requirement_id"] for r in after["results"]] == [
        r["requirement_id"] for r in before["results"]
    ]
    assert set(baseline_drift.index(name, None, criteria.read_bytes())) == set(ids)


def test_genai_inherits_spec_and_requires_preflight_and_topology(tmp_path, catalog, run):
    from tests.test_shared_evaluation import fixture
    from tests.test_validate import make_l5_feature

    install(tmp_path, catalog, "genai")
    folder = tmp_path / "features/cancel-order"
    make_l5_feature(folder)
    with (folder / "nfrs.md").open("a") as nfrs:
        nfrs.write("\n## Repository Scope\nOrders API\n## Out of scope\nBilling\n")
    criteria = folder / "eval_criteria.yaml"
    criteria.write_bytes(fixture("mixed"))
    run("validate")
    for path, check in [
        ("acceptance.feature", "completeness"),
        ("architecture_preflight.md", "l5-preflight-sections"),
    ]:
        artifact = folder / path
        original = artifact.read_bytes()
        artifact.unlink()
        assert check in run("validate", "--feature", folder.name, code=1)
        assert "FAIL" in run("conform", code=1)
        artifact.write_bytes(original)
    criteria.write_bytes(fixture("mixed").replace(b"multi_agent: false", b"multi_agent: true"))
    assert "agent-topology-exists" in run("validate", "--feature", folder.name, code=1)
    criteria.write_bytes(fixture("mixed"))
    experiment = folder / "experiments.yaml"
    experiment.write_text("kind: a\nkind: b\n")
    assert "invalid-record" in run("validate", code=1)
    assert "invalid-record" in run("conform", code=1)
    experiment.unlink()
    (tmp_path / "governance/approval_policy.yaml").write_text("invalid: [")
    assert "approval" in run("validate", code=1)
    assert "approval" in run("conform", code=1)


@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
@pytest.mark.parametrize("authority", [False, True])
def test_reporting_never_substitutes_for_authority(
    tmp_path, catalog, run, monkeypatch, preset, authority
):
    import yaml

    from cli import pdg_client
    from cli.authority_check import PdgUnreachable
    from tests.test_cmd_verify_contract import _add_commitment

    calls = []

    def unreachable(*args, **kwargs):
        calls.append(args)
        raise PdgUnreachable("offline")

    monkeypatch.setattr(pdg_client, "fetch_status", unreachable)
    monkeypatch.setenv("GOVKIT_PDG_URL", "https://pdg.invalid")
    monkeypatch.delenv("GOVKIT_PDG_TOKEN", raising=False)
    install(tmp_path, catalog, preset, agent="codex", pdg=not authority, pdg_authority=authority)
    source = "pdg" if authority else "none"
    context = tmp_path / ".govkit/skill_context.yaml"
    assert yaml.safe_load(context.read_bytes())["authority"]["source"] == source
    assert f"authority: {source}" in run("doctor")
    guidance = (tmp_path / "AGENTS.md").read_text()
    assert ".govkit/profile.yaml" in guidance and "marker.json" not in guidance
    skills = list((tmp_path / ".agents/skills").glob("*/SKILL.md"))
    assert skills
    assert any("authority.source" in skill.read_text() for skill in skills)
    for skill in skills:
        assert ".govkit/marker.json" not in skill.read_text()
    assert not (tmp_path / "commitments").exists()
    assert not (tmp_path / ".govkit/tokens").exists()
    run("upgrade")
    assert not calls
    _add_commitment(tmp_path, "orders")
    contract = tmp_path / "commitments/orders/contract.json"
    commands = [
        ("verify-authority", "--contract", str(contract), "--commitment", "cmt-orders"),
        ("verify-contract",),
    ]
    for args in commands:
        if not authority:
            assert "not applicable" in run(*args)
            assert "--require-authority" in run(*args, "--enforce", "--require-authority", code=1)
        else:
            result = run(*args, "--enforce", "--require-authority", code=1)
            assert "unverified" in result.lower() or "UNKNOWN" in result
    assert not calls
    if authority:
        monkeypatch.setenv("GOVKIT_PDG_TOKEN", "read-only-test-value")
        for args in commands:
            result = run(*args, "--enforce", "--require-authority", code=1)
            assert "read-only-test-value" not in result
        assert len(calls) == 2
        context.write_text(context.read_text().replace("source: pdg", "source: none"))
        assert "D021" in run("doctor")
        run("calibrate", "--non-interactive")
        assert "D021" not in run("doctor")
        (tmp_path / ".govkit/marker.json").write_text('{"level":"4","authority":{"source":"none"}}')
        for args in commands:
            assert "conflicting" in run(*args, "--enforce", "--require-authority", code=2)
        assert "unknown" in run("doctor", code=1)
        assert len(calls) == 2


@pytest.mark.parametrize(
    "damage", ["profile.yaml", "pack-lock.json", "resolution.json", "resource"]
)
def test_incomplete_install_never_downgrades(tmp_path, catalog, run, damage):
    install(tmp_path, catalog, "genai", pdg_authority=True)
    root = tmp_path / ".govkit"
    if damage == "resource":
        next((root / "packs").glob("*/**/starter_backend_l5/nfrs.md")).write_text("changed")
    else:
        (root / damage).unlink()

    def snapshot():
        return {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    before = snapshot()
    for args in [
        ("init", "checkout"),
        ("fix", "init", "checkout"),
        ("validate",),
        ("validate", "--level", "3"),
        ("validate", "--only", "experiments"),
        ("doctor",),
        ("calibrate", "--non-interactive"),
        ("stack", "apply", "go-gin"),
        ("upgrade", "--force"),
        ("evidence", "--record"),
        ("extension", "list", "--installed"),
        ("conform",),
    ]:
        run(*args, code=1)
    run("verify-contract", "--require-authority", "--enforce", code=2)
    assert snapshot() == before


@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
def test_preserve_existing_records_policy_and_custom_controls(tmp_path, catalog, run, preset):
    from cli.pack_store import verified_lock_document
    from tests.test_capability_packs import profile
    from tests.test_extensions import _write_valid_extension

    accepted = profile(["llm-evaluation"], agent="claude-code", checks=["llm-exact-match"])
    install(tmp_path, catalog, preset, current=accepted, repository="service")
    path = tmp_path / ".govkit/profile.yaml"
    source = path.read_bytes()
    # Left by an earlier readiness skill. GovKit neither checks nor deletes it.
    record = tmp_path / ".govkit/tokens/cancel.json"
    record.parent.mkdir()
    record.write_text("{}")
    assert ".govkit/tokens" not in run("doctor", code=1)
    policy = tmp_path / "governance/approval_policy.yaml"
    policy.write_text("# Existing approval policy\n" + policy.read_text())
    original = policy.read_bytes()
    run("upgrade")
    assert path.read_bytes() == source and record.read_text() == "{}"
    assert policy.read_bytes() == original
    assert "llm-exact-match" in verified_lock_document(tmp_path)["required_checks"]
    assert "llm-exact-match" in run("conform", code=1)
    ext = _write_valid_extension(tmp_path)
    (ext / "docs/SAMPLE.md").unlink()
    assert "sample-ext" in run("validate", "--strict", code=1)


@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
def test_trusted_gate_checks_baseline_and_current_authority(
    tmp_path, catalog, run, preset, monkeypatch
):
    from cli import pdg_client
    from tests.test_cmd_verify_contract import FEATURE, bind_baseline

    install(tmp_path, catalog, preset, pdg_authority=True)
    bind_baseline(tmp_path, monkeypatch)
    flags = ("--repository", "acme/app", "--enforce", "--require-authority")
    assert "equal to their baseline" in run("verify-contract", *flags)
    args = (
        "verify-authority",
        "--contract",
        str(tmp_path / "commitments/send-approval/contract.json"),
        "--commitment",
        "cmt-1",
        *flags,
    )
    assert "authorized" in run(*args)
    acceptance = tmp_path / "features/response-approval/acceptance.feature"
    acceptance.write_text(
        FEATURE + "\n    @scenario:another\n    Scenario: Another\n      Given a thing\n"
    )
    assert "NOT equal" in run("verify-contract", *flags, code=1)
    acceptance.write_text(FEATURE)
    monkeypatch.setattr(pdg_client, "fetch_status", lambda *args, **kwargs: None)
    assert "NOT AUTHORIZED" in run(*args, code=1)
    run("verify-contract", *flags, code=1)


def test_incomplete_marker_cannot_downgrade_validation(tmp_path, run):
    root = tmp_path / ".govkit"
    root.mkdir()
    (root / "marker.json").write_text('{"agent":"codex","options":{"type":"api"}}')
    assert "missing legacy marker level" in run("validate", code=1)
    assert "missing legacy marker level" in run("upgrade", "--force", code=1)
    assert not (tmp_path / "AGENTS.md").exists()


def test_invalid_settings_do_not_print_profile_contents(tmp_path, catalog, run):
    install(tmp_path, catalog, pdg_authority=True)
    profile = tmp_path / ".govkit/profile.yaml"
    profile.write_text(profile.read_text().replace("source: pdg", "source: private-test-value"))
    output = run("verify-contract", "--require-authority", "--enforce", code=2)
    assert "private-test-value" not in output
    assert "private-test-value" not in run("doctor", code=1)
