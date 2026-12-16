"""Tests for cli/validate.py — all 7 check functions and run_validation."""

import json
import textwrap
from pathlib import Path

import pytest

from cli.validate import (
    CheckStatus,
    check_agent_topology_exists,
    check_agent_topology_sections,
    check_completeness,
    check_eval_criteria,
    check_gherkin_nfr_coverage,
    check_gherkin_syntax,
    check_nfrs_no_tbd,
    check_nfrs_sections,
    check_plan_eval_prediction,
    run_validation,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(content).lstrip(), encoding="utf-8")


VALID_FEATURE = """\
    Feature: Sample feature

      Scenario: Happy path
        Given something exists
        When I do something
        Then it succeeds
"""

VALID_NFRS = """\
    ## Repository Scope

    **Scope:** `single-repo`

    ## Out of scope
    - none declared yet

    ## Performance
    - Response time < 200ms

    ## Security
    - Auth required
"""

VALID_EVAL_CRITERIA = """\
    version: "1"
    mode: deterministic
    criteria:
      - name: output_structure
        type: structure_validator
"""

VALID_PLAN = """\
    # Plan

    ```yaml
    evaluation_prediction:
      first:
        fast: {score: 5, evidence: "unit tests < 50ms"}
        isolated: {score: 5, evidence: "no shared state"}
        repeatable: {score: 5, evidence: "deterministic"}
        self_verifying: {score: 4, evidence: "assertions"}
        timely: {score: 4, evidence: "written before code"}
        average: 4.6
      virtues:
        working: {score: 5, evidence: "passes"}
        unique: {score: 4, evidence: "no duplication"}
        simple: {score: 5, evidence: "minimal"}
        clear: {score: 4, evidence: "readable"}
        easy: {score: 4, evidence: "standard patterns"}
        developed: {score: 5, evidence: "complete"}
        brief: {score: 4, evidence: "concise"}
        average: 4.4
    ```
"""


def make_full_feature(feature_dir: Path, **overrides) -> None:
    """Create a complete valid feature directory, with optional file overrides."""
    defaults = {
        "acceptance.feature": VALID_FEATURE,
        "nfrs.md": VALID_NFRS,
        "eval_criteria.yaml": VALID_EVAL_CRITERIA,
        "plan.md": VALID_PLAN,
        "architecture_preflight.md": "# Architecture Preflight\nAll checks passed.\n",
        "design.md": "# Feature Design\nApproved.\n",
    }
    defaults.update(overrides)
    feature_dir.mkdir(parents=True, exist_ok=True)
    for name, content in defaults.items():
        write(feature_dir / name, content)


# ---------------------------------------------------------------------------
# check_completeness
# ---------------------------------------------------------------------------


class TestCmdValidateWiring:
    """The `govkit validate` subcommand must hand every CLI argument to
    run_validation and exit with its return code — a dropped flag (e.g.
    --strict not reaching the domain layer) is invisible to every other
    test in this file."""

    def test_wires_args_and_propagates_exit_code(self, tmp_path, monkeypatch):
        import argparse

        import pytest

        from cli.cmd_validate import cmd_validate

        seen = {}

        def fake_run_validation(target, level=None, strict=False, only=None):
            seen.update(target=target, level=level, strict=strict, only=only)
            return 3

        monkeypatch.setattr("cli.cmd_validate.run_validation", fake_run_validation)
        args = argparse.Namespace(target=str(tmp_path), level="5", strict=True, only="experiments")

        with pytest.raises(SystemExit) as excinfo:
            cmd_validate(args)

        assert excinfo.value.code == 3
        assert seen == {
            "target": tmp_path.resolve(), "level": "5", "strict": True, "only": "experiments",
        }

    def test_only_accepts_experiments_and_nothing_else(self):
        import argparse

        import pytest

        from cli.cmd_validate import register

        parser = argparse.ArgumentParser()
        register(parser.add_subparsers())
        args = parser.parse_args(["validate", "--target", ".", "--only", "experiments"])
        assert args.only == "experiments"
        assert parser.parse_args(["validate", "--target", "."]).only is None
        with pytest.raises(SystemExit):
            parser.parse_args(["validate", "--target", ".", "--only", "gherkin"])


class TestCheckStatus:
    """The check-outcome vocabulary: every check returns an explicit
    tri-state, replacing the bool|None protocol where None meant WARN."""

    def test_three_outcomes(self):
        assert {s.name for s in CheckStatus} == {"PASS", "FAIL", "WARN"}

    def test_pass_status(self, tmp_path):
        make_full_feature(tmp_path / "f")
        status, _ = check_completeness(tmp_path / "f")
        assert status is CheckStatus.PASS

    def test_fail_status(self, tmp_path):
        (tmp_path / "f").mkdir()
        status, _ = check_completeness(tmp_path / "f")
        assert status is CheckStatus.FAIL

    def test_warn_status(self, tmp_path):
        # Repository Scope populated, Out of scope absent — advisory WARN,
        # previously encoded as None.
        write(tmp_path / "nfrs.md", """\
            ## Repository Scope

            **Scope:** `single-repo`
        """)
        status, _ = check_nfrs_sections(tmp_path)
        assert status is CheckStatus.WARN


class TestCheckCompleteness:
    def test_all_present(self, tmp_path):
        make_full_feature(tmp_path)
        ok, msg = check_completeness(tmp_path)
        assert ok is CheckStatus.PASS
        assert "5/5" in msg

    def test_missing_artifact(self, tmp_path):
        make_full_feature(tmp_path)
        (tmp_path / "plan.md").unlink()
        ok, msg = check_completeness(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "missing: plan.md" in msg

    def test_empty_artifact(self, tmp_path):
        make_full_feature(tmp_path)
        (tmp_path / "nfrs.md").write_text("", encoding="utf-8")
        ok, msg = check_completeness(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "empty: nfrs.md" in msg

    def test_multiple_missing(self, tmp_path):
        make_full_feature(tmp_path)
        (tmp_path / "plan.md").unlink()
        (tmp_path / "nfrs.md").unlink()
        ok, msg = check_completeness(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "3/5" in msg


# ---------------------------------------------------------------------------
# check_gherkin_syntax
# ---------------------------------------------------------------------------


class TestCheckGherkinSyntax:
    def test_valid_gherkin(self, tmp_path):
        write(tmp_path / "acceptance.feature", VALID_FEATURE)
        ok, msg = check_gherkin_syntax(tmp_path)
        assert ok is CheckStatus.PASS

    def test_missing_file(self, tmp_path):
        tmp_path.mkdir(exist_ok=True)
        ok, msg = check_gherkin_syntax(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "not found" in msg

    def test_missing_feature_keyword(self, tmp_path):
        write(tmp_path / "acceptance.feature", """\
            Scenario: Something
              Given a thing
              When I act
              Then result
        """)
        ok, msg = check_gherkin_syntax(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "Feature:" in msg

    def test_missing_scenario_keyword(self, tmp_path):
        write(tmp_path / "acceptance.feature", """\
            Feature: Something
              Given a thing
              When I act
              Then result
        """)
        ok, msg = check_gherkin_syntax(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "Scenario:" in msg

    def test_missing_steps(self, tmp_path):
        write(tmp_path / "acceptance.feature", """\
            Feature: Something
              Scenario: Empty scenario
        """)
        ok, msg = check_gherkin_syntax(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "Given/When/Then" in msg

    def test_comments_ignored_for_steps(self, tmp_path):
        write(tmp_path / "acceptance.feature", """\
            Feature: Something
              Scenario: Commented out
                # Given a thing
                # When I act
                # Then result
        """)
        ok, msg = check_gherkin_syntax(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "Given/When/Then" in msg


# ---------------------------------------------------------------------------
# check_nfrs_no_tbd
# ---------------------------------------------------------------------------


class TestCheckNfrsNoTbd:
    def test_no_tbd(self, tmp_path):
        write(tmp_path / "nfrs.md", VALID_NFRS)
        ok, msg = check_nfrs_no_tbd(tmp_path)
        assert ok is CheckStatus.PASS

    def test_has_tbd(self, tmp_path):
        write(tmp_path / "nfrs.md", """\
            ## Performance
            - TBD
        """)
        ok, msg = check_nfrs_no_tbd(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "TBD" in msg

    def test_missing_file(self, tmp_path):
        tmp_path.mkdir(exist_ok=True)
        ok, msg = check_nfrs_no_tbd(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "not found" in msg

    def test_tbd_in_word_ignored(self, tmp_path):
        write(tmp_path / "nfrs.md", """\
            ## Performance
            - The TBDATA format is used
        """)
        ok, msg = check_nfrs_no_tbd(tmp_path)
        assert ok is CheckStatus.PASS  # \bTBD\b won't match TBDATA

    def test_self_referential_prose_is_not_a_placeholder(self, tmp_path):
        """`features/ui_task_dashboard/nfrs.md` documents the rule in prose, and
        the bare \\bTBD\\b scan matched its own documentation — failing
        `govkit validate` on govkit's own shipped worked example."""
        write(tmp_path / "nfrs.md", """\
            ## Performance
            - p95 latency < 200ms
            - No TBD entries are permitted in this file before Architecture Preflight begins

            Replace every **TBD** with a real value before this feature ships.
        """)
        ok, msg = check_nfrs_no_tbd(tmp_path)
        assert ok is CheckStatus.PASS, msg

    def test_placeholder_still_caught_beside_prose(self, tmp_path):
        """The exemption must not become an escape hatch."""
        write(tmp_path / "nfrs.md", """\
            ## Performance
            - No TBD entries are permitted in this file

            ## Availability
            - TBD
        """)
        ok, msg = check_nfrs_no_tbd(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "5" in msg  # the bare placeholder line, not the prose line

    def test_placeholder_shapes_used_by_real_features(self, tmp_path):
        """Table cells and mid-sentence placeholders are real forms in
        features/*/nfrs.md and must all still fail."""
        for line in (
            "- TBD",
            "Lineage destination: TBD (Datahub / OpenLineage — pick one).",
            "| Consent tracking | TBD (does source carry consent flags?) |",
            "| Rolling 7-day median | Baseline TBD after 2 weeks |",
        ):
            write(tmp_path / "nfrs.md", f"## Performance\n{line}\n")
            ok, msg = check_nfrs_no_tbd(tmp_path)
            assert ok is CheckStatus.FAIL, f"placeholder not caught: {line!r}"

    def test_shipped_worked_example_has_no_placeholders(self, tmp_path):
        """Non-vacuous end-to-end guard: the worked example ships in every
        ui-react/ui-angular manifest and is not starter-prefixed, so
        `list_user_features` validates it in customer repos."""
        repo_root = Path(__file__).resolve().parent.parent
        ok, msg = check_nfrs_no_tbd(repo_root / "features" / "ui_task_dashboard")
        assert ok is CheckStatus.PASS, msg


# ---------------------------------------------------------------------------
# check_nfrs_sections
# ---------------------------------------------------------------------------


class TestCheckNfrsSections:
    def test_full_contract(self, tmp_path):
        write(tmp_path / "nfrs.md", """\
            ## Repository Scope

            **Scope:** `single-repo`

            ## Out of scope
            - none declared yet

            ## Performance
            - Response time < 200ms
        """)
        result, msg = check_nfrs_sections(tmp_path)
        assert result is CheckStatus.PASS
        assert "section contract OK" in msg

    def test_missing_out_of_scope_warns(self, tmp_path):
        write(tmp_path / "nfrs.md", """\
            ## Repository Scope

            **Scope:** `single-repo`

            ## Performance
            - Response time < 200ms
        """)
        result, msg = check_nfrs_sections(tmp_path)
        assert result is CheckStatus.WARN  # WARN, not FAIL — plan will infer
        assert "Out of scope" in msg
        assert "infer" in msg

    def test_out_of_scope_present_but_empty_warns(self, tmp_path):
        # header exists but body is empty -> spec planning still infers, so WARN
        write(tmp_path / "nfrs.md", """\
            ## Repository Scope

            **Scope:** `single-repo`

            ## Out of scope

            ## Performance
            - Response time < 200ms
        """)
        result, msg = check_nfrs_sections(tmp_path)
        assert result is CheckStatus.WARN
        assert "Out of scope" in msg
        assert "empty" in msg

    def test_out_of_scope_comment_only_warns(self, tmp_path):
        # a body of only an HTML comment counts as empty
        write(tmp_path / "nfrs.md", """\
            ## Repository Scope

            **Scope:** `single-repo`

            ## Out of scope
            <!-- none declared yet -->

            ## Performance
            - Response time < 200ms
        """)
        result, msg = check_nfrs_sections(tmp_path)
        assert result is CheckStatus.WARN
        assert "Out of scope" in msg

    def test_missing_repository_scope_warns(self, tmp_path):
        write(tmp_path / "nfrs.md", """\
            ## Out of scope
            - none declared yet

            ## Performance
            - Response time < 200ms
        """)
        result, msg = check_nfrs_sections(tmp_path)
        assert result is CheckStatus.WARN  # WARN — hard-gated by repo-scope-check/preflight
        assert "Repository Scope" in msg

    def test_out_of_scope_with_suffix_matches(self, tmp_path):
        # starter_data uses "## Out of scope (this NFRs file)" — must still satisfy
        write(tmp_path / "nfrs.md", """\
            ## Repository Scope

            **Scope:** `single-repo`

            ## Out of scope (this NFRs file)
            - Source system reliability (owned elsewhere)
        """)
        result, msg = check_nfrs_sections(tmp_path)
        assert result is CheckStatus.PASS
        assert "section contract OK" in msg

    def test_missing_file(self, tmp_path):
        tmp_path.mkdir(exist_ok=True)
        result, msg = check_nfrs_sections(tmp_path)
        assert result is CheckStatus.FAIL
        assert "not found" in msg


# ---------------------------------------------------------------------------
# check_eval_criteria
# ---------------------------------------------------------------------------


class TestCheckEvalCriteria:
    def test_valid_criteria(self, tmp_path):
        write(tmp_path / "eval_criteria.yaml", VALID_EVAL_CRITERIA)
        result, msg = check_eval_criteria(tmp_path)
        # No governance tree can resolve under tmp_path, so the structure-OK
        # path deterministically WARNs (schema validation skipped) — it must
        # never silently PASS.
        assert result is CheckStatus.WARN
        assert "instance validation skipped" in msg

    def test_missing_version(self, tmp_path):
        write(tmp_path / "eval_criteria.yaml", """\
            mode: deterministic
        """)
        ok, msg = check_eval_criteria(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "version" in msg

    def test_missing_mode(self, tmp_path):
        write(tmp_path / "eval_criteria.yaml", """\
            version: "1"
        """)
        ok, msg = check_eval_criteria(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "mode" in msg

    def test_missing_file(self, tmp_path):
        tmp_path.mkdir(exist_ok=True)
        ok, msg = check_eval_criteria(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "not found" in msg

    # -- honest schema validation (instance vs installed schema) -------------

    def _install(self, tmp_path, with_schema=True, marker_type=None, extra_areas=()):
        """A target with features/feat/eval_criteria.yaml, an installed
        backend governance schema (optional), extra governance areas, and a
        .govkit marker recording options.type (optional)."""
        target = tmp_path / "target"
        feature_dir = target / "features" / "feat"
        write(feature_dir / "eval_criteria.yaml", VALID_EVAL_CRITERIA)
        schema = target / "governance" / "backend" / "schemas" / "eval_criteria.schema.json"
        if with_schema:
            write(schema, '{"type": "object"}')
        for area in extra_areas:
            write(
                target / "governance" / area / "schemas" / "eval_criteria.schema.json",
                '{"type": "object"}',
            )
        if marker_type:
            (target / ".govkit").mkdir(parents=True, exist_ok=True)
            (target / ".govkit" / "marker.json").write_text(json.dumps({
                "version": "0.14.0", "level": "4", "agent": "claude-code",
                "options": {"type": marker_type, "ci": "github"},
            }), encoding="utf-8")
        return feature_dir, schema

    def test_validates_instance_against_installed_schema(self, tmp_path, monkeypatch):
        """The instance must be validated AGAINST the installed schema —
        not --check-metaschema'd, which validates the YAML *as* a schema and
        is meaningless for an instance file."""
        feature_dir, schema = self._install(tmp_path)
        calls = []

        def fake_run(argv, **kwargs):
            calls.append(argv)
            return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()

        monkeypatch.setattr("cli.validate.subprocess.run", fake_run)

        ok, msg = check_eval_criteria(feature_dir)
        assert ok is CheckStatus.PASS
        assert calls, "check-jsonschema was not invoked"
        assert "--schemafile" in calls[0]
        assert str(schema) in calls[0]
        assert "--check-metaschema" not in calls[0]

    def test_schema_validation_failure_fails(self, tmp_path, monkeypatch):
        feature_dir, _ = self._install(tmp_path)

        def fake_run(argv, **kwargs):
            return type("R", (), {
                "returncode": 1, "stdout": "", "stderr": "criteria[0]: 'threshold' is required",
            })()

        monkeypatch.setattr("cli.validate.subprocess.run", fake_run)

        ok, msg = check_eval_criteria(feature_dir)
        assert ok is CheckStatus.FAIL
        assert "eval_criteria.schema.json" in msg

    def test_missing_binary_warns(self, tmp_path, monkeypatch):
        feature_dir, _ = self._install(tmp_path)

        def fake_run(argv, **kwargs):
            raise FileNotFoundError("check-jsonschema not on PATH")

        monkeypatch.setattr("cli.validate.subprocess.run", fake_run)

        ok, msg = check_eval_criteria(feature_dir)
        assert ok is CheckStatus.WARN
        assert "check-jsonschema" in msg

    def test_no_installed_schema_warns(self, tmp_path):
        """A type whose install ships no eval schema (data, today) gets a
        visible WARN instead of a silently green fake validation."""
        feature_dir, _ = self._install(tmp_path, with_schema=False)

        ok, msg = check_eval_criteria(feature_dir)
        assert ok is CheckStatus.WARN
        assert "no eval_criteria schema installed" in msg

    # -- marker-type-aware schema resolution ---------------------------------

    def _capture_run(self, monkeypatch, returncode=0):
        calls = []

        def fake_run(argv, **kwargs):
            calls.append(argv)
            return type("R", (), {"returncode": returncode, "stdout": "", "stderr": ""})()

        monkeypatch.setattr("cli.validate.subprocess.run", fake_run)
        return calls

    def test_marker_type_selects_matching_schema(self, tmp_path, monkeypatch):
        """When multiple governance areas ship schemas (stale tree from a
        previous --type), the marker's options.type decides — not
        lexicographic order."""
        feature_dir, _ = self._install(tmp_path, marker_type="ui-react", extra_areas=("ui",))
        calls = self._capture_run(monkeypatch)

        ok, msg = check_eval_criteria(feature_dir)

        assert ok is CheckStatus.PASS
        ui_schema = tmp_path / "target" / "governance" / "ui" / "schemas" / "eval_criteria.schema.json"
        assert str(ui_schema) in calls[0]

    def test_backend_marker_selects_backend_schema(self, tmp_path, monkeypatch):
        feature_dir, backend_schema = self._install(
            tmp_path, marker_type="api", extra_areas=("ui",),
        )
        calls = self._capture_run(monkeypatch)

        ok, msg = check_eval_criteria(feature_dir)

        assert ok is CheckStatus.PASS
        assert str(backend_schema) in calls[0]

    def test_data_marker_warns_despite_stale_schema_tree(self, tmp_path, monkeypatch):
        """A data install has no eval schema today; a stale backend
        governance tree must not be validated against."""
        feature_dir, _ = self._install(tmp_path, marker_type="data")
        calls = self._capture_run(monkeypatch)

        ok, msg = check_eval_criteria(feature_dir)

        assert ok is CheckStatus.WARN
        assert "no eval_criteria schema installed" in msg
        assert not calls

    def test_ambiguous_schemas_without_marker_warn(self, tmp_path, monkeypatch):
        """No marker to choose by + multiple schemas installed: refuse to
        guess, warn instead."""
        feature_dir, _ = self._install(tmp_path, extra_areas=("ui",))
        calls = self._capture_run(monkeypatch)

        ok, msg = check_eval_criteria(feature_dir)

        assert ok is CheckStatus.WARN
        assert "ambiguous" in msg
        assert not calls


# ---------------------------------------------------------------------------
# check_plan_eval_prediction
# ---------------------------------------------------------------------------


class TestCheckPlanEvalPrediction:
    def test_valid_prediction(self, tmp_path):
        write(tmp_path / "plan.md", VALID_PLAN)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.PASS
        assert "4.6" in msg
        assert "4.4" in msg

    def test_missing_prediction_block(self, tmp_path):
        write(tmp_path / "plan.md", "# Plan\nNo prediction here.\n")
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "missing evaluation_prediction" in msg

    def test_null_values(self, tmp_path):
        write(tmp_path / "plan.md", """\
            # Plan

            ```yaml
            evaluation_prediction:
              first:
                fast: {score: null, evidence: null}
                average: 4.0
            ```
        """)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "null" in msg

    def test_below_threshold_warns_rather_than_blocks(self, tmp_path):
        """A self-predicted average is a forecast, not evidence. It is reported
        and it does not block — `govkit evidence` gates on measurement."""
        write(tmp_path / "plan.md", """\
            # Plan

            ```yaml
            evaluation_prediction:
              first:
                average: 3.5
              virtues:
                average: 4.2
            ```
        """)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.WARN
        assert "3.5" in msg
        assert "forecast" in msg.lower()

    def test_unrelated_earlier_yaml_block_is_not_absorbed(self, tmp_path):
        """The block pattern anchored on the *first* ```yaml fence and let `.*?`
        run past intervening fences, so an unrelated earlier block's `: null` was
        reported as an evaluation_prediction null."""
        write(tmp_path / "plan.md", """\
            # Plan

            ```yaml
            rollout:
              canary_percent: null
            ```

            ```yaml
            evaluation_prediction:
              first:
                average: 4.6
              virtues:
                average: 4.4
            ```
        """)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.PASS, msg

    def test_yml_fence_is_accepted(self, tmp_path):
        """```yml is as valid as ```yaml and must resolve the same block."""
        write(tmp_path / "plan.md", """\
            # Plan

            ```yml
            evaluation_prediction:
              first:
                average: 4.6
              virtues:
                average: 4.4
            ```
        """)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.PASS, msg


class TestPredictionInternalConsistency:
    """The declared `average:` was never checked against the scores beside it, so
    a plan could claim 4.5 over scores averaging 3.1. Cross-check only where
    individual scores are present; declared-only plans stay valid."""

    def test_declared_average_contradicting_its_scores_fails(self, tmp_path):
        write(tmp_path / "plan.md", """\
            # Plan

            ```yaml
            evaluation_prediction:
              first:
                fast: {score: 3, evidence: "x"}
                isolated: {score: 3, evidence: "x"}
                repeatable: {score: 3, evidence: "x"}
                self_verifying: {score: 3, evidence: "x"}
                timely: {score: 3, evidence: "x"}
                average: 4.5
            ```
        """)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "first" in msg and "4.5" in msg

    def test_rounded_declared_average_is_tolerated(self, tmp_path):
        """31/7 = 4.4285... declared as 4.4 — one-decimal rounding, not a lie.
        `features/ui_task_dashboard/plan.md` declares 4.71 for 33/7 = 4.7142..."""
        write(tmp_path / "plan.md", VALID_PLAN)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.PASS, msg

    def test_declared_only_plan_still_passes(self, tmp_path):
        """Backward compatibility: no individual scores means nothing to cross-check."""
        write(tmp_path / "plan.md", """\
            # Plan

            ```yaml
            evaluation_prediction:
              first:
                average: 4.6
              virtues:
                average: 4.4
            ```
        """)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.PASS, msg

    def test_individual_score_below_three_fails(self, tmp_path):
        """FIRST_SCORING_RUBRIC.md: 'Fail: average < 4.0 OR any individual score
        below 3'. Only the average half was enforced."""
        write(tmp_path / "plan.md", """\
            # Plan

            ```yaml
            evaluation_prediction:
              first:
                fast: {score: 5, evidence: "x"}
                isolated: {score: 5, evidence: "x"}
                repeatable: {score: 5, evidence: "x"}
                self_verifying: {score: 5, evidence: "x"}
                timely: {score: 2, evidence: "flaky"}
                average: 4.4
            ```
        """)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.WARN, "a forecast below the floor is information, not a blocker"
        assert "below 3" in msg

    def test_ui_shape_is_cross_checked(self, tmp_path):
        """governance/ui/templates/plan.md nests scores under
        `component_tests.FIRST_scores` and declares `predicted_average`."""
        write(tmp_path / "plan.md", """\
            # Plan

            ```yaml
            evaluation_prediction:
              component_tests:
                FIRST_scores:
                  fast: { score: 3, rationale: "" }
                  isolated: { score: 3, rationale: "" }
                  repeatable: { score: 3, rationale: "" }
                  self_verifying: { score: 3, rationale: "" }
                  timely: { score: 3, rationale: "" }
                predicted_average: 4.8
              accessibility:
                predicted_axe_violations: 0
                wcag_level: AA
            ```
        """)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "component_tests" in msg

    def test_ui_shape_consistent_prediction_passes(self, tmp_path):
        write(tmp_path / "plan.md", """\
            # Plan

            ```yaml
            evaluation_prediction:
              component_tests:
                FIRST_scores:
                  fast: { score: 5, rationale: "" }
                  isolated: { score: 4, rationale: "" }
                  repeatable: { score: 4, rationale: "" }
                  self_verifying: { score: 5, rationale: "" }
                  timely: { score: 4, rationale: "" }
                predicted_average: 4.4
              accessibility:
                predicted_axe_violations: 0
                wcag_level: AA
            ```
        """)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.PASS, msg

    def test_shipped_worked_example_still_passes(self, tmp_path):
        """Non-vacuous guard against tightening the check past govkit's own payload."""
        repo_root = Path(__file__).resolve().parent.parent
        example = repo_root / "features" / "ui_task_dashboard"
        ok, msg = check_plan_eval_prediction(example)
        assert ok is CheckStatus.PASS, msg

    def test_missing_file(self, tmp_path):
        tmp_path.mkdir(exist_ok=True)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "not found" in msg

    def test_missing_averages(self, tmp_path):
        write(tmp_path / "plan.md", """\
            # Plan

            ```yaml
            evaluation_prediction:
              first:
                fast: {score: 5, evidence: "fast"}
            ```
        """)
        ok, msg = check_plan_eval_prediction(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "missing average" in msg


# ---------------------------------------------------------------------------
# check_gherkin_nfr_coverage
# ---------------------------------------------------------------------------


class TestCheckGherkinNfrCoverage:
    def test_matching_coverage(self, tmp_path):
        write(tmp_path / "nfrs.md", VALID_NFRS)
        write(tmp_path / "acceptance.feature", """\
            Feature: Sample

              @nfr-performance
              Scenario: Performance test
                Given load
                When request
                Then fast

              @nfr-security
              Scenario: Security test
                Given auth
                When request
                Then authorized
        """)
        ok, msg = check_gherkin_nfr_coverage(tmp_path)
        assert ok is CheckStatus.PASS

    def test_missing_nfr_tag(self, tmp_path):
        write(tmp_path / "nfrs.md", VALID_NFRS)
        write(tmp_path / "acceptance.feature", """\
            Feature: Sample

              @nfr-performance
              Scenario: Performance test
                Given load
                When request
                Then fast
        """)
        ok, msg = check_gherkin_nfr_coverage(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "@nfr-security" in msg

    def test_no_populated_nfrs(self, tmp_path):
        write(tmp_path / "nfrs.md", """\
            ## Performance
            - TBD
        """)
        write(tmp_path / "acceptance.feature", VALID_FEATURE)
        ok, msg = check_gherkin_nfr_coverage(tmp_path)
        assert ok is CheckStatus.PASS  # no populated categories, so coverage not required

    # -- data-shaped NFRs: @nfr-* headings, table-style sections -------------

    def test_data_table_nfrs_missing_tag_fails(self, tmp_path):
        """A data nfrs.md populates its categories with table rows under
        `## @nfr-*` headings; a populated category with no matching tag in
        acceptance.feature must fail."""
        write(tmp_path / "nfrs.md", """\
            ## @nfr-freshness

            | Concern | Target |
            |---|---|
            | Schedule | Daily 06:00 UTC |

            ## @nfr-pii

            | Column | Treatment |
            |---|---|
            | customer_email | Hashed |
        """)
        write(tmp_path / "acceptance.feature", """\
            Feature: Sample

              @nfr-pii
              Scenario: Masked outside prod
                Given an analyst in staging
                Then customer_email is masked
        """)
        ok, msg = check_gherkin_nfr_coverage(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "@nfr-freshness" in msg
        assert "@nfr-pii" not in msg

    def test_data_table_nfrs_full_coverage_passes(self, tmp_path):
        write(tmp_path / "nfrs.md", """\
            ## @nfr-freshness

            | Concern | Target |
            |---|---|
            | Schedule | Daily 06:00 UTC |

            ## @nfr-lineage

            | Concern | Target |
            |---|---|
            | Source-to-mart capture | Every prod run |
        """)
        write(tmp_path / "acceptance.feature", """\
            Feature: Sample

              @nfr-freshness
              Scenario: Fresh by 07:00
                Given the schedule
                Then staleness <= 1 hour

              @nfr-lineage
              Scenario: Lineage captured
                Given a prod run
                Then lineage shows the upstream
        """)
        ok, msg = check_gherkin_nfr_coverage(tmp_path)
        assert ok is CheckStatus.PASS

    def test_plain_heading_normalizes_to_category(self, tmp_path):
        """`## Freshness` and `## @nfr-freshness` are the same category."""
        write(tmp_path / "nfrs.md", """\
            ## Freshness

            | Concern | Target |
            |---|---|
            | Schedule | Hourly |
        """)
        write(tmp_path / "acceptance.feature", VALID_FEATURE)
        ok, msg = check_gherkin_nfr_coverage(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "@nfr-freshness" in msg

    def test_new_categories_recognized_in_bullet_form(self, tmp_path):
        """cost/quality (and the other data categories) are known regardless
        of section style."""
        write(tmp_path / "nfrs.md", """\
            ## Cost
            - Alert at 2x rolling median credit usage

            ## Quality
            - customer_id unique, severity error
        """)
        write(tmp_path / "acceptance.feature", VALID_FEATURE)
        ok, msg = check_gherkin_nfr_coverage(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "@nfr-cost" in msg
        assert "@nfr-quality" in msg

    def test_header_only_table_is_not_populated(self, tmp_path):
        """A table with header + separator but no data rows is scaffolding,
        like a lone TBD bullet — it demands no tag."""
        write(tmp_path / "nfrs.md", """\
            ## @nfr-freshness

            | Concern | Target |
            |---|---|
        """)
        write(tmp_path / "acceptance.feature", VALID_FEATURE)
        ok, msg = check_gherkin_nfr_coverage(tmp_path)
        assert ok is CheckStatus.PASS

    def test_table_rows_all_tbd_are_not_populated(self, tmp_path):
        write(tmp_path / "nfrs.md", """\
            ## @nfr-cost

            | Concern | Target |
            |---|---|
            | Baseline | TBD |
        """)
        write(tmp_path / "acceptance.feature", VALID_FEATURE)
        ok, msg = check_gherkin_nfr_coverage(tmp_path)
        assert ok is CheckStatus.PASS

    def test_checkbox_line_populates_section(self, tmp_path):
        write(tmp_path / "nfrs.md", """\
            ## @nfr-compliance
            - [x] GDPR deletion propagates within 24 hours
        """)
        write(tmp_path / "acceptance.feature", VALID_FEATURE)
        ok, msg = check_gherkin_nfr_coverage(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "@nfr-compliance" in msg

    def test_bundled_data_starter_has_full_coverage(self):
        """The worked example must satisfy the contract it demonstrates:
        every category starter_data/nfrs.md populates has a tagged scenario."""
        from cli import paths

        starter = paths.REPO_ROOT / "features" / "starter_data"
        ok, msg = check_gherkin_nfr_coverage(starter)
        assert ok is CheckStatus.PASS, msg

    def test_missing_files(self, tmp_path):
        tmp_path.mkdir(exist_ok=True)
        ok, msg = check_gherkin_nfr_coverage(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "missing" in msg


# ---------------------------------------------------------------------------
# Data prediction gate (ADR-0001)
# ---------------------------------------------------------------------------


class TestDataPredictionGate:
    def _data_target(self, tmp_path, marker_type="data"):
        target = tmp_path / "target"
        feature = target / "features" / "feat"
        write(feature / "acceptance.feature", """\
            Feature: Sample

              @nfr-performance
              Scenario: Fast
                Given load
                When request
                Then fast

              @nfr-security
              Scenario: Secure
                Given auth
                When request
                Then authorized
        """)
        write(feature / "nfrs.md", VALID_NFRS)
        write(feature / "eval_criteria.yaml", VALID_EVAL_CRITERIA)
        write(feature / "architecture_preflight.md", "# Preflight\n\nDone.\n")
        write(feature / "plan.md", "# Plan\n\nSteps only — no prediction block.\n")
        (target / ".govkit").mkdir(parents=True, exist_ok=True)
        (target / ".govkit" / "marker.json").write_text(json.dumps({
            "version": "0.14.0", "level": "4", "agent": "claude-code",
            "options": {"type": marker_type, "ci": "github"},
        }), encoding="utf-8")
        return target

    def test_data_feature_passes_without_prediction_block(self, tmp_path):
        """ADR-0001: data features carry no FIRST/Virtue self-prediction."""
        target = self._data_target(tmp_path)
        assert run_validation(target, level="4") == 0

    def test_backend_feature_still_requires_prediction(self, tmp_path):
        target = self._data_target(tmp_path, marker_type="api")
        assert run_validation(target, level="4") == 1

    def test_starter_plan_has_no_prediction_block(self):
        """The starter must not re-introduce the (drifted) prediction
        vocabulary the ADR retired."""
        from cli import paths

        text = (paths.REPO_ROOT / "features" / "starter_data" / "plan.md").read_text(
            encoding="utf-8",
        )
        assert "evaluation_prediction" not in text

    def test_adr_ships_in_payload(self):
        from cli import paths

        adr = (
            paths.EXTENSION_PACKS_DIR / "architecture-contracts" / "docs" / "data" / "architecture" / "ADR"
            / "0001-data-features-skip-prediction-gate.md"
        )
        assert adr.is_file()
        assert "Accepted" in adr.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# run_validation
# ---------------------------------------------------------------------------


class TestRunValidation:
    def test_valid_project_returns_zero(self, tmp_path):
        features = tmp_path / "features"
        make_full_feature(features / "my_feature", **{
            "acceptance.feature": """\
                Feature: My feature

                  @nfr-performance
                  Scenario: Fast response
                    Given a request
                    When processed
                    Then response is fast

                  @nfr-security
                  Scenario: Auth required
                    Given no credentials
                    When request made
                    Then rejected
            """,
        })
        result = run_validation(tmp_path)
        assert result == 0

    def test_invalid_feature_returns_one(self, tmp_path):
        features = tmp_path / "features"
        feature_dir = features / "bad_feature"
        feature_dir.mkdir(parents=True)
        # Only create one artifact — most checks will fail
        write(feature_dir / "acceptance.feature", VALID_FEATURE)
        result = run_validation(tmp_path, level="4")
        assert result == 1

    def test_skips_starters(self, tmp_path):
        features = tmp_path / "features"
        # Create a starter — should be skipped
        make_full_feature(features / "starter_backend")
        # Create a valid feature
        make_full_feature(features / "real_feature", **{
            "acceptance.feature": """\
                Feature: Real feature

                  @nfr-performance
                  Scenario: Fast
                    Given a request
                    When processed
                    Then fast

                  @nfr-security
                  Scenario: Secure
                    Given auth
                    When request
                    Then ok
            """,
        })
        result = run_validation(tmp_path)
        assert result == 0

    def test_skips_any_starter_named_dir(self, tmp_path):
        """Any dir matching the starter grammar is govkit's, not the team's.
        validate must skip starters it has never heard of — upgrade already
        does — so a starter shipped by a future govkit cannot fail a target's
        validation. (An incomplete starter-named dir would fail if scanned.)"""
        features = tmp_path / "features"
        incomplete = features / "starter_custom"
        incomplete.mkdir(parents=True)
        write(incomplete / "acceptance.feature", VALID_FEATURE)
        result = run_validation(tmp_path, level="4")
        assert result == 0

    def test_missing_target_returns_one(self, tmp_path):
        result = run_validation(tmp_path / "nonexistent")
        assert result == 1

    def test_missing_features_dir_returns_one_at_l4(self, tmp_path):
        # At L4 (Spec-Driven Add-On) a missing features/ dir is an error.
        # At L3 (Foundations) it is fine — see test_maturity_model.TestValidateNoOpAtL3.
        result = run_validation(tmp_path, level="4")
        assert result == 1

    def test_no_features_returns_zero(self, tmp_path):
        (tmp_path / "features").mkdir()
        result = run_validation(tmp_path)
        assert result == 0

    def test_explicit_level_overrides_marker(self, tmp_path):
        """Explicit level parameter takes precedence over .govkit marker.

        Regression guard: a project with marker `level: "3"` but only 3 artifacts per
        feature must still fail explicit `level="4"` validation. This is critical for
        the v0.6→v0.7 marker migration story (see plan §7.2): legacy L3 projects need
        to migrate to L4 and add the two missing artifacts.
        """
        features = tmp_path / "features"
        feature_dir = features / "my_feature"
        feature_dir.mkdir(parents=True)
        # 3-artifact feature (legacy v0.6 L3 shape)
        write(feature_dir / "acceptance.feature", VALID_FEATURE)
        write(feature_dir / "nfrs.md", VALID_NFRS)
        write(feature_dir / "plan.md", "# Plan\n\n## Increments\n\n### Increment 1\nGoal: implement\n")
        marker = tmp_path / ".govkit"
        marker.write_text(json.dumps({"level": "3"}), encoding="utf-8")
        # Explicit L4 must override the marker and fail (eval_criteria + arch_preflight missing)
        result = run_validation(tmp_path, level="4")
        assert result == 1


# ---------------------------------------------------------------------------
# Level 5 validation
# ---------------------------------------------------------------------------


VALID_L5_NFRS = """\
    ## Performance
    - Response time < 200ms

    ## Security
    - Auth required

    ## LLM Latency
    - p50 < 500ms, p95 < 2s

    ## LLM Cost
    - per-request < $0.05

    ## LLM Fallback
    - fallback to secondary model within 3s

    ## LLM Safety
    - guardrail mode = nemo, zero jailbreak passes
"""

VALID_L5_EVAL_CRITERIA = """\
    version: 1
    mode: llm
    owner: team-ai

    unit_tests:
      enforce_FIRST: true
      minimum_FIRST_average: 4

    code_quality:
      enforce_virtues: true
      minimum_virtue_average: 4

    llm_evaluation:
      criteria:
        - name: faithfulness
          eval_class: deepeval_faithfulness
          threshold: 0.8
          fail_on: below_threshold
          tool: deepeval
        - name: adversarial
          eval_class: promptfoo_adversarial
          threshold: 1.0
          fail_on: below_threshold
          tool: promptfoo
      dataset: tests/eval/my_feature/eval_sets/dataset.json
      fail_on_regression: true
"""

VALID_L5_PREFLIGHT = """\
    # Architecture Preflight: my_feature

    ## 1. Artifact Review
    All present.

    ## 2. Standards Referenced
    ARCH_CONTRACT, BOUNDARIES

    ## 3. Boundary Analysis
    No violations.

    ## 4. API Impact
    No API impact.

    ## 5. Security Impact
    No security impact.

    ## 6. Evaluation Impact
    Mode: llm

    ## 7. ADR Determination
    ADR required: no

    ## 8. Shared Contract Analysis
    No shared contract produced.

    ## 9. Preflight Conclusion
    Approved.

    ## 10. LLM Gateway Configuration
    LiteLLM configured: yes

    ## 11. Observability Configuration
    OpenLLMetry: yes, Langfuse: yes

    ## 12. Guardrails Configuration
    Mode: nemo

    ## 13. Evaluation Strategy
    DeepEval: yes, Promptfoo: yes

    ## 14. LLM NFR Validation
    All populated.
"""


def make_l5_feature(feature_dir: Path, **overrides) -> None:
    """Create a valid Level 5 feature directory."""
    defaults = {
        "acceptance.feature": """\
            Feature: L5 feature

              @nfr-performance
              Scenario: Fast
                Given a request
                When processed
                Then fast

              @nfr-security
              Scenario: Secure
                Given auth
                When request
                Then ok
        """,
        "nfrs.md": VALID_L5_NFRS,
        "eval_criteria.yaml": VALID_L5_EVAL_CRITERIA,
        "plan.md": VALID_PLAN,
        "architecture_preflight.md": VALID_L5_PREFLIGHT,
    }
    defaults.update(overrides)
    feature_dir.mkdir(parents=True, exist_ok=True)
    for name, content in defaults.items():
        write(feature_dir / name, content)


class TestL5Validation:
    def test_l5_passes_with_all_checks(self, tmp_path):
        """Full valid L5 feature passes all 9 checks."""
        features = tmp_path / "features"
        make_l5_feature(features / "genai_feature")
        result = run_validation(tmp_path, level="5")
        assert result == 0

    def test_l5_missing_llm_nfrs_fails(self, tmp_path):
        """L5 fails when LLM NFR categories are TBD."""
        features = tmp_path / "features"
        make_l5_feature(features / "bad_nfrs", **{
            "nfrs.md": """\
                ## Performance
                - Response < 200ms

                ## Security
                - Auth required

                ## LLM Latency
                - TBD

                ## LLM Cost
                - TBD

                ## LLM Fallback
                - TBD

                ## LLM Safety
                - TBD
            """,
        })
        result = run_validation(tmp_path, level="5")
        assert result == 1

    def test_l5_missing_model_evaluation_criteria_fails(self, tmp_path):
        """L5 fails when mode:llm declares no model evaluation criteria."""
        features = tmp_path / "features"
        make_l5_feature(features / "no_model_criteria", **{
            "eval_criteria.yaml": """\
                version: 1
                mode: llm
                unit_tests:
                  enforce_FIRST: true
                  minimum_FIRST_average: 4
                code_quality:
                  enforce_virtues: true
                  minimum_virtue_average: 4
                llm_evaluation:
                  criteria: []
                  dataset: eval_sets/test.json
                  fail_on_regression: true
            """,
        })
        result = run_validation(tmp_path, level="5")
        assert result == 1

    def test_l5_provider_neutral_custom_criterion_passes(self, tmp_path):
        """A configured custom evaluator is valid without a bundled product profile."""
        features = tmp_path / "features"
        make_l5_feature(features / "custom_evaluator", **{
            "eval_criteria.yaml": """\
                version: 1
                mode: llm
                unit_tests:
                  enforce_FIRST: true
                  minimum_FIRST_average: 4
                code_quality:
                  enforce_virtues: true
                  minimum_virtue_average: 4
                llm_evaluation:
                  criteria:
                    - name: groundedness
                      eval_class: custom
                      threshold: 0.9
                      fail_on: below_threshold
                      tool: custom
                  dataset: eval_sets/test.json
                  fail_on_regression: true
            """,
        })
        assert run_validation(tmp_path, level="5") == 0

    def test_l5_missing_preflight_sections_fails(self, tmp_path):
        """L5 fails when architecture_preflight.md is missing L5 sections."""
        features = tmp_path / "features"
        make_l5_feature(features / "no_l5_sections", **{
            "architecture_preflight.md": """\
                # Architecture Preflight
                ## 1. Artifact Review
                All present.
                ## 9. Preflight Conclusion
                Approved.
            """,
        })
        result = run_validation(tmp_path, level="5")
        assert result == 1

    def test_l5_backward_compatible_with_l4(self, tmp_path):
        """L4 features still validate at L4 even when L5 exists."""
        features = tmp_path / "features"
        make_full_feature(features / "l4_feature", **{
            "acceptance.feature": """\
                Feature: L4 feature

                  @nfr-performance
                  Scenario: Fast
                    Given a request
                    When processed
                    Then fast

                  @nfr-security
                  Scenario: Secure
                    Given auth
                    When request
                    Then ok
            """,
        })
        result = run_validation(tmp_path, level="4")
        assert result == 0

    def test_l5_skips_llm_checks_for_deterministic(self, tmp_path):
        """L5 LLM checks are skipped when mode is deterministic."""
        features = tmp_path / "features"
        make_l5_feature(features / "deterministic_feature", **{
            "eval_criteria.yaml": VALID_EVAL_CRITERIA,  # mode: deterministic
        })
        result = run_validation(tmp_path, level="5")
        assert result == 0

    def test_l5_skips_l5_starters(self, tmp_path):
        """L5 starters are skipped during validation."""
        features = tmp_path / "features"
        make_l5_feature(features / "starter_backend_l5")
        make_l5_feature(features / "starter_cli_l5")
        result = run_validation(tmp_path, level="5")
        assert result == 0

    def test_level_5_from_govkit_marker(self, tmp_path):
        """Validation auto-detects level 5 from .govkit marker."""
        import json

        features = tmp_path / "features"
        make_l5_feature(features / "genai_feature")
        marker = tmp_path / ".govkit"
        marker.write_text(json.dumps({"level": "5"}), encoding="utf-8")
        result = run_validation(tmp_path)
        assert result == 0


# ---------------------------------------------------------------------------
# Multi-agent validation
# ---------------------------------------------------------------------------

VALID_AGENT_TOPOLOGY = """\
    # Agent Topology: my_feature

    ## Orchestrator
    - **Role:** Route queries to specialists
    - **System Prompt:** `src/agents/orchestrator/system_prompt.md`
    - **Model:** gpt-4o

    ## Specialist Agents

    ### analysis-agent
    - **Role:** Classify the input
    - **Input State:** query: str
    - **Output State:** classification: str
    - **System Prompt:** `src/agents/analysis/system_prompt.md`

    ## Routing Logic
    START → orchestrator
    orchestrator → analysis-agent (always)
    analysis-agent → END

    ## Failure Modes
    - Per-node timeout: 30s
    - Graph timeout: 120s
"""

MULTI_AGENT_EVAL_CRITERIA = """\
    version: 1
    mode: llm
    multi_agent: true
    owner: team-ai

    unit_tests:
      enforce_FIRST: true
      minimum_FIRST_average: 4

    code_quality:
      enforce_virtues: true
      minimum_virtue_average: 4

    llm_evaluation:
      criteria:
        - name: faithfulness
          eval_class: deepeval_faithfulness
          threshold: 0.8
          fail_on: below_threshold
          tool: deepeval
      dataset: tests/eval/my_feature/eval_sets/dataset.json
      fail_on_regression: true

    multi_agent_evaluation:
      topology_validated: true
      system_prompt_governed: true
"""


class TestMultiAgentValidation:
    def test_topology_exists_pass(self, tmp_path):
        """check_agent_topology_exists passes when agent_topology.md is present."""
        write(tmp_path / "eval_criteria.yaml", MULTI_AGENT_EVAL_CRITERIA)
        write(tmp_path / "agent_topology.md", VALID_AGENT_TOPOLOGY)
        ok, msg = check_agent_topology_exists(tmp_path)
        assert ok is CheckStatus.PASS
        assert "agent_topology.md present" in msg

    def test_topology_exists_missing_fails(self, tmp_path):
        """check_agent_topology_exists fails when multi_agent: true but file missing."""
        write(tmp_path / "eval_criteria.yaml", MULTI_AGENT_EVAL_CRITERIA)
        ok, msg = check_agent_topology_exists(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "missing" in msg

    def test_topology_exists_empty_fails(self, tmp_path):
        """check_agent_topology_exists fails when agent_topology.md is empty."""
        write(tmp_path / "eval_criteria.yaml", MULTI_AGENT_EVAL_CRITERIA)
        (tmp_path / "agent_topology.md").write_text("", encoding="utf-8")
        ok, msg = check_agent_topology_exists(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "empty" in msg

    def test_topology_exists_not_declared_skips(self, tmp_path):
        """check_agent_topology_exists skips when multi_agent not declared."""
        write(tmp_path / "eval_criteria.yaml", "version: 1\nmode: llm\n")
        ok, msg = check_agent_topology_exists(tmp_path)
        assert ok is CheckStatus.PASS
        assert "not applicable" in msg

    def test_topology_exists_no_eval_criteria_skips(self, tmp_path):
        """check_agent_topology_exists skips when eval_criteria.yaml is missing."""
        ok, msg = check_agent_topology_exists(tmp_path)
        assert ok is CheckStatus.PASS
        assert "not applicable" in msg

    def test_topology_sections_pass(self, tmp_path):
        """check_agent_topology_sections passes when all four sections present."""
        write(tmp_path / "eval_criteria.yaml", MULTI_AGENT_EVAL_CRITERIA)
        write(tmp_path / "agent_topology.md", VALID_AGENT_TOPOLOGY)
        ok, msg = check_agent_topology_sections(tmp_path)
        assert ok is CheckStatus.PASS
        assert "all required sections" in msg

    def test_topology_sections_missing_one_fails(self, tmp_path):
        """check_agent_topology_sections fails when a required section is absent."""
        write(tmp_path / "eval_criteria.yaml", MULTI_AGENT_EVAL_CRITERIA)
        write(tmp_path / "agent_topology.md", """\
            # Agent Topology

            ## Orchestrator
            - Role: route

            ## Specialist Agents
            ### agent-a
            - Role: analyse

            ## Routing Logic
            START → END

            # Missing Failure Modes section
        """)
        ok, msg = check_agent_topology_sections(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "Failure Modes" in msg

    def test_topology_sections_not_declared_skips(self, tmp_path):
        """check_agent_topology_sections skips when multi_agent not declared."""
        write(tmp_path / "eval_criteria.yaml", "version: 1\nmode: llm\n")
        ok, msg = check_agent_topology_sections(tmp_path)
        assert ok is CheckStatus.PASS
        assert "not applicable" in msg

    def test_topology_sections_file_missing_fails(self, tmp_path):
        """check_agent_topology_sections fails when file is missing (multi_agent declared)."""
        write(tmp_path / "eval_criteria.yaml", MULTI_AGENT_EVAL_CRITERIA)
        ok, msg = check_agent_topology_sections(tmp_path)
        assert ok is CheckStatus.FAIL
        assert "not found" in msg

    def test_l5_multi_agent_full_pass(self, tmp_path):
        """Full L5 validation passes for a multi-agent feature with topology present."""
        features = tmp_path / "features"
        make_l5_feature(
            features / "ma_feature",
            **{
                "eval_criteria.yaml": MULTI_AGENT_EVAL_CRITERIA,
                "agent_topology.md": VALID_AGENT_TOPOLOGY,
            },
        )
        result = run_validation(tmp_path, level="5")
        assert result == 0

    def test_l5_multi_agent_missing_topology_fails(self, tmp_path):
        """L5 validation fails when multi_agent: true but agent_topology.md is absent."""
        features = tmp_path / "features"
        make_l5_feature(
            features / "ma_feature",
            **{"eval_criteria.yaml": MULTI_AGENT_EVAL_CRITERIA},
        )
        result = run_validation(tmp_path, level="5")
        assert result == 1

    def test_l5_non_multi_agent_unaffected(self, tmp_path):
        """Standard L5 features without multi_agent: true are not affected."""
        features = tmp_path / "features"
        make_l5_feature(features / "single_agent_feature")
        result = run_validation(tmp_path, level="5")
        assert result == 0


# ---------------------------------------------------------------------------
# UI-shape validation (v0.8)
# ---------------------------------------------------------------------------


def _write_ui_marker(target: Path, level: str, ui_type: str = "ui-react") -> None:
    """Write a v0.8 .govkit marker for a UI-shape install."""
    marker = {
        "version": "0.8.0",
        "level": level,
        "agent": "claude-code",
        "options": {"type": ui_type, "ci": "github"},
        "applied_at": "2026-05-18T00:00:00+00:00",
    }
    (target / ".govkit").write_text(json.dumps(marker), encoding="utf-8")


class TestValidateUiShapes:
    """UI shapes validate with the common five-artifact hard gate.

    The design brief is scaffolded and reviewed during preflight, but remains
    advisory to the CLI completeness check in this increment.
    """

    def test_ui_react_l3_no_op(self, tmp_path, monkeypatch):
        """L3 UI install validates clean — L3 short-circuits regardless of type."""
        monkeypatch.setenv("GOVKIT_NO_SHAPE_MIGRATION_WARNING", "1")
        _write_ui_marker(tmp_path, level="3", ui_type="ui-react")
        result = run_validation(tmp_path)
        assert result == 0, "L3 UI install must short-circuit and return 0"

    def test_ui_react_l4_5_artifact_passes(self, tmp_path, monkeypatch):
        """L4 UI install with a complete five-artifact feature validates clean."""
        monkeypatch.setenv("GOVKIT_NO_SHAPE_MIGRATION_WARNING", "1")
        _write_ui_marker(tmp_path, level="4", ui_type="ui-react")
        features = tmp_path / "features"
        make_full_feature(features / "hello_world_ui", **{
            "nfrs.md": "## Performance\n- LCP under 2500ms on 4G\n",
            "acceptance.feature": """\
                Feature: Hello World UI Card

                  @e2e
                  Scenario: Render the default greeting
                    Given the hello card page is loaded
                    When the page finishes rendering
                    Then the card displays "hello, world"

                  @e2e @nfr-performance
                  Scenario: Page meets LCP target
                    Given the hello card page is loaded
                    When Core Web Vitals are measured
                    Then LCP is below 2500ms
            """,
        })
        result = run_validation(tmp_path)
        assert result == 0, "L4 UI install with five-artifact feature must validate clean"

    def test_ui_angular_l4_5_artifact_passes(self, tmp_path, monkeypatch):
        """Same as the react case but with ui-angular marker — type is opaque to validate."""
        monkeypatch.setenv("GOVKIT_NO_SHAPE_MIGRATION_WARNING", "1")
        _write_ui_marker(tmp_path, level="4", ui_type="ui-angular")
        features = tmp_path / "features"
        make_full_feature(features / "hello_world_ui", **{
            "nfrs.md": "## Performance\n- LCP under 2500ms on 4G\n",
            "acceptance.feature": """\
                Feature: Hello World UI Card

                  @e2e
                  Scenario: Render
                    Given the page is loaded
                    When rendered
                    Then the card displays "hello, world"

                  @e2e @nfr-performance
                  Scenario: LCP target
                    Given the page is loaded
                    When measured
                    Then LCP is below 2500ms
            """,
        })
        result = run_validation(tmp_path)
        assert result == 0, "L4 UI install (angular) with five-artifact feature must validate clean"

    def test_ui_nextjs_design_artifact_is_advisory_to_completeness(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.setenv("GOVKIT_NO_SHAPE_MIGRATION_WARNING", "1")
        _write_ui_marker(tmp_path, level="4", ui_type="ui-nextjs")
        feature = tmp_path / "features" / "dashboard"
        make_full_feature(feature, **{
            "nfrs.md": "## Performance\n- LCP under 2500ms on 4G\n",
            "acceptance.feature": """\
                Feature: Dashboard

                  @e2e @nfr-performance
                  Scenario: Page meets LCP target
                    Given the dashboard is loaded
                    When Core Web Vitals are measured
                    Then LCP is below 2500ms
            """,
        })
        (feature / "design.md").unlink()

        result = run_validation(tmp_path)

        assert result == 0

    def test_ui_marker_read_does_not_crash(self, tmp_path, monkeypatch):
        """`.govkit` carrying `type: ui-react` is read tolerantly by validate's marker path.

        Regression guard for the v0.8 marker shape — validate must not assume
        type ∈ {api, cli} when reading the marker.
        """
        monkeypatch.setenv("GOVKIT_NO_SHAPE_MIGRATION_WARNING", "1")
        _write_ui_marker(tmp_path, level="3", ui_type="ui-react")
        # No features/ dir — L3 still short-circuits cleanly via the marker level read.
        result = run_validation(tmp_path)
        assert result == 0

    def test_legacy_ui_option_in_marker_tolerated(self, tmp_path, monkeypatch):
        """Pre-v0.8 markers with `options.ui` must still be readable from validate's path.

        Locks in plan §7: legacy markers warn but never crash. The shape-migration
        warning is suppressed here so the test focuses on tolerance, not noise.
        """
        monkeypatch.setenv("GOVKIT_NO_SHAPE_MIGRATION_WARNING", "1")
        marker = {
            "version": "0.7.0",
            "level": "3",
            "agent": "claude-code",
            "options": {"type": "api", "ci": "github", "ui": "react"},  # legacy ui key
            "applied_at": "2026-04-01T00:00:00+00:00",
        }
        (tmp_path / ".govkit").write_text(json.dumps(marker), encoding="utf-8")
        result = run_validation(tmp_path)
        assert result == 0, "Legacy marker with options.ui must still validate (L3 short-circuit)"


# ---------------------------------------------------------------------------
# Architecture experiments (ADR 0020) — synthetic records; tooling behavior only
# ---------------------------------------------------------------------------


class TestArchitectureExperimentValidation:
    """`govkit validate` reports preflight outcomes and experiment records.
    Errors fail; outstanding and unverifiable evidence warns, or fails with
    --strict; features declaring neither record see no new output."""

    from datetime import datetime as _datetime

    NOW = _datetime.fromisoformat("2026-11-10T00:00:00+00:00")
    EXAMPLES = Path(__file__).resolve().parents[1] / "governance" / "examples" / "experiments"

    APPROVED_BLOCK = (
        "# Architecture Preflight\n\n## 9. Preflight Conclusion\n\n```yaml\n"
        "preflight_outcome:\n  status: approved-for-planning\n"
        "  reason: Inside accepted contracts.\n```\n"
    )

    def _scenario(self, tmp_path, name):
        import shutil

        shutil.copytree(self.EXAMPLES / name, tmp_path, dirs_exist_ok=True)
        (tmp_path / ".govkit").mkdir(exist_ok=True)
        return tmp_path

    def _lines(self, out):
        return [line for line in out.splitlines() if "architecture experiments:" in line]

    def _valid_full_feature(self, feature_dir, **overrides):
        make_full_feature(feature_dir, **{
            "acceptance.feature": """\
                Feature: Real feature

                  @nfr-performance
                  Scenario: Fast
                    Given a request
                    When processed
                    Then fast

                  @nfr-security
                  Scenario: Secure
                    Given auth
                    When request
                    Then ok
            """,
            **overrides,
        })

    def test_features_without_records_produce_identical_output(self, tmp_path, capsys, monkeypatch):
        self._valid_full_feature(tmp_path / "features" / "plain")
        assert run_validation(tmp_path, level="4", now=self.NOW) == 0
        with_check = capsys.readouterr().out
        monkeypatch.setattr(
            "cli.validate.check_architecture_experiments", lambda *a, **k: []
        )
        assert run_validation(tmp_path, level="4", now=self.NOW) == 0
        assert capsys.readouterr().out == with_check
        assert "architecture experiments" not in with_check

    def test_full_run_reports_a_clean_outcome(self, tmp_path, capsys):
        self._valid_full_feature(
            tmp_path / "features" / "boundary",
            **{"architecture_preflight.md": self.APPROVED_BLOCK},
        )
        assert run_validation(tmp_path, level="4", now=self.NOW) == 0
        [line] = self._lines(capsys.readouterr().out)
        assert "PASS" in line and "approved-for-planning" in line

    def test_full_run_fails_an_invalid_outcome_block(self, tmp_path, capsys):
        self._valid_full_feature(
            tmp_path / "features" / "broken",
            **{"architecture_preflight.md": "```yaml\npreflight_outcome:\n  status: aligned\n"
                                            "  reason: x\n```\n"},
        )
        assert run_validation(tmp_path, level="5", now=self.NOW) == 1
        [line] = self._lines(capsys.readouterr().out)
        assert "FAIL" in line and "invalid-outcome" in line

    def test_only_experiments_passes_a_clean_scenario(self, tmp_path, capsys):
        root = self._scenario(tmp_path, "relied")
        assert run_validation(root, level="4", only="experiments", now=self.NOW) == 0
        out = capsys.readouterr().out
        assert "features/discovery/" in out
        [line] = self._lines(out)
        assert "PASS" in line

    def test_outstanding_work_warns_and_fails_when_strict(self, tmp_path, capsys):
        root = self._scenario(tmp_path, "required")
        assert run_validation(root, level="4", only="experiments", now=self.NOW) == 0
        lines = self._lines(capsys.readouterr().out)
        assert {"experiment-outstanding", "experiment-required"} == {
            line.split(": ")[1].split(" ")[0] for line in lines
        }
        assert all("WARN" in line for line in lines)

        assert run_validation(root, level="4", only="experiments", strict=True,
                              now=self.NOW) == 1
        assert all("FAIL" in line for line in self._lines(capsys.readouterr().out))

    def test_stale_reliance_fails_without_strict(self, tmp_path, capsys):
        root = self._scenario(tmp_path, "stale")
        assert run_validation(root, level="4", only="experiments", now=self.NOW) == 1
        lines = self._lines(capsys.readouterr().out)
        assert any("FAIL" in line and "stale-reliance" in line for line in lines)
        assert any("WARN" in line and "stale-requirement" in line for line in lines)

    def test_synthetic_evidence_cannot_satisfy_application_requirement(self, tmp_path, capsys):
        root = self._scenario(tmp_path, "synthetic")
        assert run_validation(root, level="4", only="experiments", now=self.NOW) == 1
        out = capsys.readouterr().out
        assert "status-contradiction" in out and "insufficient-evidence-class" in out

    def test_expiry_uses_the_supplied_clock(self, tmp_path, capsys):
        from datetime import datetime

        root = self._scenario(tmp_path, "relied")
        later = datetime.fromisoformat("2027-03-01T00:00:00+00:00")
        assert run_validation(root, level="4", only="experiments", now=later) == 1
        out = capsys.readouterr().out
        assert "expired" in out and "stale-reliance" in out

    def test_only_experiments_skips_every_other_check(self, tmp_path, capsys):
        root = self._scenario(tmp_path, "boundary")
        bad_extension = root / "extensions" / "broken"
        bad_extension.mkdir(parents=True)
        (bad_extension / "manifest.yaml").write_text("id: 42\n", encoding="utf-8")
        assert run_validation(root, level="4", only="experiments", strict=True,
                              now=self.NOW) == 0
        out = capsys.readouterr().out
        assert "extensions" not in out
        assert "acceptance.feature" not in out and "nfrs.md" not in out

    def test_only_experiments_runs_without_a_feature_level(self, tmp_path, capsys):
        root = self._scenario(tmp_path, "stale")
        assert run_validation(root, only="experiments", now=self.NOW) == 1
        assert "stale-reliance" in capsys.readouterr().out

    def test_only_experiments_reports_when_nothing_is_declared(self, tmp_path, capsys):
        self._valid_full_feature(tmp_path / "features" / "plain")
        assert run_validation(tmp_path, level="4", only="experiments", now=self.NOW) == 0
        out = capsys.readouterr().out
        assert "No architecture experiment records or preflight outcomes" in out
        assert "features/plain/" not in out

    def test_starters_are_skipped(self, tmp_path, capsys):
        root = self._scenario(tmp_path, "stale")
        (root / "features" / "discovery").rename(root / "features" / "starter_discovery")
        assert run_validation(root, level="4", only="experiments", now=self.NOW) == 0
        assert "stale-reliance" not in capsys.readouterr().out


@pytest.mark.parametrize("agent", ["claude-code", "codex", "copilot"])
def test_real_l5_install_ships_experiment_schemas_and_validates(tmp_path, capsys, agent):
    """A real L5 API install for each agent ships both schemas; a copied
    example feature is then checked with `--only experiments`."""
    import argparse
    import shutil
    from datetime import datetime

    from cli.cmd_apply import cmd_apply

    target = tmp_path / "project"
    target.mkdir()
    cmd_apply(argparse.Namespace(
        agent=agent, target=str(target), level="5", type="api", ci="github",
        stack="python-fastapi", force=False, detect=False,
    ))
    for schema in ("experiment-set", "preflight-outcome"):
        assert (target / "governance" / "schemas" / f"{schema}.schema.json").is_file()
    example = TestArchitectureExperimentValidation.EXAMPLES / "stale"
    shutil.copytree(example, target, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("expected.json"))
    capsys.readouterr()
    now = datetime.fromisoformat("2026-11-10T00:00:00+00:00")
    assert run_validation(target, only="experiments", now=now) == 1
    assert "stale-reliance" in capsys.readouterr().out
