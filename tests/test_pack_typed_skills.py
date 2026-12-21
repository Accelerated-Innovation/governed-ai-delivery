"""A pack skill may be for some project types, and may also ship with the
level install (#320, ADR 0046).

Synthetic packs first; the bundled `gherkin-delivery` pack is covered in
`tests/test_gherkin_delivery_planning.py`.
"""

import json

import pytest
import yaml

from cli.agent_layout import AGENT_LAYOUTS
from cli.pack_loading import PackError, load_pack
from cli.pack_resolution import resolve_packs
from cli.pack_store import apply_install, preview_install, verify_lock
from cli.profiles import parse_profile
from tests.test_pack_store import snapshot, write_profile

BODY = """Read `docs/{{docs_area}}/architecture/BOUNDARIES.md`.
<!-- govkit:docs-area backend -->
Backend only.
<!-- /govkit:docs-area -->
<!-- govkit:docs-area data -->
Data only.
<!-- /govkit:docs-area -->
Use {{architecture_preflight_skill}}.
"""


def _skill(root, folder, name, body=BODY):
    (root / folder).mkdir(parents=True)
    (root / folder / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: Plan a feature.\n---\n{body}"
    )


def make(root, *, level_install=False):
    root.mkdir(parents=True)
    extra = {"level_install": True} if level_install else {}
    manifest = {
        "id": "sample",
        "name": "sample",
        "version": "1.0.0",
        "govkit_min_version": "0.0.0",
        "extension_type": "skills",
        "contract_sets": [],
        "skills": [
            {"path": "skills/always", "install_as": "sample-always"},
            {
                "path": "skills/plan",
                "install_as": "sample-plan",
                "project_types": ["api", "cli", "data"],
                **extra,
            },
            {
                "path": "skills/ui-plan",
                "install_as": "sample-ui-plan",
                "project_types": ["ui-react", "ui-angular", "ui-nextjs"],
                **extra,
            },
        ],
        "capability_pack": {
            "schema_version": 1,
            "provides": ["sample"],
            "requires": [],
            "conflicts": [],
            "resources": [{"path": "guide.md", "kind": "advisory"}],
        },
    }
    (root / "guide.md").write_text("# Guide\n")
    _skill(root, "skills/always", "sample-always", "Docs in docs/{{docs_area}}/ stay as written.\n")
    _skill(root, "skills/plan", "sample-plan")
    _skill(root, "skills/ui-plan", "sample-ui-plan", "UI planning.\n")
    (root / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    return root


def project(project_type, agent="claude-code"):
    return parse_profile(
        {
            "schema_version": 1,
            "source": {"reference": "policy.md", "authority": "accepted"},
            "repository": {"id": "service", "project_type": project_type, "stack": None},
            "integrations": {"agent": agent, "ci": "github"},
            "capabilities": [{"id": "sample"}],
            "policy": {
                "source": {"reference": "policy.md", "authority": "accepted"},
                "required_checks": [],
            },
        }
    )


def _installed(target, agent="claude-code"):
    base = target / AGENT_LAYOUTS[agent].skills_dir
    # A removal leaves the emptied folder behind, so count entry files.
    return sorted(p.parent.name for p in base.glob("*/SKILL.md"))


def _install(tmp_path, project_type, agent="claude-code", **pack):
    source = make(tmp_path / "source", **pack)
    target = tmp_path / "consumer"
    path = write_profile(target, project(project_type, agent))
    preview = preview_install(path, target, (load_pack(source),), govkit_version="0.21.1")
    return target, path, source, preview


# --- chosen by the profile's project type ---------------------------------------


@pytest.mark.parametrize("agent", ["claude-code", "codex", "copilot"])
@pytest.mark.parametrize(
    ("project_type", "chosen"),
    [
        ("api", "sample-plan"),
        ("cli", "sample-plan"),
        ("data", "sample-plan"),
        ("ui-react", "sample-ui-plan"),
        ("ui-nextjs", "sample-ui-plan"),
    ],
)
def test_a_typed_skill_installs_only_for_its_project_types(tmp_path, agent, project_type, chosen):
    target, _, _, preview = _install(tmp_path, project_type, agent)
    apply_install(preview)
    assert _installed(target, agent) == sorted(["sample-always", chosen])
    assert verify_lock(target).ready


def test_a_profile_with_no_project_type_gets_no_typed_skill_and_is_told(tmp_path):
    target, _, _, preview = _install(tmp_path, None)
    apply_install(preview)
    assert _installed(target) == ["sample-always"]
    (notice,) = preview.notices
    assert "sample-plan" in notice and "sample-ui-plan" in notice
    assert "project type" in notice
    assert json.loads(preview.to_json())["notices"] == [notice]


def test_a_typed_skill_is_written_for_the_projects_docs_area(tmp_path):
    target, _, _, preview = _install(tmp_path, "data")
    apply_install(preview)
    base = target / AGENT_LAYOUTS["claude-code"].skills_dir
    text = (base / "sample-plan/SKILL.md").read_text()
    assert "docs/data/architecture/BOUNDARIES.md" in text
    assert "Data only." in text and "Backend only." not in text
    assert "govkit:docs-area" not in text and "{{" not in text
    assert "govkit-architecture-preflight" in text
    # A skill for every project type is left as written: it was never rendered so.
    assert "docs/{{docs_area}}/" in (base / "sample-always/SKILL.md").read_text()
    # The pinned source keeps its tokens; only the native copy is rendered.
    pinned = next((target / ".govkit/packs/sample").glob("*/skills/plan/SKILL.md"))
    assert "{{docs_area}}" in pinned.read_text()
    assert verify_lock(target).ready


def test_changing_the_project_type_swaps_the_unedited_skill(tmp_path):
    target, path, source, preview = _install(tmp_path, "api")
    apply_install(preview)
    path.write_text(yaml.safe_dump(project("ui-react").document))
    again = preview_install(path, target, (load_pack(source),), govkit_version="0.21.1")
    apply_install(again)
    assert _installed(target) == ["sample-always", "sample-ui-plan"]
    # Back again: the folder the removal emptied is not mistaken for a copy.
    path.write_text(yaml.safe_dump(project("api").document))
    back = preview_install(path, target, (load_pack(source),), govkit_version="0.21.1")
    assert back.notices == ()
    apply_install(back)
    assert _installed(target) == ["sample-always", "sample-plan"]


def test_a_pack_without_typed_skills_locks_as_before(tmp_path):
    from tests.test_capability_packs import make_pack, profile

    source = make_pack(tmp_path / "source", skills=True)
    target = tmp_path / "consumer"
    path = write_profile(target, profile(["sample"]))
    preview = preview_install(path, target, (load_pack(source),), govkit_version="0.21.1")
    apply_install(preview)
    lock = json.loads((target / ".govkit/pack-lock.json").read_text())
    assert "skills_left" not in lock
    assert preview.notices == ()
    assert "notices" not in json.loads(preview.to_json())


@pytest.mark.parametrize(
    "entry",
    [
        {"project_types": []},
        {"project_types": ["api", "api"]},
        {"project_types": ["mainframe"]},
        {"project_types": "api"},
        {"level_install": "yes"},
    ],
)
def test_a_manifest_with_an_unusable_skill_entry_is_refused(tmp_path, entry):
    source = make(tmp_path / "source")
    manifest = yaml.safe_load((source / "manifest.yaml").read_text())
    manifest["skills"][1].update(entry)
    (source / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    with pytest.raises(PackError):
        load_pack(source)


# --- a skill the level install also ships ---------------------------------------


def _level_installed(target, name, agent="claude-code"):
    skill = target / AGENT_LAYOUTS[agent].skills_dir / name / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("Installed by the level install.\n")
    return skill


def test_a_skill_the_level_install_put_there_is_left_and_reported(tmp_path):
    source = make(tmp_path / "source", level_install=True)
    target = tmp_path / "consumer"
    path = write_profile(target, project("api"))
    existing = _level_installed(target, "sample-plan")
    before = snapshot(target)

    preview = preview_install(path, target, (load_pack(source),), govkit_version="0.21.1")

    assert snapshot(target) == before
    (notice,) = preview.notices
    assert "sample-plan" in notice and "already" in notice
    apply_install(preview)
    assert existing.read_text() == "Installed by the level install.\n"
    assert _installed(target) == ["sample-always", "sample-plan"]
    lock = json.loads((target / ".govkit/pack-lock.json").read_text())
    assert lock["skills_left"] == ["sample-plan"]
    history = json.loads((target / ".govkit/installation.json").read_bytes())
    assert history["skills_left"] == ["sample-plan"]
    assert existing.relative_to(target).as_posix() not in history["files"]
    assert not any("sample-plan/" in name for name in lock["files"])
    assert verify_lock(target).ready
    # Applying again changes nothing and still leaves it.
    again = preview_install(path, target, (load_pack(source),), govkit_version="0.21.1")
    apply_install(again)
    assert existing.read_text() == "Installed by the level install.\n"
    assert all(op.action == "preserve" for op in again.operations)


def test_once_the_level_copy_is_gone_the_pack_installs_its_own(tmp_path):
    import shutil

    source = make(tmp_path / "source", level_install=True)
    target = tmp_path / "consumer"
    path = write_profile(target, project("api"))
    existing = _level_installed(target, "sample-plan")
    apply_install(preview_install(path, target, (load_pack(source),), govkit_version="0.21.1"))
    shutil.rmtree(existing.parent)

    preview = preview_install(path, target, (load_pack(source),), govkit_version="0.21.1")
    apply_install(preview)

    assert preview.notices == ()
    assert "Backend only." in existing.read_text()
    assert "skills_left" not in json.loads((target / ".govkit/pack-lock.json").read_text())


def test_a_skill_the_pack_installed_is_still_protected_when_edited(tmp_path):
    """Leaving is for a copy this lock never owned. An edited pack-owned skill
    stays protected, as every pack resource is."""
    target, path, source, preview = _install(tmp_path, "api", level_install=True)
    apply_install(preview)
    skill = target / AGENT_LAYOUTS["claude-code"].skills_dir / "sample-plan/SKILL.md"
    skill.write_text("edited by the team\n")
    manifest = yaml.safe_load((source / "manifest.yaml").read_text())
    manifest["version"] = "1.0.1"
    (source / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    again = preview_install(path, target, (load_pack(source),), govkit_version="0.21.1")
    assert any(op.action == "protected" for op in again.operations)
    with pytest.raises(PackError, match="protected"):
        apply_install(again)


def test_an_existing_skill_is_still_protected_without_the_manifest_statement(tmp_path):
    source = make(tmp_path / "source")
    target = tmp_path / "consumer"
    path = write_profile(target, project("api"))
    _level_installed(target, "sample-plan")
    preview = preview_install(path, target, (load_pack(source),), govkit_version="0.21.1")
    with pytest.raises(PackError, match="protected"):
        apply_install(preview)


def test_a_lock_that_claims_a_left_skill_falsely_is_refused(tmp_path):
    target, _, _, preview = _install(tmp_path, "api", level_install=True)
    apply_install(preview)
    lock_path = target / ".govkit/pack-lock.json"
    lock = json.loads(lock_path.read_text())
    lock["skills_left"] = ["sample-plan"]
    lock_path.write_text(json.dumps(lock))
    assert not verify_lock(target).ready


# --- two packs, one skill name (review of #349) ---------------------------------


def _one_skill_pack(root, pack_id, project_types):
    root.mkdir(parents=True)
    manifest = {
        "id": pack_id,
        "name": pack_id,
        "version": "1.0.0",
        "govkit_min_version": "0.0.0",
        "extension_type": "skills",
        "contract_sets": [],
        "skills": [
            {"path": "skills/plan", "install_as": "shared-plan", "project_types": project_types}
        ],
        "capability_pack": {
            "schema_version": 1,
            "provides": [pack_id],
            "requires": [],
            "conflicts": [],
            "resources": [{"path": "guide.md", "kind": "advisory"}],
        },
    }
    (root / "guide.md").write_text("# Guide\n")
    _skill(root, "skills/plan", "shared-plan")
    (root / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    return load_pack(root)


def _both(project_type):
    document = dict(project(project_type).document)
    document["capabilities"] = [{"id": "first"}, {"id": "second"}]
    return parse_profile(document)


def _duplicates(tmp_path, project_type, second_types):
    catalog = (
        _one_skill_pack(tmp_path / "first", "first", ["api"]),
        _one_skill_pack(tmp_path / "second", "second", second_types),
    )
    result = resolve_packs(_both(project_type), catalog, govkit_version="0.21.1")
    return [d.code for d in result.decisions if d.code == "duplicate-skill"]


def test_a_skill_for_another_project_type_is_not_a_duplicate(tmp_path):
    """Only one of the two is installed for this project, so nothing collides."""
    assert _duplicates(tmp_path, "api", ["ui-react"]) == []


def test_two_skills_for_this_project_type_are_still_a_duplicate(tmp_path):
    assert _duplicates(tmp_path, "api", ["api", "cli"]) == ["duplicate-skill"]


def test_no_project_type_selects_neither_so_nothing_is_a_duplicate(tmp_path):
    assert _duplicates(tmp_path, None, ["api", "cli"]) == []


# --- a level command after a pack (#352, plan Section 5.9) -----------------------


def test_a_level_install_rewrites_a_pack_skill_that_still_holds_a_token(tmp_path):
    """A known limit, recorded and not wanted (ADR 0047). `govkit apply`
    renders every `.md` under the agent's skills folder again. A pack skill
    for every project type is installed as written, so one that holds a
    `{{docs_area}}` token is changed and the lock then reports drift. No
    bundled pack ships such a skill."""
    import argparse

    from cli.cmd_apply import cmd_apply

    target, _, _, preview = _install(tmp_path, "api")
    apply_install(preview)
    assert verify_lock(target).ready
    cmd_apply(
        argparse.Namespace(
            agent="claude-code", level="4", type="api", ci="github", stack=None,
            target=str(target), force=False, yes=True, dry_run=False,
        )
    )  # fmt: skip
    drift = verify_lock(target).decisions
    assert [d.subjects for d in drift] == [(".claude/skills/sample-always/SKILL.md",)]
