"""Execution must match the reviewed filesystem transition, including rollback."""

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from cli import unapply_journal
from cli.agent_layout import AGENT_LAYOUTS
from cli.doctor import discover_install_targets
from cli.govkit import main
from cli.installation import LOCK, RECEIPT, RETAINED, encode_receipt, read_receipt
from cli.pack_loading import bundled_catalog
from cli.preset_install import apply_setup
from cli.project_settings import has_profile_state, project_settings
from cli.project_writer import RECOVERY, project_writer
from cli.schema_validation import validate_document
from cli.setup_skill import setup_skill
from cli.unapply import preview_unapply
from cli.unapply_execute import execute_unapply
from cli.unapply_journal import Journal
from tests.test_preset_install import _plan
from tests.test_unapply import GATE, STACK, actions, manual_install, put, snapshot


@pytest.fixture(scope="module")
def catalog():
    return bundled_catalog()


@pytest.fixture(scope="module")
def installed(tmp_path_factory, catalog):
    root = tmp_path_factory.mktemp("real-install")
    put(root, "AGENTS.md", b"Original team text\r\n")
    apply_setup(_plan(root, catalog, agent="codex"))
    return root


@pytest.fixture
def target(tmp_path, installed):
    return shutil.copytree(installed, tmp_path / "service")


@pytest.fixture
def small(tmp_path):
    setup_skill(tmp_path, "codex", preview=False)
    return tmp_path


def execute(root, mode="default", status="completed"):
    plan = preview_unapply(root, mode=mode)
    response = execute_unapply(root, mode=mode, expected_digest=plan.document["digest"])
    validate_document(response, "unapply-result")
    assert response["status"] == status, response
    if status == "completed":
        assert response["committed"] and response["digest"] == plan.document["digest"]
        assert response["receipt_transition"] == plan.document["receipt_transition"]
        assert set(response["applied"]) == {
            path for path, action in actions(plan).items() if action in ("remove", "restore")
        }
    return response


def tree(root):
    return {p: (mode, data) for p, (mode, _, data) in snapshot(root).items()}


def cli(root, monkeypatch, capsys, *args, interactive=False, code=0):
    monkeypatch.setattr(sys, "argv", ["govkit", "unapply", "--target", str(root), *args])
    monkeypatch.setattr(sys.stdin, "isatty", lambda: interactive)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: interactive)
    if code:
        with pytest.raises(SystemExit) as exit:
            main()
        assert exit.value.code == code
    else:
        main()
    return capsys.readouterr().out


@pytest.mark.parametrize("agent", AGENT_LAYOUTS)
@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
def test_exact_project_round_trip(tmp_path, catalog, agent, preset):
    root = tmp_path / "component"
    put(tmp_path, "AGENTS.md", b"parent")
    put(tmp_path, "other/.govkit/marker.json", b"other")
    put(root, ".github/workflows/build.yml", b"jobs: {}\n")
    put(root, "AGENTS.md", b"team\r\n\n").chmod(0o640)
    put(root, "api/AGENTS.md", b"")
    put(root, "tests/test_order.py", b"team code")
    put(root, "features/test/acceptance.feature", b"team work")
    put(root, "docs/backend/architecture/ADR/0001.md", b"decision")
    put(root, "governance/approval_policy.yaml", b"custom policy")
    put(root, ".govkit/tokens/secret", b"not for output")
    (root / "features/empty").mkdir()
    (root / AGENT_LAYOUTS[agent].skills_dir).mkdir(parents=True)
    baseline = snapshot(root)
    setup_skill(root, agent, preview=False)
    apply_setup(_plan(root, catalog, preset, agent=agent))
    plan = preview_unapply(root, mode="include-templates")
    before = snapshot(root)
    outcome = execute(root, "include-templates")
    assert "not for output" not in str(outcome)
    assert (tmp_path / "AGENTS.md").read_bytes() == b"parent"
    assert (tmp_path / "other/.govkit/marker.json").read_bytes() == b"other"
    after = snapshot(root)
    for name, (mode, _, data) in baseline.items():
        assert (after[name][0], after[name][2]) == (mode, data)
    assert set(before) - set(after) == {p for p, a in actions(plan).items() if a == "remove"}
    for name in plan.replacements:
        assert after[name][2] == plan.replacements[name]
    for name, (mode, mtime, data) in before.items():
        if stat.S_ISREG(mode) and name not in outcome["applied"]:
            assert after[name] == (mode, mtime, data)
    execute(root, "include-templates", "no-op")
    assert snapshot(root) == after


@pytest.mark.parametrize("mode", ["include-templates", "forget-templates"])
def test_immediate_and_delayed_are_equivalent(target, mode):
    later = shutil.copytree(target, target.parent / "later")
    execute(target, mode)
    execute(later)
    inactive = snapshot(later)
    assert (later / RETAINED).is_file() and not (later / RECEIPT).exists()
    assert not project_settings(later).delivery
    assert not discover_install_targets(later)
    execute(later, status="no-op")
    assert snapshot(later) == inactive
    execute(later, mode)
    assert tree(later) == tree(target)
    assert not (later / RETAINED).exists()


def test_shared_instructions_and_delayed_edits(target):
    p = target / "AGENTS.md"
    p.write_bytes(b"later prefix\n" + p.read_bytes() + b"another team note\r\n")
    p.chmod(0o640)
    expected_mode = stat.S_IMODE(p.stat().st_mode)
    nested = target / "services/AGENTS.md"
    nested.write_bytes(nested.read_bytes() + b"keep this\n")
    put(target, ".govkit/calibration.json", b"decisions")
    put(target, ".agents/skills/team/SKILL.md", b"team")
    execute(target)
    assert p.read_bytes() == b"later prefix\nOriginal team text\r\nanother team note\r\n"
    assert stat.S_IMODE(p.stat().st_mode) == expected_mode
    assert nested.read_bytes() == b"keep this\n"
    assert (target / ".agents/skills/team/SKILL.md").read_bytes() == b"team"
    assert (target / ".govkit/calibration.json").read_bytes() == b"decisions"
    (target / STACK).write_bytes(b"adopted")
    (target / GATE).unlink()
    put(target, "features/checkout/spec.md", b"feature")
    execute(target, "include-templates")
    assert (target / STACK).read_bytes() == b"adopted"
    assert not (target / GATE).exists()
    assert (target / "features/checkout/spec.md").read_bytes() == b"feature"
    assert (target / ".govkit/calibration.json").read_bytes() == b"decisions"


def test_pending_cleanup_blocks_install_and_forgetting_releases_no_old_claims(target, catalog):
    identity = read_receipt((target / RECEIPT).read_bytes())["installation_id"]
    execute(target)
    before = snapshot(target)
    with pytest.raises(ValueError, match="forget-templates"):
        setup_skill(target, "codex", preview=False)
    with pytest.raises(ValueError, match="include-templates"):
        _plan(target, catalog, agent="codex")
    assert snapshot(target) == before
    execute(target, "forget-templates")
    apply_setup(_plan(target, catalog, agent="codex"))
    active = read_receipt((target / RECEIPT).read_bytes())
    assert active["installation_id"] != identity
    assert active["files"][STACK]["origin"] == "pre-existing"
    execute(target, "include-templates")
    assert (target / STACK).is_file()


@pytest.mark.parametrize("answer", ["", "no", "yes", "Y"])
def test_interactive_confirmation(small, monkeypatch, capsys, answer):
    before = snapshot(small)
    calls = []

    def ask(prompt):
        calls.append(prompt)
        return answer

    monkeypatch.setattr("builtins.input", ask)
    text = cli(small, monkeypatch, capsys, "--execute", interactive=True)
    assert len(calls) == 1 and "Preview digest" in text
    if answer in ("yes", "Y"):
        assert not list(small.iterdir()) and "completed" in text
    else:
        assert snapshot(small) == before and "declined" in text


def test_rebuild_after_prompt_keeps_late_changes(small, monkeypatch, capsys):
    def ask(prompt):
        put(small, ".agents/skills/new/SKILL.md", b"mine")
        return "yes"

    monkeypatch.setattr("builtins.input", ask)
    text = cli(small, monkeypatch, capsys, "--execute", interactive=True, code=1)
    assert "stale" in text and (small / RECEIPT).exists()


def test_json_never_prompts_and_requires_exact_approval(small, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda *_: pytest.fail("unexpected prompt"))
    before = snapshot(small)
    report = json.loads(cli(small, monkeypatch, capsys, "--json"))
    for opts in [("--execute",), ("--expected-digest", report["digest"])]:
        outcome = json.loads(
            cli(small, monkeypatch, capsys, "--json", *opts, interactive=True, code=2)
        )
        validate_document(outcome, "unapply-result")
        assert outcome["status"] == "invalid"
    assert snapshot(small) == before
    outcome = json.loads(
        cli(
            small,
            monkeypatch,
            capsys,
            "--json",
            "--execute",
            "--expected-digest",
            report["digest"],
            interactive=True,
        )
    )
    validate_document(outcome, "unapply-result")
    assert outcome["status"] == "completed" and outcome["committed"]
    assert not list(small.iterdir())


@pytest.mark.parametrize(
    "change", ["target", "mode", "edited", "replaced", "new_dependency", "tampered_receipt"]
)
def test_approval_is_bound_and_blocked_execution_writes_nothing(target, change):
    approved = preview_unapply(target).document["digest"]
    mode = "default"
    if change == "target":
        target = shutil.copytree(target, target.parent / "other")
    if change == "mode":
        mode = "forget-templates"
    if change == "edited":
        (target / STACK).write_bytes(b"edited")
    if change == "replaced":
        copy = shutil.copy2(target / STACK, target / "copy")
        os.replace(copy, target / STACK)
    if change == "new_dependency":
        put(target, "azure-pipelines.yml", b"steps:\n- script: govkit validate\n")
    if change == "tampered_receipt":
        (target / RECEIPT).write_bytes(b"not valid")
    before = snapshot(target)
    outcome = execute_unapply(target, mode=mode, expected_digest=approved)
    assert outcome["status"] in ("stale", "blocked") and not outcome["applied"]
    assert snapshot(target) == before


def test_concurrent_govkit_writers_are_excluded(small):
    with project_writer(small):
        before = snapshot(small)
        with pytest.raises(ValueError, match="lock"):
            setup_skill(small, "copilot", preview=False)
        execute(small, status="blocked")
        assert snapshot(small) == before


@pytest.mark.parametrize(
    "phase", ["prepare", "before", "after", "handoff", "lock", "retire", "directory", "final"]
)
def test_caught_failures_restore_contents_permissions_and_times(target, monkeypatch, phase):
    before = snapshot(target)
    dirs = []
    original = Journal.change
    prepare = Journal.prepare

    def stage(self):
        prepare(self)
        dirs.append(self.path)
        if phase == "prepare":
            raise OSError("injected before publication")

    def change(self, op):
        if phase == "before":
            raise OSError("before a write")
        original(self, op)
        if (
            (phase == "after" and op["path"] == "AGENTS.md")
            or (phase == "handoff" and op["path"] == RETAINED)
            or (phase == "retire" and op["path"] == RECEIPT)
            or (phase == "lock" and op["path"] == LOCK)
            or (phase == "directory" and op["kind"] == "directory")
            or (phase == "final" and op == self.changes[-1])
        ):
            raise OSError("after a write")

    monkeypatch.setattr(Journal, "prepare", stage)
    monkeypatch.setattr(Journal, "change", change)
    execute(target, status="failed" if phase == "prepare" else "rolled-back")
    assert snapshot(target) == before
    assert dirs and all(not path.exists() for path in dirs)


def test_failure_at_actual_retained_receipt_publication(target, monkeypatch):
    before = snapshot(target)
    publish = unapply_journal.Destinations.publish

    def fail(self, path, *args):
        if path == RETAINED:
            raise OSError("out of space")
        publish(self, path, *args)

    monkeypatch.setattr(unapply_journal.Destinations, "publish", fail)
    execute(target, status="rolled-back")
    assert snapshot(target) == before


def test_delayed_cleanup_rollback_includes_receipt_and_parents(target, monkeypatch):
    execute(target)
    before = snapshot(target)
    change = Journal.change

    def partial(self, op):
        change(self, op)
        if op["path"] == ".govkit":
            raise OSError("last directory removed")

    monkeypatch.setattr(Journal, "change", partial)
    execute(target, "include-templates", "rolled-back")
    assert snapshot(target) == before


def test_drift_while_staging_does_not_start_removal(target, monkeypatch):
    prepare = Journal.prepare
    original = snapshot(target)

    def drift(self):
        prepare(self)
        (target / STACK).write_bytes(b"new edit")

    monkeypatch.setattr(Journal, "prepare", drift)
    execute(target, status="stale")
    after = snapshot(target)
    assert {p for p in after.keys() | original.keys() if after.get(p) != original.get(p)} == {STACK}


def test_edit_just_before_move_survives_and_other_writes_rollback(target, monkeypatch):
    change = Journal.change
    original = snapshot(target)

    def drift(self, op):
        if op["path"] == STACK:
            (target / STACK).write_bytes(b"late change")
        change(self, op)

    monkeypatch.setattr(Journal, "change", drift)
    execute(target, "include-templates", "rolled-back")
    after = snapshot(target)
    assert (target / STACK).read_bytes() == b"late change"
    assert {p for p in after.keys() | original.keys() if after.get(p) != original.get(p)} == {STACK}


def test_new_active_dependency_after_start_blocks_commit(target, monkeypatch):
    original = Journal.change

    def caller(self, op):
        original(self, op)
        if op["path"] == "AGENTS.md":
            put(target, ".github/workflows/gate.yml", b"steps:\n  - run: govkit validate\n")

    monkeypatch.setattr(Journal, "change", caller)
    execute(target, status="rolled-back")
    assert (target / ".github/workflows/gate.yml").is_file()
    assert (target / RECEIPT).is_file() and (target / LOCK).is_file()


@pytest.fixture
def private_temp(tmp_path, monkeypatch):
    # Keep interrupted journals under pytest's normal temporary-file cleanup.
    folder = tmp_path / "journals"
    folder.mkdir()
    monkeypatch.setattr(unapply_journal.tempfile, "gettempdir", lambda: str(folder))
    return folder


def test_concurrent_edit_after_publication_leaves_both_versions_and_blocks_writers(
    target, private_temp, monkeypatch
):
    original = Journal.change
    before = (target / "AGENTS.md").read_bytes()

    def concurrent(self, op):
        original(self, op)
        if op["path"] == "AGENTS.md":
            (target / "AGENTS.md").write_bytes(b"concurrent team instructions")
            raise OSError("maintenance write failed")

    monkeypatch.setattr(Journal, "change", concurrent)
    result = execute(target, status="recovery-required")
    assert not result["committed"] and "AGENTS.md" in result["recovery"]["paths"]
    journal = Path(result["recovery"]["journal"])
    assert journal.parent == private_temp
    if os.name != "nt":
        assert stat.S_IMODE(journal.stat().st_mode) == 0o700
    index = json.loads((journal / "index.json").read_bytes())
    entry = next(x for x in index["changes"] if x["path"] == "AGENTS.md")
    assert (journal / entry["backup"]).read_bytes() == before
    assert (target / "AGENTS.md").read_bytes() == b"concurrent team instructions"
    assert "concurrent team instructions" not in str(result)
    assert (target / RECOVERY).is_file()
    blocked = snapshot(target)
    execute(target, status="blocked")
    with pytest.raises(ValueError, match="interrupted removal"):
        setup_skill(target, "copilot", preview=False)
    assert snapshot(target) == blocked


def test_process_exit_leaves_a_private_index_and_requires_reconciliation(target, private_temp):
    program = """
import os,sys
from pathlib import Path
from cli.unapply import preview_unapply
from cli.unapply_execute import execute_unapply
from cli.unapply_journal import Journal
root=Path(sys.argv[1])
change=Journal.change
def interrupt(self,op):
    change(self,op)
    if op["path"]==".govkit/installation.json":
        os._exit(73)
Journal.change=interrupt
execute_unapply(root,expected_digest=preview_unapply(root).document["digest"])
"""
    env = dict(os.environ, TMPDIR=str(private_temp))
    result = subprocess.run(
        [sys.executable, "-B", "-c", program, str(target)], env=env, capture_output=True, text=True
    )
    assert result.returncode == 73, result.stderr
    marker = target / RECOVERY
    if os.name != "nt":
        assert stat.S_IMODE(marker.stat().st_mode) == 0o600
    journal = Path(json.loads(marker.read_bytes())["journal"])
    assert journal.parent == private_temp and not (journal / "COMMITTED").exists()
    index = json.loads((journal / "index.json").read_bytes())
    assert any(change["kind"] == "directory" for change in index["changes"])
    for name in (RECEIPT, LOCK, "AGENTS.md"):
        item = next(e for e in index["changes"] if e["path"] == name)
        assert (journal / item["backup"]).is_file()
    assert b"Original team text" not in marker.read_bytes()
    before = snapshot(target)
    for mode in ("default", "forget-templates", "include-templates"):
        execute(target, mode, "blocked")
    assert snapshot(target) == before


def test_committed_cleanup_failure_never_claims_success_or_tries_to_undo(
    target, private_temp, monkeypatch
):
    def fail(self):
        raise OSError("simulated cleanup failure")

    monkeypatch.setattr(Journal, "finish", fail)
    result = execute(target, status="recovery-required")
    assert result["committed"] and result["applied"]
    assert (Path(result["recovery"]["journal"]) / "COMMITTED").is_file()
    assert (target / RECOVERY).exists() and (target / RETAINED).is_file()
    assert not (target / LOCK).exists()
    execute(target, status="blocked")


def test_manual_install_preserves_pack_source_and_custom_project_files(tmp_path):
    root = manual_install(tmp_path)
    before = snapshot(tmp_path / "pack")
    guide = (root / "docs/guide.md").read_bytes()
    execute(root, "include-templates")
    assert (root / "docs/guide.md").read_bytes() == guide
    assert not (root / LOCK).exists() and not (root / RECEIPT).exists()
    assert not (root / ".agents/skills/sample-help/SKILL.md").exists()
    assert snapshot(tmp_path / "pack") == before


def test_preexisting_empty_packs_directory_stays_inactive(tmp_path, catalog):
    packs = tmp_path / ".govkit/packs"
    packs.mkdir(parents=True)
    apply_setup(_plan(tmp_path, catalog, agent="codex"))
    execute(tmp_path)
    assert packs.is_dir() and not list(packs.iterdir())
    assert not has_profile_state(tmp_path)
    assert project_settings(tmp_path).profile is None
    assert not discover_install_targets(tmp_path)
    execute(tmp_path, "include-templates")
    assert packs.is_dir() and not list(packs.iterdir())
    setup_skill(tmp_path, "copilot", preview=False)


def test_standalone_receipt_cannot_claim_team_metadata(small):
    receipt = read_receipt((small / RECEIPT).read_bytes())
    name = next(iter(receipt["files"]))
    put(small, "GOVKIT_SETUP_REVIEW.md", (small / name).read_bytes())
    receipt["files"]["GOVKIT_SETUP_REVIEW.md"] = {
        **receipt["files"][name],
        "owner": "govkit",
        "kind": "metadata",
    }
    (small / RECEIPT).write_bytes(encode_receipt(receipt))
    before = snapshot(small)
    execute(small, status="blocked")
    assert snapshot(small) == before


def test_missing_backup_after_a_write_keeps_the_journal_and_blocks_retry(
    target, private_temp, monkeypatch
):
    original = Journal.change

    def lose_backup(self, op):
        original(self, op)
        if op["path"] == "AGENTS.md":
            self.backups["AGENTS.md"].unlink()
            raise OSError("lost backup")

    monkeypatch.setattr(Journal, "change", lose_backup)
    result = execute(target, status="recovery-required")
    assert "AGENTS.md" in result["recovery"]["paths"]
    assert (target / "AGENTS.md").read_bytes() == b"Original team text\r\n"
    assert (target / RECOVERY).exists()
    assert (Path(result["recovery"]["journal"]) / "index.json").is_file()
    before = snapshot(target)
    execute(target, status="blocked")
    assert snapshot(target) == before


def test_untrusted_marker_is_never_replayed(target, private_temp):
    put(private_temp, "index.json", b'{"changes":[{"path":"app.py","action":"remove"}]}')
    put(target, "app.py", b"application")
    put(target, RECOVERY, json.dumps({"journal": str(private_temp)}).encode())
    before = snapshot(target.parent)
    execute(target, status="blocked")
    with pytest.raises(ValueError, match="interrupted removal"):
        setup_skill(target, "codex", preview=False)
    assert snapshot(target.parent) == before


def test_late_neighbor_prevents_empty_directory_removal(target, monkeypatch):
    prune = unapply_journal.Destinations.prune
    before = snapshot(target)

    def race(self, path):
        if path == "features":
            put(target, "features/new.feature", b"team addition")
        prune(self, path)

    monkeypatch.setattr(unapply_journal.Destinations, "prune", race)
    execute(target, status="rolled-back")
    assert (target / "features/new.feature").read_bytes() == b"team addition"
    assert snapshot(target).items() >= before.items()


def test_directory_swap_never_removes_a_file_from_the_substitute(small, monkeypatch):
    change = Journal.change
    folder = small / ".agents"
    original = small / "renamed"

    def swap(self, op):
        if op["path"].startswith(".agents/") and not original.exists():
            folder.rename(original)
            shutil.copytree(original, folder)
            os.utime(folder, (1234567890, 1234567890))
        change(self, op)

    monkeypatch.setattr(Journal, "change", swap)
    execute(small, status="rolled-back")
    assert tree(original) == tree(folder)
    assert folder.stat().st_mtime == 1234567890
    assert (small / RECEIPT).is_file()


def test_retained_only_commands_do_not_reactivate_a_project(target, monkeypatch, capsys):
    execute(target)
    before = snapshot(target)
    monkeypatch.chdir(target)
    for command in (
        ["doctor"],
        ["calibrate", "--non-interactive"],
        ["upgrade", "--target", "."],
        ["setup", "--agent", "codex"],
        ["apply", "--detect", "--preset", "genai", "--agent", "codex"],
    ):
        monkeypatch.setattr(sys, "argv", ["govkit", *command])
        with pytest.raises(SystemExit) as error:
            main()
        assert error.value.code == 1, command
        output = capsys.readouterr()
        if command[0] in ("setup", "apply"):
            assert "--include-templates" in output.err and "--forget-templates" in output.err
        assert snapshot(target) == before


def test_refuse_recovery_storage_inside_project(small, monkeypatch):
    monkeypatch.setattr(unapply_journal.tempfile, "gettempdir", lambda: str(small))
    before = snapshot(small)
    result = execute(small, status="failed")
    assert "temporary directory" in result["diagnostics"][0]
    assert snapshot(small) == before


@pytest.mark.skipif(os.name == "nt", reason="Windows publishes by exclusive rename")
@pytest.mark.parametrize("destination", [RECOVERY, "AGENTS.md", "retained-templates.json"])
def test_interruption_between_link_and_staging_cleanup(target, monkeypatch, destination):
    before = snapshot(target)
    link = os.link
    interrupted = []

    def interrupt(source, dest, **kwargs):
        link(source, dest, **kwargs)
        if dest == destination and not interrupted:
            interrupted.append(True)
            raise KeyboardInterrupt

    monkeypatch.setattr(os, "link", interrupt)
    execute(target, status="rolled-back")
    assert interrupted and snapshot(target) == before


def test_late_edit_to_moved_original_preserves_both_copies(target, private_temp, monkeypatch):
    change = Journal.change

    def edit_original(self, op):
        change(self, op)
        if op["path"] == "AGENTS.md":
            self.backups["AGENTS.md"].write_bytes(b"late edit to original")

    monkeypatch.setattr(Journal, "change", edit_original)
    result = execute(target, status="recovery-required")
    assert not result["committed"] and "AGENTS.md" in result["recovery"]["paths"]
    assert (target / "AGENTS.md").read_bytes() == b"Original team text\r\n"
    journal = Path(result["recovery"]["journal"])
    assert any(p.read_bytes() == b"late edit to original" for p in journal.glob("original-*"))
    assert (target / RECOVERY).is_file()


def test_interrupt_immediately_after_directory_removal(small, monkeypatch):
    before = snapshot(small)
    prune = unapply_journal.Destinations.prune

    def interrupt(self, path):
        prune(self, path)
        raise KeyboardInterrupt

    monkeypatch.setattr(unapply_journal.Destinations, "prune", interrupt)
    execute(small, status="rolled-back")
    assert snapshot(small) == before


def test_copied_active_receipt_cannot_claim_another_selection(target, tmp_path, catalog):
    other = tmp_path / "other"
    other.mkdir()
    apply_setup(_plan(other, catalog, "genai", agent="copilot"))
    shutil.copyfile(other / RECEIPT, target / RECEIPT)
    before = snapshot(target)
    execute(target, "include-templates", "blocked")
    assert snapshot(target) == before
