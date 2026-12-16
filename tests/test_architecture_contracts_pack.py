"""The architecture contracts install through a pack (#352, ADR 0048).

The real bundled pack, installed into a real project for all three agents and
every project type, compared with what `govkit apply --level 4` writes.
"""

import argparse
import json

import pytest
import yaml

from cli import pack_left, paths
from cli.headers import _strip_existing_header
from cli.install_common import CONTRACTS_PACK, bundled_source
from cli.marker import TYPE_AREA
from cli.overlay import list_overlays
from cli.pack_loading import bundled_catalog
from cli.pack_store import apply_install, preview_install, verify_lock
from cli.profiles import parse_profile
from tests.test_pack_store import write_profile

AGENTS = ["claude-code", "codex", "copilot"]
TYPES = sorted(TYPE_AREA)
PACK = paths.EXTENSION_PACKS_DIR / CONTRACTS_PACK
COPIED_SCHEMAS = [
    "governance/backend/schemas/eval_criteria.schema.json",
    "governance/backend/schemas/guardrails_config.schema.json",
    "governance/data/schemas/eval_criteria.schema.json",
    "governance/ui/schemas/eval_criteria.schema.json",
    "governance/schemas/approval_policy.schema.json",
    "governance/schemas/evaluation_prediction.schema.json",
    "governance/schemas/experiment-set.schema.json",
    "governance/schemas/fix_record.schema.json",
    "governance/schemas/preflight-outcome.schema.json",
]
# A shared project artifact of the level install, not a contract document.
NOT_CONTRACTS = {"governance/approval_policy.yaml"}
BACKEND_STACKS = ["dotnet-aspnet", "go-gin", "java-spring-boot", "nodejs-fastify", "python-fastapi"]
DATA_STACKS = ["databricks-lakehouse", "python-dbt"]
# Every project type with each stack it can have; a UI type has none.
TYPE_STACKS = [
    *((t, s) for t in ("api", "cli") for s in BACKEND_STACKS),
    *(("data", s) for s in DATA_STACKS),
    *((t, None) for t in ("ui-angular", "ui-nextjs", "ui-react")),
]


def _profile(project_type, agent, capabilities=("architecture-contracts",), stack=None):
    return parse_profile(
        {
            "schema_version": 1,
            "source": {"reference": "policy.md", "authority": "accepted"},
            "repository": {"id": "service", "project_type": project_type, "stack": stack},
            "integrations": {"agent": agent, "ci": "github"},
            "capabilities": [{"id": name} for name in capabilities],
            "policy": {
                "source": {"reference": "policy.md", "authority": "accepted"},
                "required_checks": [],
            },
        }
    )


def _preview(target, project_type, agent="claude-code", **kwargs):
    path = write_profile(target, _profile(project_type, agent, **kwargs))
    return preview_install(path, target, bundled_catalog(), govkit_version="0.25.0")


def _level(target, agent, project_type, level="4", stack=None):
    from cli.cmd_apply import cmd_apply

    cmd_apply(
        argparse.Namespace(
            agent=agent, level=level, type=project_type, ci="github", stack=stack,
            target=str(target), force=False, yes=True, dry_run=False,
        )
    )  # fmt: skip


def _upgrade(target, force=True):
    from cli.cmd_upgrade import cmd_upgrade

    cmd_upgrade(argparse.Namespace(target=str(target), force=force, migrate_levels=False))


def _contract_files(target):
    return sorted(
        p.relative_to(target).as_posix()
        for top in ("docs", "governance")
        for p in (target / top).rglob("*")
        if p.is_file()
    )


def _stack_documents():
    return {doc["dest"] for overlay in list_overlays() for doc in overlay.docs}


def _manifest():
    return yaml.safe_load((PACK / "manifest.yaml").read_text(encoding="utf-8"))


def _entries(node, found):
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("governed", "shared") and isinstance(value, list):
                found.update(v for v in value if isinstance(v, str))
            _entries(value, found)
    elif isinstance(node, list):
        for value in node:
            _entries(value, found)
    return found


# --- one source ------------------------------------------------------------------


def test_the_pack_is_bundled_for_all_three_agents_and_holds_no_skill():
    pack = next(p for p in bundled_catalog() if p.id == CONTRACTS_PACK)
    manifest = _manifest()
    assert pack.skills == ()
    assert "agents" not in manifest["capability_pack"]
    assert manifest["govkit_min_version"] == "0.25.0"
    assert manifest["capability_pack"]["provides"] == [CONTRACTS_PACK]
    assert manifest["capability_pack"]["requires"] == []


@pytest.mark.parametrize("name", COPIED_SCHEMAS)
def test_a_schema_the_cli_loads_stays_in_governance_and_the_pack_copy_equals_it(name):
    assert (PACK / name).read_bytes() == (paths.GOVERNANCE_DIR.parent / name).read_bytes()


def test_only_the_copied_schemas_are_in_both_places():
    both = sorted(
        p.relative_to(PACK).as_posix()
        for p in PACK.rglob("*")
        if p.is_file() and (paths.REPO_ROOT / p.relative_to(PACK)).is_file()
        and p.relative_to(PACK).parts[0] in ("docs", "governance")
    )  # fmt: skip
    assert both == sorted(COPIED_SCHEMAS)


@pytest.mark.parametrize("agent", AGENTS)
def test_an_entry_the_pack_holds_is_whole_there(agent):
    """The level install reads an entry from one place, so the pack may not hold part of it."""
    manifest = json.loads((paths.AGENTS_DIR / agent / "manifest.json").read_text("utf-8"))
    entries = sorted(e for e in _entries(manifest, set()) if not e.startswith("features/"))
    assert entries
    for entry in entries:
        packed, outside = PACK / entry, paths.REPO_ROOT / entry
        assert bundled_source(entry).exists(), entry
        if not packed.exists() or not outside.is_dir():
            continue
        for path in outside.rglob("*"):
            if path.is_file():
                assert (packed / path.relative_to(outside)).is_file(), path


def test_every_file_of_the_pack_is_a_stated_resource():
    stated = sorted(r["path"] for r in _manifest()["capability_pack"]["resources"])
    held = sorted(
        p.relative_to(PACK).as_posix()
        for p in PACK.rglob("*")
        if p.is_file() and p.name != "manifest.yaml"
    )
    assert stated == held


def test_a_contract_is_written_at_its_own_path():
    resources = _manifest()["capability_pack"]["resources"]
    for resource in resources:
        if "install_to" in resource and not resource["path"].startswith("stacks/"):
            assert resource["install_to"] == resource["path"]
    unwritten = {r["path"] for r in resources if "install_to" not in r}
    # The six backend documents every backend stack replaces are pinned only.
    assert unwritten == {
        "README.md",
        "docs/ui/architecture/README.md",
        "docs/ui/architecture/NFRS_CONVENTIONS.md",
        *(d for d in _stack_documents() if d.startswith("docs/backend/")),
    }


def test_a_stack_document_is_a_copy_of_the_overlays_and_is_stated_for_its_stack():
    """`govkit stack apply` reads `cli/stacks/`; the pack holds copies (ADR 0049)."""
    stated = {
        r["path"]: r
        for r in _manifest()["capability_pack"]["resources"]
        if r["path"].startswith("stacks/")
    }
    expected = {}
    for overlay in list_overlays():
        for doc in overlay.docs:
            path = f"stacks/{overlay.id}/{doc['src']}"
            assert (PACK / path).read_bytes() == (overlay.root / doc["src"]).read_bytes(), path
            expected[path] = {
                "path": path,
                "kind": "contract",
                "install_to": doc["dest"],
                "project_types": list(overlay.supported_types),
                "stacks": [overlay.id],
            }
    assert stated == expected
    held = sorted(
        p.relative_to(PACK).as_posix() for p in (PACK / "stacks").rglob("*") if p.is_file()
    )
    assert held == sorted(expected)


def test_a_document_only_some_stacks_replace_is_written_for_the_others():
    stated = {r["path"]: r for r in _manifest()["capability_pack"]["resources"]}
    pipeline = stated["docs/data/architecture/PIPELINE_CONTRACT.md"]
    assert pipeline["stacks"] == ["python-dbt"] and pipeline["project_types"] == ["data"]


def test_a_boundary_reference_is_written_for_its_stack():
    """The same choice the level install makes with its boundary gate."""
    selection = json.loads((paths.GOVERNANCE_DIR / "ci/legacy-selection.json").read_text("utf-8"))
    by_stack = selection["variants"]["github"]["by_type"]["api"]["by_stack"]
    expected = {
        name: stack
        for stack, entry in by_stack.items()
        for name in entry["governed"]
        if name.startswith("governance/")
    }
    assert sorted(expected.values()) == BACKEND_STACKS
    stated = {r["path"]: r for r in _manifest()["capability_pack"]["resources"]}
    for name, stack in expected.items():
        assert stated[name]["stacks"] == [stack] and stated[name]["install_to"] == name
        assert stated[name]["project_types"] == ["api", "cli"]
        assert bundled_source(name) == PACK / name


# --- a profile-only project --------------------------------------------------------


@pytest.mark.parametrize("agent", AGENTS)
@pytest.mark.parametrize(("project_type", "stack"), TYPE_STACKS)
def test_the_pack_writes_what_level_four_writes_for_the_project_type_and_stack(
    tmp_path, agent, project_type, stack
):
    level, packed = tmp_path / "level", tmp_path / "packed"
    level.mkdir()
    packed.mkdir()
    _level(level, agent, project_type, stack=stack)
    preview = _preview(packed, project_type, agent, stack=stack)
    assert preview.resolution.ready and preview.notices == ()
    apply_install(preview)

    expected = [name for name in _contract_files(level) if name not in NOT_CONTRACTS]
    assert _contract_files(packed) == expected
    lock = json.loads((packed / pack_left.LOCK).read_text(encoding="utf-8"))
    assert sorted(lock["project_files"]) == expected
    for name in expected:
        # Text on both sides: the level install reads a document as text
        # when it adds the header, so a checkout's line endings may differ.
        installed = (level / name).read_text(encoding="utf-8")
        assert (packed / name).read_text(encoding="utf-8") == _strip_existing_header(installed), (
            name
        )
    assert not (packed / ".govkit/marker.json").exists()
    report = verify_lock(packed)
    assert report.ready and {state for _, state in report.project_files} == {"current"}


def test_the_type_stack_pairs_cover_every_project_type_and_overlay():
    assert sorted({t for t, _ in TYPE_STACKS}) == TYPES
    assert sorted({s for _, s in TYPE_STACKS if s}) == sorted(o.id for o in list_overlays())


@pytest.mark.parametrize(
    ("stack", "reason"),
    [
        (None, "the profile states no stack"),
        ("rust-axum", "no file is for the profile's stack rust-axum"),
    ],
)
def test_a_backend_profile_without_a_bundled_stack_gets_no_stack_document_and_is_told(
    tmp_path, stack, reason
):
    preview = _preview(tmp_path, "api", stack=stack)
    assert preview.resolution.ready
    (notice,) = preview.notices
    assert notice.startswith(f"architecture-contracts: not written because {reason}: ")
    assert "docs/backend/architecture/TECH_STACK.md" in notice
    apply_install(preview)
    assert not (tmp_path / "docs/backend/architecture/TECH_STACK.md").exists()
    assert not (tmp_path / "governance/backend/importlinter-reference.toml").exists()
    assert (tmp_path / "docs/backend/architecture/BOUNDARIES.md").is_file()


def test_a_profile_with_no_project_type_gets_the_shared_schemas_and_a_notice(tmp_path):
    preview = _preview(tmp_path, None)
    assert preview.resolution.ready and preview.notices
    apply_install(preview)
    assert _contract_files(tmp_path) == sorted(
        n for n in COPIED_SCHEMAS if n.startswith("governance/schemas/") and "prediction" not in n
    )


def test_gherkin_delivery_does_not_require_the_pack(tmp_path):
    preview = _preview(tmp_path, "api", capabilities=("gherkin-delivery",))
    assert preview.resolution.ready
    apply_install(preview)
    assert not (tmp_path / "docs").exists()


# --- beside the level install ------------------------------------------------------


@pytest.mark.parametrize("agent", AGENTS)
def test_contracts_a_level_install_wrote_are_left_and_the_apply_passes(tmp_path, agent):
    _level(tmp_path, agent, "api")
    before = {n: (tmp_path / n).read_bytes() for n in _contract_files(tmp_path)}
    preview = _preview(tmp_path, "api", agent)
    assert preview.resolution.ready
    apply_install(preview)
    assert {n: (tmp_path / n).read_bytes() for n in _contract_files(tmp_path)} == before
    states = dict(verify_lock(tmp_path).project_files)
    # A Markdown contract carries the level install's header, so it is not the pack's bytes.
    assert states["docs/backend/architecture/ARCH_CONTRACT.md"] == "left"
    assert states["governance/schemas/fix_record.schema.json"] == "current"
    assert (tmp_path / ".govkit/marker.json").is_file()


@pytest.mark.parametrize("agent", AGENTS)
@pytest.mark.parametrize(
    ("project_type", "stack"),
    [("api", "go-gin"), ("data", "databricks-lakehouse"), ("ui-nextjs", None)],
)
def test_a_level_install_after_the_pack_leaves_every_project_file(
    tmp_path, agent, project_type, stack, capsys
):
    apply_install(_preview(tmp_path, project_type, agent, stack=stack))
    listed = sorted(pack_left.destinations(tmp_path))
    before = {n: (tmp_path / n).read_bytes() for n in listed}
    capsys.readouterr()
    _level(tmp_path, agent, project_type, stack=stack)
    assert {n: (tmp_path / n).read_bytes() for n in listed} == before
    assert "(a project file of the pack lock)" in capsys.readouterr().out
    report = verify_lock(tmp_path)
    assert report.ready and {state for _, state in report.project_files} == {"current"}


def test_an_upgrade_with_force_does_not_overwrite_a_project_file_the_person_edited(tmp_path):
    apply_install(_preview(tmp_path, "api", stack="go-gin"))
    _level(tmp_path, "claude-code", "api", stack="go-gin")
    contract = tmp_path / "docs/backend/architecture/ARCH_CONTRACT.md"
    stack_document = tmp_path / "docs/backend/architecture/TECH_STACK.md"
    for edited in (contract, stack_document):
        edited.write_text("our own\n", encoding="utf-8")
    _upgrade(tmp_path)
    # Neither the governed copy nor the stack overlay wrote over them.
    assert contract.read_text(encoding="utf-8") == "our own\n"
    assert stack_document.read_text(encoding="utf-8") == "our own\n"
    untouched = tmp_path / "docs/backend/architecture/BOUNDARIES.md"
    assert untouched.read_bytes() == (PACK / "docs/backend/architecture/BOUNDARIES.md").read_bytes()


def test_without_a_stack_the_level_install_still_writes_the_stack_documents(tmp_path):
    apply_install(_preview(tmp_path, "api"))
    assert not (tmp_path / "docs/backend/architecture/TECH_STACK.md").exists()
    _level(tmp_path, "claude-code", "api")
    assert "govkit:editable" in (tmp_path / "docs/backend/architecture/TECH_STACK.md").read_text()


def _lock_listing(target, *names):
    (target / ".govkit").mkdir(exist_ok=True)
    (target / pack_left.LOCK).write_text(
        json.dumps({"project_files": dict.fromkeys(names, "sha256:" + "0" * 64)}), "utf-8"
    )


def test_stack_apply_leaves_a_document_the_lock_lists(tmp_path):
    from cli.cmd_stack import cmd_stack_apply

    _level(tmp_path, "claude-code", "api")
    name = "docs/backend/architecture/TECH_STACK.md"
    (tmp_path / name).write_text("ours\n", encoding="utf-8")
    other = (tmp_path / "docs/backend/architecture/TESTING.md").read_bytes()
    _lock_listing(tmp_path, name)
    cmd_stack_apply(argparse.Namespace(target=str(tmp_path), stack_id="go-gin", force=True))
    assert (tmp_path / name).read_text(encoding="utf-8") == "ours\n"
    assert (tmp_path / "docs/backend/architecture/TESTING.md").read_bytes() != other


@pytest.mark.parametrize(
    "content",
    ["{", "[]", '{"project_files": []}', '{"project_files": {"../outside.md": "x"}}'],
)
@pytest.mark.parametrize("command", ["apply", "upgrade", "stack"])
def test_a_lock_that_cannot_be_read_stops_a_level_command_before_it_writes(
    tmp_path, content, command, capsys
):
    from cli.cmd_stack import cmd_stack_apply

    if command != "apply":
        _level(tmp_path, "claude-code", "api")
    (tmp_path / ".govkit").mkdir(exist_ok=True)
    (tmp_path / pack_left.LOCK).write_text(content, encoding="utf-8")
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    with pytest.raises(SystemExit) as stopped:
        if command == "apply":
            _level(tmp_path, "claude-code", "api")
        elif command == "upgrade":
            _upgrade(tmp_path)
        else:
            cmd_stack_apply(argparse.Namespace(target=str(tmp_path), stack_id="go-gin", force=True))
    assert stopped.value.code == 1
    assert "pack-lock.json cannot be read" in capsys.readouterr().err
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before


# --- the lock, read as data --------------------------------------------------------


def test_no_lock_lists_nothing(tmp_path):
    assert pack_left.destinations(tmp_path) == frozenset()


def test_a_lock_without_project_files_lists_nothing(tmp_path):
    (tmp_path / ".govkit").mkdir()
    (tmp_path / pack_left.LOCK).write_text('{"files": {}}', encoding="utf-8")
    assert pack_left.destinations(tmp_path) == frozenset()


def test_the_lock_need_not_verify_to_be_read(tmp_path):
    _lock_listing(tmp_path, "docs/a.md", "governance/b.json")
    assert pack_left.destinations(tmp_path) == {"docs/a.md", "governance/b.json"}
    assert pack_left.paths_in(tmp_path) == {tmp_path / "docs/a.md", tmp_path / "governance/b.json"}


def test_a_lock_that_is_a_link_or_too_large_is_not_read(tmp_path):
    (tmp_path / ".govkit").mkdir()
    real = tmp_path / "elsewhere.json"
    real.write_text("{}", encoding="utf-8")
    (tmp_path / pack_left.LOCK).symlink_to(real)
    with pytest.raises(pack_left.LockUnreadable):
        pack_left.destinations(tmp_path)
    (tmp_path / pack_left.LOCK).unlink()
    (tmp_path / pack_left.LOCK).write_text(" " * (pack_left.MAX_BYTES + 1), encoding="utf-8")
    with pytest.raises(pack_left.LockUnreadable):
        pack_left.destinations(tmp_path)


@pytest.mark.parametrize("name", ["/abs.md", "a/../b.md", "a\\b.md", "", "./a.md"])
def test_a_listed_path_outside_the_project_makes_the_lock_unreadable(tmp_path, name):
    _lock_listing(tmp_path, name)
    with pytest.raises(pack_left.LockUnreadable):
        pack_left.destinations(tmp_path)


# --- previews that carry the pack's operations -------------------------------------


def test_a_discovery_preview_states_what_happens_to_each_project_file(tmp_path):
    from cli.discovery import discover
    from tests.test_discovery import accepted_profile

    source = accepted_profile(tmp_path, capabilities=(CONTRACTS_PACK,))
    name = "governance/schemas/fix_record.schema.json"

    def action():
        report = discover(tmp_path, profile_path=source)
        return {op["path"]: op["action"] for op in report.document["operations"]}[name]

    assert action() == "write"
    (tmp_path / name).parent.mkdir(parents=True)
    (tmp_path / name).write_bytes((PACK / name).read_bytes())
    assert action() == "current"
    (tmp_path / name).write_text("{}", encoding="utf-8")
    assert action() == "left"


@pytest.mark.parametrize("schema", ["migration-preview", "discovery"])
def test_the_preview_schemas_accept_every_project_file_state(schema):
    from cli.pack_store import PROJECT_FILE_STATES

    text = (paths.GOVERNANCE_DIR / "schemas" / f"{schema}.schema.json").read_text("utf-8")
    enums = [
        node["enum"]
        for node in _walk(json.loads(text))
        if isinstance(node.get("enum"), list) and {"create", "preserve", "protected"} <= set(node["enum"])
    ]  # fmt: skip
    assert len(enums) == 1 and set(PROJECT_FILE_STATES) <= set(enums[0])


def _walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


# --- found in review (pull request 358) --------------------------------------------


@pytest.mark.parametrize(
    ("entry", "from_root", "from_pack"),
    [
        ("governance/", "governance/approval_policy.yaml", "governance/backend/templates/plan.md"),
        ("docs/", "docs/CAPABILITY_PACKS.md", "docs/backend/architecture/BOUNDARIES.md"),
    ],
)
def test_a_folder_held_in_both_places_is_copied_from_both(tmp_path, entry, from_root, from_pack):
    """A custom manifest may name a folder above the moved ones."""
    from cli.install_common import copy_governed_or_shared

    copy_governed_or_shared([entry], tmp_path, None, False, "govkit@test")
    assert (tmp_path / from_root).is_file()
    assert (tmp_path / from_pack).is_file()


def test_a_flat_legacy_marker_is_read_as_no_pack_lock(tmp_path):
    (tmp_path / ".govkit").write_text("{}", encoding="utf-8")
    assert pack_left.destinations(tmp_path) == frozenset()


def test_the_unreadable_lock_message_names_a_step_that_works(tmp_path):
    (tmp_path / ".govkit").mkdir()
    (tmp_path / pack_left.LOCK).write_text("{", encoding="utf-8")
    with pytest.raises(pack_left.LockUnreadable) as refused:
        pack_left.destinations(tmp_path)
    # `govkit pack apply` reads the same lock and cannot replace an unreadable one.
    assert "pack apply" not in str(refused.value)
    assert "Restore" in str(refused.value)


@pytest.mark.parametrize("agent", AGENTS)
def test_an_agent_file_the_lock_lists_is_left_by_an_upgrade(tmp_path, agent, capsys):
    from cli.agent_layout import AGENT_LAYOUTS

    _level(tmp_path, agent, "api")
    skills = tmp_path / AGENT_LAYOUTS[agent].skills_dir
    listed = [next(p for p in sorted(skills.rglob("SKILL.md")))]
    if agent == "codex":
        listed.append(tmp_path / "AGENTS.md")  # a managed block
    for path in listed:
        path.write_text("ours\n", encoding="utf-8")
    _lock_listing(tmp_path, *(p.relative_to(tmp_path).as_posix() for p in listed))
    capsys.readouterr()
    _upgrade(tmp_path)
    for path in listed:
        assert path.read_text(encoding="utf-8") == "ours\n", path
    assert "(a project file of the pack lock)" in capsys.readouterr().out
