"""Read-only installation and delayed cleanup previews, including an older wheel."""

import json
import os
import shutil
import stat
import sys
from pathlib import Path

import pytest

from cli.agent_layout import AGENT_LAYOUTS
from cli.govkit import main
from cli.installation import LOCK, RECEIPT, RETAINED, encode_receipt, read_receipt
from cli.pack_loading import bundled_catalog
from cli.preset_install import apply_setup
from cli.schema_validation import validate_document
from cli.setup_skill import setup_skill
from cli.unapply import MODES, preview_unapply
from tests.test_preset_install import _plan

STACK = "docs/backend/architecture/TECH_STACK.md"
GATE = "ci/github/quality-gate.yml"
PROFILE = ".govkit/profile.yaml"


def snapshot(root):
    """Include empty directories, permissions, link targets, bytes and modification times."""
    tree = {}
    for p in (root, *root.rglob("*")):
        state = p.lstat()
        data = os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else None
        tree[p.relative_to(root).as_posix()] = (state.st_mode, state.st_mtime_ns, data)
    return tree


def preview(root, mode="default", *, ready=True):
    before = snapshot(root)
    plan = preview_unapply(root, mode=mode)
    assert snapshot(root) == before
    assert plan.document["ready"] is ready, plan.document["diagnostics"]
    assert plan.document["mode"] == mode
    assert len(plan.document["digest"]) == 64
    assert json.loads(plan.to_json()) == plan.document
    validate_document(plan.document, "unapply-preview")
    assert sum(plan.document["summary"].values()) == len(plan.document["operations"])
    return plan


def actions(plan):
    return {op["path"]: op["action"] for op in plan.document["operations"]}


def put(root, name, data):
    p = root / name
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_bytes(data)
    return p


@pytest.fixture(scope="module")
def catalog():
    return bundled_catalog()


@pytest.fixture(scope="module")
def installed(tmp_path_factory, catalog):
    root = tmp_path_factory.mktemp("active")
    put(root, "AGENTS.md", b"Private controls\r\n")
    apply_setup(_plan(root, catalog, agent="codex"))
    return root


@pytest.fixture
def project(tmp_path, installed):
    return shutil.copytree(installed, tmp_path / "target")


@pytest.fixture
def retained(tmp_path, installed):
    root = tmp_path / "retained"
    plan = preview(installed)
    record = read_receipt(plan.replacements[RETAINED], retained=True)
    for path in record["files"]:
        p = put(root, path, (installed / path).read_bytes())
        p.chmod((installed / path).stat().st_mode)
    put(root, RETAINED, plan.replacements[RETAINED])
    return root


@pytest.mark.parametrize("agent", AGENT_LAYOUTS)
@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
def test_real_install_previews_agree_on_ownership(tmp_path, catalog, agent, preset):
    skill = setup_skill(tmp_path, agent, preview=False)[1]
    put(tmp_path, "src/app.py", b"team work")
    put(tmp_path, "features/checkout/acceptance.feature", b"team work")
    put(tmp_path, ".govkit/calibration.json", b"team decision")
    apply_setup(_plan(tmp_path, catalog, preset, agent=agent))
    plan = preview(tmp_path)
    ops = actions(plan)
    assert plan.document["agents"] == [agent]
    assert ("genai-operations" in plan.document["capabilities"]) == (preset == "genai")
    assert ops[skill.relative_to(tmp_path).as_posix()] == "remove"
    assert ops[LOCK] == ops[RECEIPT] == ops[PROFILE] == "remove"
    assert ops["governance/approval_policy.yaml"] == ops[".govkit/calibration.json"] == "preserve"
    assert ops[".govkit"] == ops[STACK] == ops[GATE] == "preserve"
    assert "src/app.py" not in ops and "features/checkout/acceptance.feature" not in ops
    assert plan.document["receipt_transition"] == "retain-templates"
    record = read_receipt(plan.replacements[RETAINED], retained=True)
    assert STACK in record["files"] and GATE in record["files"]
    assert PROFILE not in record["files"] and "agents" not in record
    assert "team decision" not in plan.to_json()
    assert preview(tmp_path).to_json() == plan.to_json()


def test_modes_digests_and_empty_directories(project):
    first = preview(project)
    include = preview(project, "include-templates")
    forget = preview(project, "forget-templates")
    assert len({p.document["digest"] for p in (first, include, forget)}) == 3
    assert actions(first)[RETAINED] == "restore"
    assert actions(include)[STACK] == actions(include)[GATE] == "remove"
    assert actions(forget)[STACK] == actions(forget)[GATE] == "preserve"
    assert RETAINED not in actions(include) and RETAINED not in actions(forget)
    assert actions(include)[".govkit"] == "remove"
    assert actions(include)["features"] == "remove"
    assert "Forgetting" in forget.to_json()
    assert actions(include)["governance/approval_policy.yaml"] == "preserve"
    assert actions(include)["docs/backend/guides/deepeval-usage.md"] == "preserve"
    assert actions(include)["docs/backend/architecture/ADR/TEMPLATE.md"] == "remove"
    assert actions(include)["governance/backend/schemas/eval_criteria.schema.json"] == "remove"
    assert (
        preview(shutil.copytree(project, project.parent / "copy")).document["digest"]
        != first.document["digest"]
    )
    put(project, ".govkit/team.md", b"user")
    after = preview(project, "include-templates")
    assert actions(after)[".govkit"] == "preserve"
    assert after.document["digest"] != include.document["digest"]


def test_changed_project_assets_stay_and_missing_files_are_skipped(project):
    (project / STACK).write_text("later work")
    (project / GATE).unlink()
    name = "governance/backend/schemas/eval_criteria.schema.json"
    file = project / name
    file.chmod(file.stat().st_mode ^ stat.S_IXUSR)
    ops = actions(preview(project, "include-templates"))
    assert ops[STACK] == ops[name] == "preserve" and ops[GATE] == "skip"
    kept = read_receipt(preview(project).replacements[RETAINED], retained=True)
    assert not {name, STACK, GATE}.intersection(kept["files"])
    digest = preview(project).document["digest"]
    (project / STACK).write_text("different later work")
    assert preview(project).document["digest"] != digest


def test_retained_only_modes_do_not_reactivate_a_project(retained):
    first = preview(retained)
    assert first.document["state"] == "retained" and not first.replacements
    assert actions(first)[RETAINED] == "preserve"
    assert "--include-templates" in first.to_json() and "--forget-templates" in first.to_json()
    (retained / STACK).write_text("team notes")
    (retained / GATE).unlink()
    put(retained, "features/something/new.feature", b"keep")
    inc = preview(retained, "include-templates")
    assert actions(inc)[STACK] == "preserve" and actions(inc)[GATE] == "skip"
    assert actions(inc)[RETAINED] == "remove" and inc.document["summary"]["remove"] > 1
    assert actions(inc)["docs/backend/architecture/BOUNDARIES.md"] == "remove"
    forget = preview(retained, "forget-templates")
    # Discarding history can also prune its now-empty installer-created parent.
    assert [p for p, a in actions(forget).items() if a == "remove"] == [RETAINED, ".govkit"]
    assert "features/something/new.feature" not in actions(inc)


def test_catalog_disallows_a_forged_destination_or_version(retained):
    file = retained / RETAINED
    receipt = read_receipt(file.read_bytes(), retained=True)
    receipt["files"]["app.py"] = receipt["files"].pop(STACK)
    receipt["files"][GATE]["source"]["version"] = "99.0.1"
    shutil.copy2(retained / STACK, retained / "app.py")
    file.write_bytes(encode_receipt(receipt))
    ops = actions(preview(retained, "include-templates"))
    assert ops["app.py"] == ops[GATE] == "preserve"


@pytest.mark.parametrize("prior", [b"", b"team", b"team\r\n", None])
def test_restore_original_codex_bytes_and_later_notes(tmp_path, catalog, prior):
    if prior is not None:
        put(tmp_path, "AGENTS.md", prior)
    apply_setup(_plan(tmp_path, catalog, agent="codex"))
    plan = preview(tmp_path)
    if prior is None:
        assert actions(plan)["AGENTS.md"] == "remove"
    else:
        assert plan.replacements["AGENTS.md"] == prior
    p = tmp_path / "AGENTS.md"
    p.write_bytes(b"confidential\r\n" + p.read_bytes() + b"later private note\r\n")
    updated = preview(tmp_path)
    assert (
        updated.replacements["AGENTS.md"]
        == b"confidential\r\n" + (prior or b"") + b"later private note\r\n"
    )
    assert "confidential" not in updated.to_json() and "later private note" not in repr(updated)
    assert updated.document["digest"] != plan.document["digest"]


@pytest.mark.parametrize("change", ["duplicate", "missing", "edited", "malformed"])
def test_managed_boundaries_must_remain_exact(project, change):
    p = project / "AGENTS.md"
    data = p.read_bytes()
    p.write_bytes(
        {
            "duplicate": data + data,
            "missing": b"only my notes",
            "edited": data.replace(b"GOVKIT", b"EDITED", 1),
            "malformed": data.replace(b"END GOVKIT", b"BROKEN"),
        }[change]
    )
    plan = preview(project, ready=False)
    assert actions(plan)["AGENTS.md"] == "blocked" and not plan.replacements


def test_edited_skill_blocks_but_missing_skill_is_skipped(project):
    p = next((project / ".agents/skills").rglob("SKILL.md"))
    name = p.relative_to(project).as_posix()
    p.write_text("PRIVATE")
    plan = preview(project, "forget-templates", ready=False)
    assert actions(plan)[name] == "blocked" and "PRIVATE" not in plan.to_json()
    p.unlink()
    assert actions(preview(project))[name] == "skip"


@pytest.mark.parametrize("agent", AGENT_LAYOUTS)
def test_setup_only_with_extra_files_and_preexisting_copy(tmp_path, agent):
    skill = setup_skill(tmp_path, agent, preview=False)[1]
    name = skill.relative_to(tmp_path).as_posix()
    extra = put(skill.parent, "team.md", b"extra")
    plan = preview(tmp_path)
    assert actions(plan)[name] == "remove"
    assert actions(plan)[str(Path(name).parent.as_posix())] == "preserve"
    assert actions(plan)[RECEIPT] == "remove"
    assert extra.relative_to(tmp_path).as_posix() not in actions(plan)
    extra.unlink()
    (tmp_path / RECEIPT).unlink()
    assert actions(preview(tmp_path))[name] == "preserve"
    setup_skill(tmp_path, agent, preview=False)
    assert actions(preview(tmp_path))[name] == "preserve"


def test_zero_ownership_from_a_real_027_manual_install(tmp_path):
    fixture = json.loads((Path(__file__).parent / "fixtures/unapply-0.27.0.json").read_bytes())
    for name, text in fixture["files"].items():
        put(tmp_path, name, text.encode())
    for mode in MODES:
        plan = preview(tmp_path, mode, ready=False)
        assert actions(plan)["docs/guide.md"] == "preserve"
        assert actions(plan)[".agents/skills/sample-help/SKILL.md"] == "remove"
        assert actions(plan)[PROFILE] == "blocked"
        assert "No installation history" in plan.to_json() and not plan.replacements


@pytest.mark.parametrize(
    "path,body",
    [
        (
            ".github/workflows/main.yml",
            "jobs:\n  build:\n    steps:\n      - run: govkit validate --target .",
        ),
        ("azure-pipelines.yml", "steps:\n  - template: ci/github/quality-gate.yml"),
        (".azure/release.yaml", "steps:\n  - bash: govkit verification-run publish"),
        ("pipelines/build/test.yml", "steps:\n  - template: ../ci/azure/pdg-authority-gate.yml"),
        (".github/actions/govkit-conformance/action.yml", "runs:\n  using: composite"),
        ("ci/azure/govkit-conformance.generated.yml", "steps: []"),
    ],
)
def test_dependencies_identify_callers_without_exposing_secrets(project, path, body):
    put(project, path, (body + "\nsecret: secret-not-to-print\n").encode())
    for mode in MODES:
        plan = preview(project, mode, ready=False)
        assert actions(plan)[path] == "blocked"
        assert plan.document["dependencies"][0]["path"] == path
        assert "secret-not-to-print" not in plan.to_json()
        assert plan.document["unverified"]


def test_non_calling_workflow_does_not_block_but_is_bound_in_digest(project):
    path = ".github/workflows/ci.yml"
    source = put(project, path, b"# govkit validate\nname: GovKit\njobs: {}\n")
    plan = preview(project)
    assert not plan.document["dependencies"]
    source.write_text("jobs: {}\n")
    assert preview(project).document["digest"] != plan.document["digest"]
    source.write_text("invalid: [")
    assert actions(preview(project, ready=False))[path] == "blocked"


def test_delayed_cleanup_rechecks_gate_use(retained):
    caller = ".github/workflows/checks.yml"
    put(retained, caller, b"jobs:\n  verify:\n    uses: ./ci/github/quality-gate.yml\n")
    assert actions(preview(retained, "include-templates", ready=False))[caller] == "blocked"
    preview(retained)
    preview(retained, "forget-templates")


def test_azure_and_pdg_selection(tmp_path, catalog):
    apply_setup(
        _plan(tmp_path, catalog, "genai", agent="copilot", ci="azure", pdg=True, pdg_authority=True)
    )
    result = preview(tmp_path, "include-templates")
    for file in ("verification-run", "baseline", "pdg-authority-gate", "promptfoo-gate"):
        assert actions(result)[f"ci/azure/{file}.yml"] == "remove"


@pytest.mark.parametrize(
    "location",
    [
        ".govkit/marker.json",
        ".govkit.legacy.bak",
        ".govkit/migration-source.json",
        ".govkit/migration.json",
    ],
)
def test_marker_migrated_and_mixed_installations_block(project, location):
    put(project, location, b"{}")
    plan = preview(project, ready=False)
    assert "LEGACY_MIGRATION.md" in plan.to_json()
    assert set(actions(plan).values()) == {"blocked"}


@pytest.mark.parametrize(
    "problem", ["traversal", "alias", "duplicate", "active", "checksum", "unknown"]
)
def test_retained_receipt_cannot_bypass_validation(retained, problem):
    path = retained / RETAINED
    data = read_receipt(path.read_bytes(), retained=True)
    if problem == "traversal":
        data["files"]["../app.py"] = data["files"][STACK]
    if problem == "alias":
        data["files"][STACK.lower()] = data["files"][STACK]
    if problem == "duplicate":
        data["directories"] *= 2
    if problem == "active":
        put(retained, RECEIPT, b"{}")
    if problem == "unknown":
        data["schema_version"] = 42
    path.write_bytes(encode_receipt(data) + (b" " if problem == "checksum" else b""))
    for mode in MODES:
        plan = preview(retained, mode, ready=False)
        assert set(actions(plan).values()) == {"blocked"}


@pytest.mark.parametrize(
    "problem",
    [
        "missing_lock",
        "changed_lock",
        "pin",
        "wrong_component",
        "unknown_path",
        "forged_directory",
        "missing_receipt_entry",
    ],
)
def test_damaged_installation_is_not_empty(project, problem):
    path = project / RECEIPT
    record = read_receipt(path.read_bytes())
    if problem == "missing_lock":
        (project / LOCK).unlink()
    if problem == "changed_lock":
        lock = json.loads((project / LOCK).read_bytes())
        lock["files"]["app.py"] = "a" * 64
        (project / LOCK).write_text(json.dumps(lock, sort_keys=True, separators=(",", ":")) + "\n")
    if problem == "pin":
        next((project / ".govkit/packs").rglob("manifest.yaml")).write_text("private data")
    if problem == "wrong_component":
        record["component"] = "other"
    if problem == "unknown_path":
        record["files"]["app.py"] = record["files"][PROFILE]
    if problem == "missing_receipt_entry":
        record["files"].pop("AGENTS.md")
    if problem == "forged_directory":
        record["directories"].append("accounts")
        (project / "accounts").mkdir()
    path.write_bytes(encode_receipt(record))
    plan = preview(project, "forget-templates", ready=problem == "forged_directory")
    if problem == "forged_directory":
        assert actions(plan)["accounts"] == "preserve"
    assert actions(plan).get("app.py") != "remove"
    assert "private data" not in plan.to_json()


@pytest.mark.parametrize(
    "case", ["file", "hardlink", "ancestor", "target", "component", "pipeline"]
)
def test_paths_are_confined_to_the_selected_component(project, case):
    outside = put(project.parent, "outside", b"leave this alone")
    if case == "file":
        (project / STACK).unlink()
        (project / STACK).symlink_to(outside)
    if case == "hardlink":
        (project / STACK).unlink()
        os.link(outside, project / STACK)
    if case == "ancestor":
        (project / "docs").rename(project.parent / "original")
        (project / "docs").symlink_to(project.parent / "original", target_is_directory=True)
    if case == "target":
        link = project.parent / "alias"
        link.symlink_to(project, target_is_directory=True)
        project = link
    if case == "component":
        put(project, "api/.govkit/profile.yaml", b"other component")
    if case == "pipeline":
        (project / ".github").mkdir(exist_ok=True)
        (project / ".github/workflows").symlink_to(project.parent, target_is_directory=True)
    plan = preview(project, "include-templates", ready=False)
    assert "leave this alone" not in plan.to_json()
    assert outside.read_bytes() == b"leave this alone"


def test_empty_component_never_ascends_or_touches_a_neighbor(project):
    empty = project / "apps/new"
    empty.mkdir(parents=True)
    put(project, "apps/other/.govkit/marker.json", b"{}")
    before = snapshot(project)
    for mode in MODES:
        plan = preview(empty, mode)
        assert plan.document["state"] == "empty" and not actions(plan)
    assert before == snapshot(project)


def test_json_and_human_preview_agree_without_writes(project, monkeypatch, capsys):
    monkeypatch.chdir(project)
    monkeypatch.setattr("builtins.input", lambda *_: pytest.fail("prompted"))
    before = snapshot(project)
    monkeypatch.setattr(sys, "argv", ["govkit", "unapply", "--include-templates", "--json"])
    main()
    report = json.loads(capsys.readouterr().out)
    assert report == preview(project, "include-templates").document
    monkeypatch.setattr(
        sys, "argv", ["govkit", "unapply", "--target", str(project), "--include-templates"]
    )
    main()
    text = capsys.readouterr().out
    assert report["digest"] in text and "Preview only" in text and "Private controls" not in text
    assert before == snapshot(project)


@pytest.mark.parametrize(
    "options",
    [
        ["--execute"],
        ["--expected-digest", "a" * 64],
        ["--force"],
        ["--include-templates", "--forget-templates"],
    ],
)
def test_unapproved_execution_and_ambiguous_flags_are_rejected(installed, monkeypatch, options):
    before = snapshot(installed)
    monkeypatch.setattr(sys, "argv", ["govkit", "unapply", "--target", str(installed), *options])
    with pytest.raises(SystemExit) as exit:
        main()
    assert exit.value.code == 2 and snapshot(installed) == before


def test_blocked_cli_returns_json_nonzero(project, monkeypatch, capsys):
    put(project, LOCK, b"malformed sensitive contents")
    before = snapshot(project)
    monkeypatch.setattr(sys, "argv", ["govkit", "unapply", "--target", str(project), "--json"])
    with pytest.raises(SystemExit) as exit:
        main()
    report = json.loads(capsys.readouterr().out)
    assert exit.value.code == 1 and not report["ready"] and "sensitive" not in str(report)
    assert snapshot(project) == before


def test_old_flat_marker_is_not_auto_migrated(tmp_path):
    put(tmp_path, ".govkit", b'{"level":"4"}')
    assert "LEGACY_MIGRATION.md" in preview(tmp_path, ready=False).to_json()


def test_missing_preset_resolution_is_not_a_clean_install(project):
    name = ".govkit/resolution.json"
    (project / name).unlink()
    assert actions(preview(project, ready=False))[name] == "blocked"


def manual_install(tmp_path):
    from cli.pack_loading import load_pack
    from cli.pack_store import apply_install, preview_install
    from cli.profile_store import apply_profile, preview_materialization
    from cli.version import GOVKIT_VERSION

    fixture = json.loads((Path(__file__).parent / "fixtures/unapply-0.27.0.json").read_bytes())
    source = put(tmp_path, "input.yaml", fixture["files"][PROFILE].encode())
    for name, content in fixture["files"].items():
        if name.startswith(".govkit/packs/"):
            put(tmp_path / "pack", name.split("/", 4)[-1], content.encode())
    target = tmp_path / "service"
    target.mkdir()
    apply_profile(preview_materialization(source, target))
    assert actions(preview(target))[PROFILE] == "remove"
    apply_install(
        preview_install(
            source, target, (load_pack(tmp_path / "pack"),), govkit_version=GOVKIT_VERSION
        )
    )
    return target


def test_manual_profile_then_local_pack_with_untouched_project_file(tmp_path):
    target = manual_install(tmp_path)
    ops = actions(preview(target, "include-templates"))
    assert ops[LOCK] == ops[".agents/skills/sample-help/SKILL.md"] == "remove"
    assert ops["docs/guide.md"] == "preserve"


def test_preexisting_identical_and_once_edited_never_become_candidates(tmp_path, catalog):
    plan = _plan(tmp_path, catalog)
    put(tmp_path, STACK, next(o.content for o in plan.operations if o.path == STACK))
    apply_setup(_plan(tmp_path, catalog))
    original = (tmp_path / GATE).read_bytes()
    put(tmp_path, GATE, b"team copy")
    apply_setup(_plan(tmp_path, catalog))
    put(tmp_path, GATE, original)
    ops = actions(preview(tmp_path, "include-templates"))
    assert ops[STACK] == ops[GATE] == "preserve"


def test_existing_shared_agent_file_with_lost_history_stays_a_file(project, catalog):
    # An upgrade sees the block but cannot reconstruct its original separator.
    (project / RECEIPT).unlink()
    apply_setup(_plan(project, catalog, agent="codex"))
    report = preview(project, "include-templates", ready=False)
    assert actions(report)["AGENTS.md"] == "restore"
    assert "Original spacing" in report.to_json()
    assert actions(report)[STACK] == "preserve"


def test_unrelated_neighbor_and_nested_agent_notes_are_preserved(project):
    note = "services/AGENTS.md"
    put(project, note, (project / note).read_bytes() + b"team guidance\n")
    put(project, ".agents/skills/other/SKILL.md", b"team skill")
    plan = preview(project)
    assert plan.replacements[note] == b"team guidance\n"
    assert ".agents/skills/other/SKILL.md" not in actions(plan)
    assert actions(plan)[".agents/skills"] == "preserve"


def test_retained_and_active_receipts_never_mix(project):
    put(project, RETAINED, preview(project).replacements[RETAINED])
    for mode in MODES:
        assert "Conflicting" in preview(project, mode, ready=False).to_json()


def test_missing_target_does_not_create_it(tmp_path):
    plan = preview_unapply(tmp_path / "absent")
    assert not plan.document["ready"] and not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "caller,include,indirect",
    [
        (
            ".github/workflows/test.yml",
            "uses: ./.github/actions/check",
            ".github/actions/check/action.yml",
        ),
        ("azure-pipelines.yml", "template: templates/check.yml", "templates/check.yml"),
    ],
)
def test_indirect_pipeline_reference(project, caller, include, indirect):
    put(project, caller, ("steps:\n  - " + include + "\n").encode())
    put(project, indirect, b"steps:\n  - script: govkit conform\n")
    assert actions(preview(project, ready=False))[indirect] == "blocked"


def test_mode_change_protects_the_original_agent_file(project):
    name = "services/AGENTS.md"
    file = project / name
    file.chmod(file.stat().st_mode ^ stat.S_IXUSR)
    plan = preview(project)
    assert actions(plan)[name] == "restore"
    assert plan.replacements[name] == b""


def test_missing_pin_stops_before_suggesting_removal(project):
    pin = next((project / ".govkit/packs").rglob("manifest.yaml"))
    pin.unlink()
    report = preview(project, ready=False)
    assert actions(report) == {pin.relative_to(project).as_posix(): "blocked"}
    assert not report.replacements
