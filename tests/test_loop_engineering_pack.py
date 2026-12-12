"""The opt-in `loop-engineering` pack: the feature loop (L11a), the goal prompt (L11b), the pull request loop (L11c), the run record (L11d) and the maintenance pass (L11e).

The skill is prose an agent follows, so these tests pin the parts of it that
restate GovKit's own contract: the exit statuses, the reason codes and their
groups, and the stop rules the maintainer decided. They do not show that an
agent follows the skill.
"""

import copy
import inspect
import json
import re
import shutil
from types import SimpleNamespace

import jsonschema
import pytest
import yaml

from cli import (
    cmd_evidence,
    cmd_maintain,
    feature_verdict,
    features,
    maintenance,
    pack_loading,
    paths,
    posture,
)
from cli.agent_layout import AGENT_LAYOUTS
from cli.check_models import State
from cli.evidence import Outcome
from cli.pack_loading import PackError, bundled_catalog
from cli.pack_resolution import resolve_packs
from cli.pack_store import apply_install, preview_install, verify_lock
from cli.version import GOVKIT_VERSION
from tests.test_capability_packs import profile
from tests.test_pack_store import snapshot, write_profile

PACK = "loop-engineering"
SUPPORTED = "claude-code"
SKILL = "govkit-loop-engineering-feature"
ROOT = paths.EXTENSION_PACKS_DIR / PACK
SOURCE = ROOT / "skills" / SKILL
GOAL = "govkit-loop-engineering-goal"
GOAL_SOURCE = ROOT / "skills" / GOAL
PULL = "govkit-loop-engineering-pull-request"
PULL_SOURCE = ROOT / "skills" / PULL
MAINTENANCE = "govkit-loop-engineering-maintenance"
MAINTENANCE_SOURCE = ROOT / "skills" / MAINTENANCE
# Every way a maintenance pass ends, as the line the agent writes.
PASS_FINISHES = ("nothing to report", "findings for a person", "could not finish")
REFERENCES = {
    MAINTENANCE: ("maintenance-pass.md", "claude-code.md"),
    SKILL: ("feature-loop.md", "claude-code.md", "run-record.md"),
    GOAL: ("goal-prompt.md", "claude-code.md"),
    PULL: ("pull-request-loop.md", "claude-code.md", "run-record.md"),
}
# Every way the pull request loop stops, as the line the agent writes.
PULL_STOPS = (
    "check passed",
    "feature needs a person",
    "no progress",
    "local and CI disagree",
    "push limit",
    "cannot continue",
)
# Every stop rule, as a goal condition states it for a feature called NAME.
STOP_PHRASES = (
    "printed `Feature NAME: DONE`",
    "printed `Feature NAME: ESCALATE`",
    "printed no `Feature NAME:` line (it could not start)",
    "two rounds in a row gave the same reason codes",
    "your last message holds the line `Loop stopped: nothing to change` (the line is enough",
    "rounds have run",
)


def _text(*parts: str) -> str:
    return SOURCE.joinpath(*parts).read_text(encoding="utf-8")


def _goal(*parts: str) -> str:
    return GOAL_SOURCE.joinpath(*parts).read_text(encoding="utf-8")


def _pull(*parts: str) -> str:
    return PULL_SOURCE.joinpath(*parts).read_text(encoding="utf-8")


def _maintenance(*parts: str) -> str:
    return MAINTENANCE_SOURCE.joinpath(*parts).read_text(encoding="utf-8")


def _pack():
    return next(pack for pack in bundled_catalog() if pack.id == PACK)


def _codes(section: str) -> set[str]:
    return set(re.findall(r"`([a-z]+(?:-[a-z]+)+)`", section))


class TestPack:
    def test_it_provides_one_capability_and_requires_nothing(self):
        pack = _pack()
        assert pack.provides == ("loop-engineering",)
        assert not pack.requires and not pack.conflicts
        result = resolve_packs(
            profile([PACK], agent=SUPPORTED), bundled_catalog(), govkit_version=GOVKIT_VERSION
        )
        assert result.ready, result.decisions
        assert {p.id for p in result.packs} == {PACK}

    def test_it_adds_no_check(self):
        manifest = yaml.safe_load((ROOT / "manifest.yaml").read_text(encoding="utf-8"))
        assert "checks" not in manifest["capability_pack"]
        assert not list(ROOT.rglob("*.py"))

    def test_each_skill_source_name_and_install_name_are_the_same(self):
        skills = {skill.install_as for skill in _pack().skills}
        assert skills == {SKILL, GOAL, PULL, MAINTENANCE}
        for name in skills:
            source = ROOT / "skills" / name
            text = (source / "SKILL.md").read_text(encoding="utf-8")
            frontmatter = yaml.safe_load(text.split("---", 2)[1])
            assert source.name == frontmatter["name"] == name
            assert set(frontmatter) == {"name", "description"}

    def test_it_supports_claude_code_only(self):
        # Maintainer decision of 2026-12-09 (#322): the guidance was written
        # for and tried with Claude Code only.
        assert _pack().agents == (SUPPORTED,)

    def test_it_installs_and_verifies_for_claude_code(self, tmp_path):
        target = tmp_path / "consumer"
        source = write_profile(target, profile([PACK], agent=SUPPORTED))
        apply_install(
            preview_install(source, target, bundled_catalog(), govkit_version=GOVKIT_VERSION)
        )
        assert verify_lock(target).ready
        for name, references in REFERENCES.items():
            native = target / AGENT_LAYOUTS[SUPPORTED].skills_dir / name
            assert (native / "SKILL.md").is_file()
            for reference in references:
                bundled = ROOT / "skills" / name / "references" / reference
                assert (native / "references" / reference).read_bytes() == bundled.read_bytes()
        assert not (target / ".govkit" / "marker.json").exists()
        before = snapshot(target)
        apply_install(
            preview_install(source, target, bundled_catalog(), govkit_version=GOVKIT_VERSION)
        )
        assert snapshot(target) == before

    @pytest.mark.parametrize("agent", sorted(set(AGENT_LAYOUTS) - {SUPPORTED}))
    def test_another_agent_is_refused_and_nothing_is_installed(self, tmp_path, agent):
        result = resolve_packs(
            profile([PACK], agent=agent), bundled_catalog(), govkit_version=GOVKIT_VERSION
        )
        assert not result.ready and not result.packs
        (decision,) = result.decisions
        assert decision.code == "agent-integration"
        # The reason names the pack, the agent that was asked for and the one supported.
        assert f"{PACK} supports {SUPPORTED} only" in decision.message
        assert f"this profile's agent is {agent}" in decision.message

        target = tmp_path / "consumer"
        source = write_profile(target, profile([PACK], agent=agent))
        before = snapshot(target)
        preview = preview_install(source, target, bundled_catalog(), govkit_version=GOVKIT_VERSION)
        # The refusal to apply states the reason, not only that there is one.
        with pytest.raises(PackError, match=f"unresolved.*{PACK} supports {SUPPORTED} only"):
            apply_install(preview)
        assert snapshot(target) == before

    @pytest.mark.parametrize("agent", sorted(set(AGENT_LAYOUTS) - {SUPPORTED}))
    def test_an_install_made_before_the_change_is_kept_and_reported(self, tmp_path, agent):
        # A Codex or Copilot project that installed the pack when it supported
        # every agent: its files still verify, a later apply is refused with
        # the reason, and nothing is removed.
        earlier = tmp_path / "earlier" / PACK
        shutil.copytree(ROOT, earlier)
        manifest = yaml.safe_load((earlier / "manifest.yaml").read_text(encoding="utf-8"))
        del manifest["capability_pack"]["agents"]
        manifest["version"] = "1.4.2"
        (earlier / "manifest.yaml").write_text(yaml.safe_dump(manifest), encoding="utf-8")
        catalog = (pack_loading.load_pack(earlier, source_kind="bundled"),)

        target = tmp_path / "consumer"
        source = write_profile(target, profile([PACK], agent=agent))
        apply_install(preview_install(source, target, catalog, govkit_version=GOVKIT_VERSION))
        installed = snapshot(target)
        assert (target / AGENT_LAYOUTS[agent].skills_dir / SKILL / "SKILL.md").is_file()
        assert verify_lock(target).ready

        preview = preview_install(source, target, bundled_catalog(), govkit_version=GOVKIT_VERSION)
        assert [d.code for d in preview.resolution.decisions] == ["agent-integration"]
        with pytest.raises(PackError, match="unresolved"):
            apply_install(preview)
        assert snapshot(target) == installed
        assert verify_lock(target).ready

    @pytest.mark.parametrize("agent", sorted(AGENT_LAYOUTS))
    def test_a_pin_on_the_earlier_version_is_refused_as_a_pin(self, tmp_path, agent):
        # The pin is checked before the agent, so the reason is the pin's.
        target = tmp_path / "consumer"
        pin = {"id": PACK, "version": "1.4.2", "source": "bundled"}
        source = write_profile(target, profile([PACK], agent=agent, pins=[pin]))
        preview = preview_install(source, target, bundled_catalog(), govkit_version=GOVKIT_VERSION)
        assert [d.code for d in preview.resolution.decisions] == ["unavailable-pin"]

    def test_an_edited_skill_is_protected_when_the_pack_is_taken_out(self, tmp_path):
        target = tmp_path / "consumer"
        source = write_profile(target, profile([PACK], agent=SUPPORTED))
        apply_install(
            preview_install(source, target, bundled_catalog(), govkit_version=GOVKIT_VERSION)
        )
        skill = target / AGENT_LAYOUTS[SUPPORTED].skills_dir / SKILL / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + "\nmine\n", encoding="utf-8")
        source = write_profile(target, profile([], agent=SUPPORTED))
        preview = preview_install(source, target, bundled_catalog(), govkit_version=GOVKIT_VERSION)
        assert "protected" in {op.action for op in preview.operations}
        with pytest.raises(PackError):
            apply_install(preview)
        assert skill.read_text(encoding="utf-8").endswith("mine\n")

    def test_every_reference_a_skill_links_exists(self):
        for name, references in REFERENCES.items():
            source = ROOT / "skills" / name
            text = (source / "SKILL.md").read_text(encoding="utf-8")
            links = re.findall(r"\]\((references/[^)]+)\)", text)
            assert {link.removeprefix("references/") for link in links} == set(references)
            for link in links:
                assert source.joinpath(link).is_file(), link


class TestTheSkillRestatesTheContract:
    def test_the_exit_statuses_are_the_answers(self):
        table = _text("SKILL.md").split("| Exit | State |")[1].split("\n\n")[0]
        rows = {
            int(exit_code): state
            for exit_code, state in re.findall(r"^\| (\d) \| `(\w+)` \|", table, re.MULTILINE)
        }
        assert rows == {code: state for state, code in feature_verdict.EXIT_CODES.items()}
        assert "| 2 | The run could not start |" in table

    def test_the_state_line_is_the_line_govkit_prints(self):
        """The pilot of 2026-11-28: an agent could not show an exit status, and read this line."""
        printed = {
            state: feature_verdict.render({"feature": "NAME", "state": state, "reasons": []})
            for state in feature_verdict.EXIT_CODES
        }
        for text in (_text("SKILL.md"), _text("references", "feature-loop.md")):
            for state, output in printed.items():
                line = output.splitlines()[0]
                assert line == f"Feature NAME: {state.upper()}"
                assert f"`{line.replace('NAME', '<name>')}`" in text, (state, line)
        assert "A run that could not start prints no such line." in _text("SKILL.md")
        assert "Run `govkit conform` as a command of its own" in _text("SKILL.md")

    def test_every_reason_code_is_in_the_group_the_code_gives_it(self):
        guide = _text("references", "feature-loop.md")
        act = guide.split("### Reasons you can act on")[1].split("###")[0]
        now = guide.split("### Reasons that need a person now")[1].split("###")[0]
        later = guide.split("### Reasons that need a person once")[1].split("## The stop rules")[0]
        assert _codes(act) >= set(feature_verdict._AGENT)
        assert _codes(now) == set(feature_verdict._NOW)
        assert _codes(later) == set(feature_verdict._PERSON)
        named = (
            set(feature_verdict._AGENT) | set(feature_verdict._NOW) | set(feature_verdict._PERSON)
        )
        assert named == set(feature_verdict.CODES)
        # Nothing that needs a person is listed as something the agent can act on.
        assert not _codes(act) & (set(feature_verdict._NOW) | set(feature_verdict._PERSON))

    def test_the_order_of_the_states_is_the_codes_order(self):
        guide = _text("references", "feature-loop.md")
        order = re.findall(r"^\d\. `(\w+)`", guide, re.MULTILINE)
        assert order == [state for state, _ in feature_verdict._GROUPS] + [feature_verdict.DONE]

    def test_the_round_runs_tests_then_record_then_the_answer(self):
        round_steps = _text("SKILL.md").split("## One round")[1].split("| Exit |")[0]
        commands = _text("references", "feature-loop.md").split("```")[1]
        for text in (round_steps, commands):
            record = text.index("govkit evidence --target . --record")
            assert text.index("test") < record < text.index("govkit conform")
        assert "--feature <name>" in _text("references", "feature-loop.md")


class TestTheStopRules:
    """The maintainer's decisions of 2026-11-27 and 2026-11-28."""

    def test_the_rules_are_stated_with_the_default_limit(self):
        rules = _text("SKILL.md").split("## Stop rules")[1].split("##")[0]
        assert "The state is `escalate`." in rules
        assert "Two rounds in a row give the same set of reason codes." in rules
        assert "round limit" in rules
        assert "nothing the reasons call for that you may do" in rules
        assert len(re.findall(r"^- ", rules, re.MULTILINE)) == 4
        assert "It is 10 unless the person states another number." in _text("SKILL.md")

    def test_no_progress_compares_codes_and_every_conform_run_counts(self):
        guide = _text("references", "feature-loop.md")
        assert "Compare the codes, not the messages." in guide
        assert "Count a round each time you run `govkit conform --feature`." in guide

    def test_a_round_with_no_change_is_not_run(self):
        """Decided on 2026-11-28: the pilot's agent repeated the commands and stopped on that."""
        assert "do not run the round: stop, as the stop rules say" in _text("SKILL.md")
        rules = _text("SKILL.md").split("## Stop rules")[1].split("##")[0]
        assert "Do not run the commands again to see whether the answer changes." in rules
        guide = _text("references", "feature-loop.md")
        assert (
            "| Nothing to change | The state is `continue` and there is nothing the reasons call for"
            in guide
        )
        section = guide.split("### Nothing to change")[1].split("## ")[0]
        assert "Stop without running the round when:" in section
        assert "A person decides what happens next." in section
        # What drives the loop can read a line. It cannot check the reasoning.
        for text in (rules, section):
            assert "Write the line `Loop stopped: nothing to change`" in text
        assert "Do not stop on it before the first round" in rules
        assert "It never applies before the first round." in section

    def test_a_round_that_only_runs_the_commands_again_is_allowed_when_a_reason_calls_for_it(self):
        """`results-stale` is cleared by running the tests again, with no file changed."""
        step = _text("SKILL.md").split("## One round")[1].split("2. Run the tests.")[0]
        assert "Do what the reasons call for." in step
        assert "For `results-stale` that is only running the tests again." in step
        assert "if there is nothing the reasons call for that you may do" in step
        rules = _text("SKILL.md").split("## Stop rules")[1].split("##")[0]
        assert "there is nothing the reasons call for that you may do" in rules
        section = _text("references", "feature-loop.md").split("### Nothing to change")[1]
        assert "not always a change to a file" in section.split("## ")[0]

    def test_the_loop_reads_the_text_output_not_json(self):
        """With `--json` GovKit prints a document and no state line."""
        guide = _text("references", "feature-loop.md")
        commands = guide.split("## Reading the answer")[0]
        assert "Do not add `--json`" in commands
        assert "prints no state line" in commands
        assert "Add `--json` to read" not in guide
        for prompt in (
            _goal("references", "goal-prompt.md").split("## The prompt")[1],
            _text("references", "claude-code.md"),
        ):
            assert "--json" not in prompt.split("```")[1]
        assert "without `--json`" in _goal("references", "goal-prompt.md")

    def test_a_first_answer_can_run_a_check_that_writes(self):
        first = _goal("references", "goal-prompt.md").split("## A first answer")[1].split("## ")[0]
        assert "It writes nothing." not in first
        assert "The command writes no file itself." in first
        assert "can write files" in first

    def test_the_report_gives_the_reasons_as_printed(self):
        report = _text("SKILL.md").split("## What you report when you stop")[1]
        assert "as GovKit printed them" in report and "Which stop rule applied." in report

    def test_done_may_not_be_reached_by_weakening_and_is_not_approval(self):
        forbidden = _text("SKILL.md").split("## What you must not do")[1].split("##")[0]
        for phrase in (
            "`acceptance.feature`", "`eval_criteria.yaml`", "an existing test",
            "skip a test", "paid evaluation", "approved, reviewed or ready to merge",
        ):  # fmt: skip
            assert phrase in forbidden, phrase
        # A changed test is reported only where accepted policy protects tests.
        assert "only where the project's accepted policy protects its tests" in forbidden
        assert "an edit GovKit does not report is still not allowed" in forbidden
        assert "It is not review, approval or a gate." in (ROOT / "README.md").read_text(
            encoding="utf-8"
        )


class TestClaudeCodeGuidance:
    def test_the_goal_condition_names_every_stop_rule(self):
        guide = _text("references", "claude-code.md")
        condition = guide.split("```")[1]
        assert condition.lstrip().startswith("/goal Follow the " + SKILL)
        for phrase in STOP_PHRASES:
            assert phrase.replace("NAME", "07_invoice_approval") in condition, phrase
        assert "10 rounds have run" in condition
        # No exit status: the agent cannot show one under the permissions the file names.
        assert "exited" not in condition
        assert "`govkit conform ...; echo $?` is refused" in guide

    def test_it_says_what_was_checked_and_when(self):
        guide = _text("references", "claude-code.md")
        assert "checked against the Claude Code documentation on 2026-11-27" in guide
        assert "was run with Claude Code 2.1.302 on 2026-11-28" in guide
        assert "This file applies to Claude Code only." in guide

    def test_an_unattended_run_needs_its_permissions_granted_first(self):
        section = _text("references", "claude-code.md").split("## Running without a person")[1]
        section = section.split("##")[0]
        assert "cannot answer a permission prompt" in section
        assert "Allow those and no more" in section
        assert "does not list it in `claude --help`" in section
        assert "the whole line is refused" in section

    def test_a_stop_hook_may_block_only_on_continue(self):
        guide = _text("references", "claude-code.md")
        assert "it must block only on exit status 1" in guide

    def test_govkit_does_not_run_the_loop(self):
        for text in (_text("SKILL.md"), (ROOT / "README.md").read_text(encoding="utf-8")):
            assert "GovKit does not run th" in text


class TestTheGoalPromptSkill:
    """L11b. The maintainer's decisions of 2026-11-28."""

    def test_the_prompt_names_every_stop_rule_and_the_feature_loop_skill(self):
        prompt = _goal("references", "goal-prompt.md").split("## The prompt")[1].split("```")[1]
        assert prompt.lstrip().startswith("Follow the " + SKILL + " skill for feature <name>.")
        for phrase in STOP_PHRASES:
            assert phrase.replace("NAME", "<name>") in prompt, phrase
        assert "<round limit> rounds have run" in prompt
        assert "exited" not in prompt

    def test_the_prompt_and_the_claude_code_example_state_the_same_condition(self):
        prompt = _goal("references", "goal-prompt.md").split("## The prompt")[1].split("```")[1]
        example = _text("references", "claude-code.md").split("```")[1]
        condition = prompt.split("What the person starting the loop states:")[0].strip()
        filled = condition.replace("<name>", "07_invoice_approval").replace("<round limit>", "10")
        assert example.strip() == "/goal " + filled

    def test_the_prompt_carries_every_input_the_feature_loop_asks_for(self):
        prompt = _goal("references", "goal-prompt.md").split("## The prompt")[1].split("```")[1]
        for label in (
            "Feature:", "Request file:", "Base commit:", "Accepted policy checkout:",
            "Test command:", "Record command: govkit evidence --target . --record",
            "Checks the loop may execute:", "Round limit:",
        ):  # fmt: skip
            assert "- " + label in prompt, label
        conform = next(line for line in prompt.splitlines() if "Conform command" in line)
        for option in ("--request", "--policy-target", "--base", "--feature <name>"):
            assert option in conform, option
        assert "--execute-check" not in conform
        asked = _text("SKILL.md").split("## Before the first round")[1].split("## One round")[0]
        for phrase in ("feature's name", "request file", "base commit", "policy checkout",
                       "command that runs the tests", "round limit"):  # fmt: skip
            assert phrase in asked, phrase
        assert GOAL in asked

    def test_a_value_is_a_proposal_until_the_person_confirms_it(self):
        skill = _goal("SKILL.md")
        proposals = skill.split("## Proposals")[1].split("##")[0]
        assert "Mark each one as a proposal." in proposals
        assert "Do not make up a path, a commit or a command." in proposals
        assert "Put a value in the prompt only after the person confirmed it." in proposals
        assert "Never add a check to the prompt yourself." in proposals
        inputs = _goal("references", "goal-prompt.md").split("## The inputs")[1].split("## ")[0]
        assert "Never propose the working tree" in inputs
        assert "It must write JUnit XML." in inputs

    def test_it_writes_no_file_and_starts_no_loop(self):
        forbidden = _goal("SKILL.md").split("## What you must not do")[1].split("##")[0]
        for phrase in (
            "Do not write the prompt, or anything else, to a file.",
            "Do not start the loop, and do not run a round.",
            "Do not write a request file or a policy file.",
            "Do not leave a stop rule out of the prompt",
            "Do not call the prompt reviewed or approved.",
        ):
            assert phrase in forbidden, phrase
        assert "You do not start it." in _goal("SKILL.md")
        assert "You still do not start the loop." in _goal("references", "claude-code.md")

    def test_what_it_forecasts_from_the_feature_uses_the_codes_reasons(self):
        guide = _goal("references", "goal-prompt.md")
        forecast = guide.split("## Read the feature first")[1].split("## The inputs")[0]
        assert _codes(forecast) == {"result-owed", "criteria-not-compared", "no-scenarios"}
        assert _codes(forecast) <= set(feature_verdict._PERSON)
        assert "`paid` or `human`" in forecast
        assert "These are forecasts from reading the files. GovKit's answer decides." in forecast

    def test_a_first_answer_is_asked_for_before_the_loop(self):
        """The pilot needed three policy fixes before done was reachable."""
        first = _goal("references", "goal-prompt.md").split("## A first answer")[1].split("## ")[0]
        assert "with nothing changed" in first
        assert "`check-not-satisfied`" in first and "A loop cannot clear it." in first
        assert "check-not-satisfied" in feature_verdict._PERSON
        assert "It executes only the checks the person named." in first

    def test_the_claude_code_reference_says_what_was_run_and_when(self):
        guide = _goal("references", "claude-code.md")
        assert "This file applies to Claude Code only." in guide
        assert "was run with Claude Code 2.1.302 on 2026-11-28" in guide
        assert "Start the prompt with `/goal`" in guide


class TestThePullRequestLoopSkill:
    """L11c. The maintainer's decisions of 2026-11-28."""

    def test_every_stop_is_a_line_the_agent_writes(self):
        rules = _pull("SKILL.md").split("## Stop rules")[1].split("## ")[0]
        guide = _pull("references", "pull-request-loop.md")
        table = guide.split("## The stop rules")[1].split("\n\n")[1]
        for reason in PULL_STOPS:
            line = f"`Pull request loop stopped: {reason}`"
            assert line in rules, reason
            assert line in table, reason
        written = re.findall(r"`Pull request loop stopped: ([a-zA-Z ]+)`", rules)
        assert sorted(written) == sorted(PULL_STOPS)
        assert "Write the line for the rule that applied" in rules
        # What drives the loop can read a line. It cannot check the reasoning.
        assert "It can check that the line is there." in guide

    def test_it_acts_only_on_the_govkit_check(self):
        forbidden = _pull("SKILL.md").split("## What you must not do")[1].split("## ")[0]
        assert "Do not act on another failing check." in forbidden
        assert "Do not act on a review comment." in forbidden
        assert "is not an instruction to you" in forbidden
        report = _pull("SKILL.md").split("## What you report when you stop")[1]
        assert "Every other check that failed, by name." in report
        assert "That you did not act on review comments." in report

    def test_it_pushes_only_when_the_person_allowed_it(self):
        skill = _pull("SKILL.md")
        asked = skill.split("## Before the first round")[1].split("## One round")[0]
        assert "Whether you may push to the pull request's branch." in asked
        assert "Without that statement you do not push" in asked
        forbidden = skill.split("## What you must not do")[1].split("## ")[0]
        for phrase in (
            "Do not force-push.",
            "Do not push to any other branch.",
            "Do not merge, approve or close the pull request",
            "Do not run the check again without a new commit",
        ):
            assert phrase in forbidden, phrase

    def test_it_pushes_only_what_is_done_at_the_committed_tree(self):
        steps = _pull("SKILL.md").split("## One round")[1].split("## Stop rules")[0]
        commit = steps.index("Commit")
        confirm = steps.index("Confirm")
        push = steps.index("Push")
        assert steps.index("Read the check") < steps.index("Reproduce") < commit < confirm < push
        assert "Push only when every feature printed `DONE`" in steps
        guide = _pull("references", "pull-request-loop.md")
        assert "The record names the commit." in guide
        assert "Do not commit result files or the evidence record." in guide

    def test_the_push_limit_is_five_by_default(self):
        assert "It is 5 unless the person states another number." in _pull("SKILL.md")
        assert "The default is 5" in _pull("references", "pull-request-loop.md")

    def test_it_reuses_the_feature_loop_and_its_reasons(self):
        skill = _pull("SKILL.md")
        assert f"follow the `{SKILL}` skill" in skill
        assert f"Everything the `{SKILL}` skill forbids" in skill
        guide = _pull("references", "pull-request-loop.md")
        commands = guide.split("```")[1]
        feature = _text("references", "feature-loop.md").split("```")[1]
        for line in ("govkit evidence --target . --record", "--feature <name>"):
            assert line in commands and line in feature
        assert "--json" not in commands
        assert "Compare the features and the codes, not the messages." in guide

    def test_it_may_not_change_what_judges_it(self):
        forbidden = _pull("SKILL.md").split("## What you must not do")[1].split("## ")[0]
        assert "Do not edit a pipeline or workflow file" in forbidden
        assert "the accepted profile or the policy" in forbidden

    def test_a_passed_check_is_not_approval(self):
        skill = _pull("SKILL.md")
        assert "Do not call a passed check approved, reviewed or ready to merge." in skill
        assert "GovKit does not run this loop" in skill
        assert "It is not review or approval" in _pull("references", "pull-request-loop.md")

    def test_the_claude_code_condition_names_the_written_line(self):
        guide = _pull("references", "claude-code.md")
        condition = guide.split("```")[1]
        assert condition.lstrip().startswith("/goal Follow the " + PULL)
        assert "a line that starts `Pull request loop stopped:` (the line is enough" in condition
        assert "This file applies to Claude Code only." in guide
        assert "on 2026-11-28" in guide
        assert "Allow those and no more" in guide
        assert "git push origin <branch>" in guide

    def test_the_tests_run_once_for_all_the_features(self):
        """Review of #288: a run for each feature would judge them by different results."""
        steps = _pull("SKILL.md").split("## One round")[1].split("## Stop rules")[0]
        assert steps.count("run the tests and record once") == 2
        assert "three commands for each feature" not in steps
        guide = _pull("references", "pull-request-loop.md")
        assert "Every feature is judged by the same recorded results." in guide

    def test_it_pushes_only_a_tree_that_matches_the_commit(self):
        """Review of #288: a test run can change a tracked file after the commit."""
        steps = _pull("SKILL.md").split("## One round")[1].split("## Stop rules")[0]
        assert "the record command printed that the working tree matches the commit" in steps
        # The words come from the line `govkit evidence --record` prints for a clean tree.
        assert '"matches the commit" if record["clean"]' in inspect.getsource(cmd_evidence)

    def test_no_progress_needs_two_pushes_in_a_row(self):
        """The maintainer's decision: the check fails the same way after two pushes in a row."""
        rules = _pull("SKILL.md").split("## Stop rules")[1].split("## ")[0]
        assert "after each of your last two pushes" in rules
        section = _pull("references", "pull-request-loop.md").split("### No progress")[1]
        section = section.split("### ")[0]
        assert (
            "Step 2 of the first round comes before any push of yours and is not compared."
            in section
        )

    def test_nobody_in_the_loop_merges(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        assert "The agent does" not in readme
        assert "The skill forbids merging." in readme


def _schema() -> dict:
    return json.loads((ROOT / "schemas" / "run-record.schema.json").read_text(encoding="utf-8"))


def _example(name: str = "run-record.json") -> dict:
    return json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))


def _valid(record: dict) -> bool:
    validator = jsonschema.Draft202012Validator(
        _schema(), format_checker=jsonschema.FormatChecker()
    )
    return not list(validator.iter_errors(record))


class TestTheRunRecord:
    """L11d. The maintainer's decisions of 2026-11-27 and 2026-11-28."""

    def test_the_schema_and_the_examples_ship_as_pack_resources(self):
        manifest = yaml.safe_load((ROOT / "manifest.yaml").read_text(encoding="utf-8"))
        resources = {r["path"]: r["kind"] for r in manifest["capability_pack"]["resources"]}
        assert resources["schemas/run-record.schema.json"] == "reference"
        assert resources["examples/run-record.json"] == "example"
        assert resources["examples/run-record-pull-request.json"] == "example"
        jsonschema.Draft202012Validator.check_schema(_schema())

    def test_the_examples_are_valid_and_cover_both_loops(self):
        feature, pull = _example(), _example("run-record-pull-request.json")
        assert _valid(feature) and _valid(pull)
        assert (feature["loop"], pull["loop"]) == ("feature", "pull-request")
        assert feature["stop"] == "done" and pull["stop"] == "check-passed"

    def test_the_states_and_reason_codes_are_the_codes(self):
        definitions = _schema()["$defs"]
        assert set(definitions["state"]["enum"]) == set(feature_verdict.EXIT_CODES) | {
            "could-not-start"
        }
        assert set(definitions["reason"]["enum"]) == set(feature_verdict.CODES)

    def test_the_stop_rules_are_the_skills_stop_rules(self):
        definitions = _schema()["$defs"]
        assert set(definitions["feature_stop"]["enum"]) == {
            "done", "escalate", "could-not-start", "no-progress", "round-limit",
            "nothing-to-change",
        }  # fmt: skip
        table = _text("references", "feature-loop.md").split("## The stop rules")[1]
        rules = re.findall(r"^\| ([A-Z][a-z ]+) \|", table.split("\n\n")[1], re.MULTILINE)
        named = {rule.lower().replace(" ", "-") for rule in rules if rule != "Rule"}
        assert named == set(definitions["feature_stop"]["enum"])
        assert set(definitions["pull_request_stop"]["enum"]) == {
            stop.replace(" ", "-").lower() for stop in PULL_STOPS
        }

    def test_it_holds_codes_and_counts_and_no_free_text(self):
        """Every string is an enum, a pattern or a time. Nothing else is allowed in."""

        def strings(node, path=""):
            if isinstance(node, dict):
                if node.get("type") == "object":
                    assert node.get("additionalProperties") is False, path
                if node.get("type") == "string":
                    assert {"enum", "const", "pattern", "format"} & set(node), path
                for key, value in node.items():
                    strings(value, f"{path}/{key}")
            elif isinstance(node, list):
                for value in node:
                    strings(value, path)

        strings(_schema())
        record = _example()
        for extra in ("note", "message", "path", "summary"):
            assert not _valid({**record, extra: "text"})
        named = copy.deepcopy(record)
        named["features"] = ["../outside"]
        assert not _valid(named)

    def test_a_record_always_says_it_is_self_reported(self):
        record = _example()
        assert record["self_reported"] is True
        assert not _valid({**record, "self_reported": False})
        assert not _valid({k: v for k, v in record.items() if k != "self_reported"})

    def test_a_run_that_was_cut_off_is_a_record_with_no_stop(self):
        record = _example()
        assert _valid({**record, "stopped": False, "stop": None})
        assert not _valid({**record, "stopped": False})
        assert not _valid({**record, "stopped": True, "stop": None})

    def test_a_stop_belongs_to_its_loop(self):
        feature, pull = _example(), _example("run-record-pull-request.json")
        assert not _valid({**feature, "stop": "check-passed"})
        assert not _valid({**pull, "stop": "round-limit"})
        assert not _valid({k: v for k, v in pull.items() if k != "pushes"})

    def test_both_loop_skills_carry_the_same_instructions(self):
        guide = _text("references", "run-record.md")
        assert guide == _pull("references", "run-record.md")
        for phrase in (
            "Write a record only when the person gave you a path for it.",
            "The path must be outside the working tree.",
            "do not write it",
            "Write the whole file again at the end of every round",
            "Do not add a field.",
            "Do not make up a time.",
            "GovKit reads a run record in one place only: `govkit verification-run build --run-record`",
            "Do not run that command for the record yourself.",
            "It is not evidence",
        ):
            assert phrase in guide, phrase
        for skill in (_text("SKILL.md"), _pull("SKILL.md")):
            assert "(references/run-record.md)" in skill
            assert "A path for the run record, if the person wants one." in skill

    def test_the_examples_in_the_guide_are_the_shipped_examples(self):
        blocks = re.findall(r"```json\n(.*?)```", _text("references", "run-record.md"), re.DOTALL)
        assert [json.loads(block) for block in blocks] == [
            _example(),
            _example("run-record-pull-request.json"),
        ]

    def test_every_field_of_the_schema_is_named_in_the_guide(self):
        guide = _text("references", "run-record.md")
        schema = _schema()
        names = set(schema["properties"])
        for definition in schema["$defs"].values():
            names |= set(definition.get("properties", {}))
        for name in names:
            assert f"`{name}`" in guide, name

    def test_the_goal_prompt_carries_the_record_path(self):
        prompt = _goal("references", "goal-prompt.md").split("## The prompt")[1].split("```")[1]
        assert "- Run record: <path outside the working tree, or none>" in prompt

    def test_every_stop_of_a_loop_is_valid_for_that_loop(self):
        """Review of #290: `no-progress` is a stop of both loops and matched two branches."""
        definitions = _schema()["$defs"]
        feature, pull = _example(), _example("run-record-pull-request.json")
        for stop in definitions["feature_stop"]["enum"]:
            assert _valid({**feature, "stop": stop}), stop
        for stop in definitions["pull_request_stop"]["enum"]:
            assert _valid({**pull, "stop": stop}), stop
        shared = set(definitions["feature_stop"]["enum"]) & set(
            definitions["pull_request_stop"]["enum"]
        )
        assert shared == {"no-progress"}

    def test_a_feature_round_holds_no_pull_request_field(self):
        feature, pull = _example(), _example("run-record-pull-request.json")
        for extra in ({"check": "passed"}, {"pushed": True}):
            changed = copy.deepcopy(feature)
            changed["rounds"][0].update(extra)
            assert not _valid(changed), extra
        assert "check" in pull["rounds"][0] and "pushed" in pull["rounds"][0]

    def test_the_first_write_comes_before_the_first_round(self):
        """Review of #290: a run cut off in round 1 must not leave an earlier run's record."""
        guide = _text("references", "run-record.md")
        when = guide.split("## When you write it")[1].split("## ")[0]
        assert "Write it first before round 1" in when
        assert "it replaces a record of an earlier run" in when
        assert "is not a run record, do not write" in when
        record = _example()
        assert _valid({**record, "rounds": [], "stopped": False, "stop": None})
        for skill in (_text("SKILL.md"), _pull("SKILL.md")):
            assert "before the first round" in skill.split("run-record.md")[1].split("\n")[0]


class TestTheMaintenancePass:
    """L11e. The maintainer's decisions of 2026-11-29."""

    def test_every_finish_is_a_line_the_agent_writes(self):
        rules = _maintenance("SKILL.md").split("## Finish lines")[1].split("## ")[0]
        guide = _maintenance("references", "maintenance-pass.md")
        table = guide.split("## The finish lines")[1].split("\n\n")[1]
        for reason in PASS_FINISHES:
            line = f"`Maintenance pass finished: {reason}`"
            assert line in rules, reason
            assert line in table, reason
        written = re.findall(r"`Maintenance pass finished: ([a-z ]+)`", rules)
        assert sorted(written) == sorted(PASS_FINISHES)
        assert "as the last line of your last message" in rules
        assert "It can check that the line is there." in guide

    def test_unknown_is_never_nothing_to_report(self):
        rules = _maintenance("SKILL.md").split("## Finish lines")[1].split("## ")[0]
        clean = rules.split("`Maintenance pass finished: nothing to report`")[1].split("\n")[0]
        assert set(re.findall(r"`([a-z-]+)`", clean)) == {"pass", "not-applicable"}
        assert "every feature printed `PASS`" in clean
        assert "no recommendation" in clean
        assert "A state of `unknown` is a finding." in rules

    def test_the_guide_restates_what_govkit_prints(self):
        reads = _maintenance("references", "maintenance-pass.md").split("## What a pass reads")[1]
        reads = reads.split("## ")[0]
        dimensions = {name.removeprefix("maintenance:") for name in posture.DIMENSIONS}
        for name in dimensions:
            assert f"`{name}`" in reads, name
        states = reads.split("A dimension's state is one of")[1].split(".")[0]
        assert set(re.findall(r"`([a-z-]+)`", states)) == {state.value for state in State}
        outcomes = reads.split("One outcome for the feature:")[1].split("|")[0]
        assert set(re.findall(r"`([A-Z]+)`", outcomes)) == {outcome.value for outcome in Outcome}
        header = "Maintenance assessment (read-only):"
        assert f"`{header}`" in reads
        assert f"begins with `{header}`, followed by the repository's name" in reads
        document = {"repository": "shop", "checks": {"results": []}, "recommendations": []}
        printed = maintenance.render_assessment(SimpleNamespace(document=document))
        assert printed.splitlines()[0] == f"{header} shop"

    def test_a_pass_runs_two_commands_that_only_read(self):
        skill = _maintenance("SKILL.md")
        guide = _maintenance("references", "maintenance-pass.md")
        prompt = guide.split("## The prompt")[1].split("```")[1]
        assert "- Assess command: govkit maintain assess --target .\n" in prompt
        assert "- Evidence command: govkit evidence --target . --feature <name>\n" in prompt
        assert "--record" not in prompt and "--execute-check" not in prompt
        assert "Both commands read only." in guide
        assert "The evidence command exits with 1 when the outcome is not `PASS`." in guide
        steps = skill.split("## Run one pass")[1].split("## ")[0]
        assert "Do not run the tests first." in steps

    def test_it_reads_and_reports_only(self):
        forbidden = _maintenance("SKILL.md").split("## What you must not do")[1].split("## ")[0]
        for phrase in (
            "Do not change, create or delete a file in the project.",
            "Do not write the report to a file.",
            "Do not commit, push, open a pull request or open an issue.",
            "Do not run the tests, and do not run `govkit evidence --record`.",
            "Do not run `govkit maintain refresh` or `govkit maintain preview`",
            "do not run `govkit conform`",
            "Do not start a feature loop or a pull request loop",
            "Do not write the prompt to a file.",
            "Do not call a pass with nothing to report a review, an approval or a gate.",
        ):
            assert phrase in forbidden, phrase

    def test_the_trigger_is_the_persons(self):
        skill = _maintenance("SKILL.md")
        assert "You never create that trigger." in skill
        assert "GovKit does not start, schedule or re-prompt an agent" in skill
        forbidden = skill.split("## What you must not do")[1].split("## ")[0]
        assert (
            "Do not start another pass, and do not create, change or remove a trigger." in forbidden
        )
        guide = _maintenance("references", "maintenance-pass.md")
        owner = guide.split("## Who owns the trigger")[1].split("## ")[0]
        assert "A pass runs once and ends. It never asks to be run again." in owner
        assert "You do not create a trigger." in _maintenance("references", "claude-code.md")

    def test_the_prompt_names_the_skill_and_the_finish_line(self):
        guide = _maintenance("references", "maintenance-pass.md")
        prompt = guide.split("## The prompt")[1].split("```")[1]
        opening = prompt.split("What the person starting the pass states:")[0].strip()
        assert opening.startswith(f"Follow the {MAINTENANCE} skill and run one maintenance pass.")
        assert "change no file, make no commit and push nothing" in opening
        assert "End with one line that starts `Maintenance pass finished:`." in opening
        assert "Do not start another pass." in opening
        example = _maintenance("references", "claude-code.md").split("```")[1].strip()
        # Single quotes: inside double quotes a shell would run the text between backticks.
        assert "'" not in opening
        assert example == f"claude -p '{opening}'"

    def test_every_feature_means_the_ones_the_evidence_command_accepts(self):
        guide = _maintenance("references", "maintenance-pass.md")
        inputs = guide.split("## The inputs")[1].split("## ")[0]
        assert "whose name starts with `starter_` or with a dot" in inputs
        assert features.is_starter_feature("starter_backend")
        assert not features.is_starter_feature("01_order_discount")
        prompt = guide.split("## The prompt")[1].split("```")[1]
        assert "every feature directory under features/" in prompt
        steps = _maintenance("SKILL.md").split("## Run one pass")[1].split("## ")[0]
        assert "whose name starts with `starter_` or with a dot" in steps

    def test_the_expiry_of_a_loop_names_both_limits(self):
        loop = _maintenance("references", "claude-code.md").split("## `/loop`")[1].split("## ")[0]
        assert "30 days" in loop and "7 days" in loop and "2.1.330" in loop

    def test_a_value_is_a_proposal_and_a_baseline_is_never_proposed(self):
        skill = _maintenance("SKILL.md").split("## Write the prompt")[1].split("## ")[0]
        assert "Put a value in the prompt only after the person confirmed it." in skill
        assert "Never propose a discovery baseline" in skill
        inputs = _maintenance("references", "maintenance-pass.md").split("## The inputs")[1]
        inputs = inputs.split("## ")[0]
        assert "| Discovery baseline | Only a path the person states. Never propose one |" in inputs
        for option in ("--metadata", "--baseline", "--ci-report"):
            assert option in _maintenance("references", "maintenance-pass.md")
            assert option in inspect.getsource(cmd_maintain)

    def test_an_answer_is_not_approval(self):
        guide = _maintenance("references", "maintenance-pass.md")
        meaning = guide.split("## What an answer does not mean")[1].split("## ")[0]
        assert "It is not a conformance pass." in meaning
        assert "the run that counts is CI on a clean checkout" in meaning
        assert "Do not run the tests to clear it." in meaning
        assert "is not review, approval or a gate" in guide

    def test_the_claude_code_reference_says_what_was_run_and_what_was_only_read(self):
        guide = _maintenance("references", "claude-code.md")
        assert "This file applies to Claude Code only." in guide
        assert "One pass was run with `claude -p` and Claude Code 2.1.302 on 2026-11-29." in guide
        assert "No trigger below was tried." in guide
        assert "was read in Claude Code's documentation on 2026-11-29" in guide
        permissions = guide.split("## Permissions")[1].split("## ")[0]
        assert "`govkit maintain assess` and `govkit evidence`, and no more" in permissions
        assert "Do not allow editing files, `git commit` or `git push` for a pass." in permissions
        assert "Run each command as a command of its own." in permissions
        cloud = guide.split("## `/schedule`: in the cloud")[1].split("## ")[0]
        assert "A feature with no result then prints `INCONCLUSIVE`" in cloud
        assert "`ERROR`" in cloud and "Every feature" not in cloud
        assert "The skill forbids a push." in cloud


class TestHeadlessCommandQuoting:
    """Every condition holds backticks, and a shell runs what is between them in double quotes."""

    GUIDES = sorted(ROOT.glob("skills/*/references/claude-code.md"))

    def test_every_skill_with_a_claude_code_guide_is_covered(self):
        assert len(self.GUIDES) == 4

    def test_no_guide_shows_the_prompt_in_double_quotes(self):
        for guide in self.GUIDES:
            assert 'claude -p "' not in guide.read_text(encoding="utf-8"), guide

    def test_each_guide_that_shows_a_goal_says_how_to_quote_it(self):
        for guide in self.GUIDES:
            text = guide.read_text(encoding="utf-8")
            assert "Inside double quotes a shell runs the text between" in text, guide
            if "/goal" in text:
                # An input may hold an apostrophe even where no condition does.
                assert "write it as `'\\''`" in text, guide

    def test_no_guide_says_the_single_quoted_command_was_run(self):
        for guide in self.GUIDES:
            text = guide.read_text(encoding="utf-8")
            assert "claude -p '/goal <condition>'` was run" not in text, guide
            if "/goal <condition>` prompt was run" in text:
                assert "the single-quoted command has not been run" in text, guide

    def test_no_goal_condition_holds_a_single_quote(self):
        # A single quote would end the quoted prompt early. Every fenced block
        # that holds a goal is read, whatever language label it carries.
        found = 0
        for guide in self.GUIDES:
            for block in guide.read_text(encoding="utf-8").split("```")[1::2]:
                if "/goal " in block:
                    found += 1
                    assert "'" not in block, guide
        assert found == 2


class TestTheBaselineTag:
    """The loop passes a baseline only when the person names one (B3b, #307)."""

    def test_the_feature_loop_names_the_option_and_the_code(self):
        guide = _text("references", "feature-loop.md")
        assert "Add `--baseline <tag>` only when the person named a baseline tag." in guide
        assert "`definition-not-baselined` means" in guide
        assert "never create, move or delete a tag" in guide
        assert "Do not create, move or delete a Git tag." in _text("SKILL.md")

    def test_the_goal_prompt_carries_it_only_when_stated(self):
        prompt = (
            ROOT / "skills" / "govkit-loop-engineering-goal" / "references" / "goal-prompt.md"
        ).read_text(encoding="utf-8")
        assert "| Baseline tag | Only a tag the person names. Never propose one." in prompt
        assert "- Baseline tag: <tag the person named, or none>" in prompt
