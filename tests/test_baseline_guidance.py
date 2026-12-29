"""Every agent is told the same three things about a baseline tag (#309).

The guidance is one block, byte-identical wherever it appears: the
behavior-contract rule, the spec-planning and implementation-plan skills
(backend and UI) and the level 4 and 5 entry instructions, for Claude Code,
Codex and Copilot. It applies only to a project that has a `baseline/*` tag, or
one that reports results and still needs its first. It names no service outside the repository.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from cli.pack_loading import bundled_catalog
from cli.preset_selection import preview_preset

REPO = Path(__file__).resolve().parent.parent
AGENTS = ("claude-code", "codex", "copilot")
HEADING = "## Baseline tag (skip unless this project has one)"

RULES = {
    "claude-code": "rules/generic/behavior-contract.md",
    "codex": "rules/generic/behavior-contract.md",
    "copilot": "instructions/generic/behavior-contract.instructions.md",
}
SKILLS = (
    "backend/govkit-spec-planning",
    "backend/govkit-implementation-plan",
    "ui/govkit-ui-spec-planning",
    "ui/govkit-ui-implementation-plan",
)
ENTRY = {
    "claude-code": "claude-md",
    "codex": "agents-md",
    "copilot": "copilot-instructions",
}


def _files() -> list[Path]:
    found = []
    for agent in AGENTS:
        root = REPO / "agents" / agent
        found.append(root / RULES[agent])
        found.extend(root / "skills" / skill / "SKILL.md" for skill in SKILLS)
        entries = sorted((root / ENTRY[agent]).glob("l[45]-*.md"))
        assert len(entries) == 11, agent
        found.extend(entries)
    return found


FILES = _files()
IDS = [str(path.relative_to(REPO / "agents")) for path in FILES]


def _block(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    assert text.count(HEADING) == 1, path
    rest = text.split(HEADING, 1)[1]
    end = rest.find("\n## ")
    return (rest if end < 0 else rest[:end]).strip()


def test_the_guidance_reaches_forty_eight_files():
    assert len(FILES) == 3 * (1 + 4 + 11)
    assert all(path.is_file() for path in FILES)


@pytest.mark.parametrize("path", FILES, ids=IDS)
def test_the_file_carries_the_guidance(path):
    assert _block(path)


def test_the_guidance_is_byte_identical_everywhere():
    assert len({_block(path) for path in FILES}) == 1


class TestTheBlock:
    @pytest.fixture(scope="class")
    def block(self) -> str:
        return _block(FILES[0])

    def test_it_applies_only_when_the_project_has_a_baseline_tag(self, block):
        assert "git tag --list 'baseline/*'" in block
        assert "skip this section" in block
        assert "you should not mention it" in block

    def test_a_reporting_project_without_a_tag_is_told_it_needs_a_first_baseline(self, block):
        flat = " ".join(block.split())
        assert "One exception: no tag is printed" in flat
        assert "`.govkit/profile.yaml` contains `publishing: true`" in flat
        assert "a person needs to tag the first one" in flat
        assert "Do not tag it yourself" in flat
        assert "If the fetch fails, say that you cannot tell whether a baseline exists" in flat
        # Tags missing from the clone are fetched and looked up again first.
        assert flat.index("then run the command above again") < flat.index("tag the first one")

    @pytest.mark.parametrize("publish", [True, False])
    def test_the_exception_reads_what_a_profile_records(self, publish):
        """The guidance matches a literal line, so the written profile must hold it."""
        profile = preview_preset(
            "spec-driven",
            repository="orders",
            catalog=bundled_catalog(),
            agent="codex",
            project_type="api",
            stack="python-fastapi",
            ci="github",
            pdg=publish,
        ).profile
        assert ("publishing: true" in yaml.safe_dump(profile.document)) is publish

    def test_it_says_to_show_what_planning_changed(self, block):
        assert "**Show what planning changed.**" in block
        assert "added, revised or removed" in block

    def test_a_new_baseline_is_a_persons_step(self, block):
        assert "**A definition change after the baseline needs a new baseline.**" in block
        assert "a person's step" in block
        assert "Never create, move or delete a `baseline/*` tag" in block

    def test_publishing_a_baseline_waits_for_the_person(self, block):
        flat = " ".join(block.split())
        assert (
            "Never create, move or delete a `baseline/*` tag yourself, and never run "
            "`govkit baseline publish` unless the person says so." in flat
        )

    def test_it_says_to_run_the_check_before_building(self, block):
        assert "**Run `govkit baseline check` before building.**" in block
        assert "govkit baseline check --feature <feature name>" in block
        for status in ("Exit 0", "Exit 1", "Exit 2"):
            assert status in block

    def test_it_needs_nothing_outside_the_repository(self, block):
        lowered = block.lower()
        for word in ("pdg", "graph", "authority", "commitment", "http"):
            assert word not in lowered

    def test_exit_0_claims_only_what_the_check_compares(self, block):
        """A tag above `Feature:` and data-form criteria are not compared (docs, Limits)."""
        flat = " ".join(block.split())
        assert "every definition equals the baseline" not in flat
        assert "no scenario or criterion it compares differs" in flat
        assert "a tag above `Feature:`" in flat
        assert "data-form criteria" in flat


@pytest.mark.parametrize("agent", AGENTS)
def test_the_rules_condition_does_not_switch_the_baseline_section_off(agent):
    """The rule applies only with a graph; its baseline section has its own condition."""
    text = (REPO / "agents" / agent / RULES[agent]).read_text(encoding="utf-8")
    opening = text[: text.index("## What a behavior contract changes")]
    assert "except its last section, `Baseline tag`" in " ".join(opening.split())
