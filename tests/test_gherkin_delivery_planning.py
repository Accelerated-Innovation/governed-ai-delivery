"""The planning skills install through the `gherkin-delivery` pack (#320, ADR 0046).

The real bundled pack, installed into a real project for all three agents.
No test shows that an agent follows a skill.
"""

import argparse
import json

import pytest
import yaml

from cli import paths
from cli.agent_layout import AGENT_LAYOUTS
from cli.marker import TYPE_AREA
from cli.pack_loading import bundled_catalog
from cli.pack_store import apply_install, preview_install, verify_lock
from cli.profiles import parse_profile
from cli.skill_templating import expand_skill_tokens
from tests.test_pack_store import snapshot, write_profile

AGENTS = ["claude-code", "codex", "copilot"]
BACKEND = ["govkit-architecture-preflight", "govkit-implementation-plan", "govkit-spec-planning"]
UI = [
    "govkit-ui-architecture-preflight",
    "govkit-ui-implementation-plan",
    "govkit-ui-spec-planning",
]
ALWAYS = "govkit-gherkin-delivery"
PACK = paths.REPO_ROOT / "extensions" / "gherkin-delivery"


def _project(project_type, agent):
    return parse_profile(
        {
            "schema_version": 1,
            "source": {"reference": "policy.md", "authority": "accepted"},
            "repository": {"id": "service", "project_type": project_type, "stack": None},
            "integrations": {"agent": agent, "ci": "github"},
            "capabilities": [{"id": "gherkin-delivery"}],
            "policy": {
                "source": {"reference": "policy.md", "authority": "accepted"},
                "required_checks": [],
            },
        }
    )


def _preview(target, project_type, agent):
    path = write_profile(target, _project(project_type, agent))
    return preview_install(path, target, bundled_catalog(), govkit_version="0.25.0")


def _installed(target, agent):
    base = target / AGENT_LAYOUTS[agent].skills_dir
    return sorted(p.parent.name for p in base.glob("*/SKILL.md"))


# --- one source ------------------------------------------------------------------


@pytest.mark.parametrize("agent", AGENTS)
@pytest.mark.parametrize("name", BACKEND + UI)
def test_the_pack_copy_equals_the_level_installs_copy(agent, name):
    """Four copies of each skill until levels are removed: they must not part."""
    area = "ui" if name in UI else "backend"
    level = paths.REPO_ROOT / "agents" / agent / "skills" / area / name
    pack = PACK / "skills" / name
    assert sorted(p.name for p in level.rglob("*")) == sorted(p.name for p in pack.rglob("*"))
    assert (level / "SKILL.md").read_bytes() == (pack / "SKILL.md").read_bytes()


def test_the_manifest_states_each_planning_skill_once_with_its_project_types():
    manifest = yaml.safe_load((PACK / "manifest.yaml").read_text(encoding="utf-8"))
    stated = {s["install_as"]: s for s in manifest["skills"]}
    assert sorted(stated) == sorted([ALWAYS, *BACKEND, *UI])
    for name in BACKEND:
        assert stated[name]["project_types"] == ["api", "cli", "data"]
    for name in UI:
        assert stated[name]["project_types"] == ["ui-react", "ui-angular", "ui-nextjs"]
    for name in BACKEND + UI:
        assert stated[name]["level_install"] is True and stated[name]["path"] == f"skills/{name}"
    assert "project_types" not in stated[ALWAYS] and "level_install" not in stated[ALWAYS]
    # Every project type GovKit knows is served by one of the two sets.
    assert set(TYPE_AREA) == {"api", "cli", "data", "ui-react", "ui-angular", "ui-nextjs"}


# --- a profile-only project --------------------------------------------------------


@pytest.mark.parametrize("agent", AGENTS)
@pytest.mark.parametrize("project_type", sorted(TYPE_AREA))
def test_a_profile_only_project_gets_the_planning_skills_for_its_type(
    tmp_path, agent, project_type
):
    preview = _preview(tmp_path, project_type, agent)
    assert preview.resolution.ready and preview.notices == ()
    apply_install(preview)

    chosen = UI if project_type.startswith("ui-") else BACKEND
    assert _installed(tmp_path, agent) == sorted([ALWAYS, *chosen])
    assert not (tmp_path / ".govkit/marker.json").exists()
    assert verify_lock(tmp_path).ready
    area = TYPE_AREA[project_type]
    for name in chosen:
        text = (tmp_path / AGENT_LAYOUTS[agent].skills_dir / name / "SKILL.md").read_text("utf-8")
        assert "{{" not in text and "govkit:docs-area" not in text
        # The bytes are the level install's for this docs area.
        source = (PACK / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        assert text == expand_skill_tokens(source, area)
        assert "## Project contracts that are not installed" in text


def test_a_profile_with_no_project_type_is_told_why_it_has_no_planning_skill(tmp_path):
    preview = _preview(tmp_path, None, "claude-code")
    apply_install(preview)
    assert _installed(tmp_path, "claude-code") == [ALWAYS]
    (notice,) = preview.notices
    assert "project type" in notice and "govkit-spec-planning" in notice


# --- beside the level install ------------------------------------------------------


def _level_four(target, agent, project_type="api"):
    from cli.cmd_apply import cmd_apply

    cmd_apply(
        argparse.Namespace(
            agent=agent, level="4", type=project_type, ci="github", stack=None,
            target=str(target), force=False, yes=True, dry_run=False,
        )
    )  # fmt: skip


@pytest.mark.parametrize("agent", AGENTS)
def test_the_level_installs_planning_skills_are_left_and_reported(tmp_path, agent):
    _level_four(tmp_path, agent)
    base = tmp_path / AGENT_LAYOUTS[agent].skills_dir
    held = {name: (base / name / "SKILL.md").read_bytes() for name in BACKEND}
    before = snapshot(tmp_path)

    preview = _preview(tmp_path, "api", agent)
    assert {k: v for k, v in snapshot(tmp_path).items() if k != ".govkit/profile.yaml"} == before
    assert not any(op.action == "protected" for op in preview.operations)
    (notice,) = preview.notices
    for name in BACKEND:
        assert name in notice
    apply_install(preview)

    for name in BACKEND:
        assert (base / name / "SKILL.md").read_bytes() == held[name]
    assert (base / ALWAYS / "SKILL.md").is_file()
    lock = json.loads((tmp_path / ".govkit/pack-lock.json").read_text())
    assert lock["skills_left"] == BACKEND
    assert verify_lock(tmp_path).ready


# --- guidance gaps found in the review of pull request 349 -----------------------
# The pack copy is read here; the equality test above covers the agents' copies.


def _skill_text(name):
    return (PACK / "skills" / name / "SKILL.md").read_text(encoding="utf-8")


def test_implementation_planning_stops_for_a_preflight_that_is_not_ready():
    """Spec planning stops for these outcomes; a plan must not be written
    past them either."""
    text = _skill_text("govkit-implementation-plan")
    inputs = text[text.index("## Inputs") : text.index("## Planning Requirements")]
    assert "`preflight_outcome`" in inputs
    assert "`adr-required` or `blocked`" in inputs
    assert "write no plan" in inputs


def test_the_ui_checklist_keeps_hooks_and_stores_out_of_server_components():
    text = _skill_text("govkit-ui-implementation-plan")
    order = text[text.index("## Implementation Order") :]
    assert "Client Components only" in order
    assert "Server Component" in order
    assert "backend API adapter" in order


def test_the_ui_checklist_paths_follow_the_projects_source_root():
    text = _skill_text("govkit-ui-implementation-plan")
    order = text[text.index("## Implementation Order") : text.index("### 1. Types")]
    assert "source root" in order and "`src/`" in order


# --- a level command after the pack (#352, plan Section 5.9) ---------------------


@pytest.mark.parametrize("agent", AGENTS)
@pytest.mark.parametrize("project_type", ["api", "data", "ui-nextjs"])
def test_a_level_install_after_the_pack_leaves_the_packs_skills_equal_to_the_lock(
    tmp_path, agent, project_type
):
    """`govkit apply` renders every skill in the agent's folder again. The
    pack's planning skills are already written for the project type, so their
    bytes do not change and the lock still verifies."""
    apply_install(_preview(tmp_path, project_type, agent))
    assert verify_lock(tmp_path).ready
    _level_four(tmp_path, agent, project_type)
    assert verify_lock(tmp_path).ready
