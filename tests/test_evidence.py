"""Measured evidence: read what CI actually produced, and say what it did not.

Two dimensions have unambiguous criteria today and are gated: Working (the test
run had no failures) and Accessibility (axe reported no critical or serious
violations). Everything else reports INCONCLUSIVE.

That is deliberate, not a shortfall to be papered over. Turning a 1-5 rubric
band into a pass/fail threshold is a calibration decision, and
`docs/data/architecture/ADR/0001-...` already warns that inventing a rubric
nobody has calibrated "recreates the ceremony this ADR removes". Fast therefore
reports its *observed* durations while staying INCONCLUSIVE until a team sets a
threshold — the measurement is real, the policy is theirs.
"""

from pathlib import Path

import pytest

from cli.evidence import (
    DIMENSIONS,
    FIRST_DIMENSIONS,
    VIRTUE_DIMENSIONS,
    Outcome,
    collect_evidence,
    summarize,
)

from tests.contract_sources import CONTRACTS

REPO_ROOT = Path(__file__).resolve().parent.parent


def _junit(tmp_path: Path, cases: list[tuple[str, float, bool]], name: str = "junit.xml") -> Path:
    """cases = [(test name, seconds, passed)]"""
    failures = sum(1 for _, _, ok in cases if not ok)
    body = "".join(
        f'<testcase classname="suite" name="{n}" time="{t}">'
        + ("" if ok else '<failure message="boom">trace</failure>')
        + "</testcase>"
        for n, t, ok in cases
    )
    path = tmp_path / name
    path.write_text(
        f'<?xml version="1.0"?><testsuites><testsuite name="suite" '
        f'tests="{len(cases)}" failures="{failures}" errors="0">{body}</testsuite></testsuites>',
        encoding="utf-8",
    )
    return path


def _axe(tmp_path: Path, impacts: list[str], name: str = "axe.json") -> Path:
    import json

    path = tmp_path / name
    path.write_text(
        json.dumps({"violations": [{"id": f"r{i}", "impact": imp, "nodes": [{}]}
                                   for i, imp in enumerate(impacts)]}),
        encoding="utf-8",
    )
    return path


def _by_dimension(verdicts) -> dict:
    return {v.dimension: v for v in verdicts}


class TestNoEvidence:
    def test_every_dimension_reported(self, tmp_path):
        """Silence about a dimension is how an unmeasured one reads as green."""
        verdicts = collect_evidence(tmp_path)
        assert {v.dimension for v in verdicts} == set(DIMENSIONS)

    def test_all_inconclusive_when_nothing_produced(self, tmp_path):
        verdicts = collect_evidence(tmp_path)
        assert all(v.outcome is Outcome.INCONCLUSIVE for v in verdicts), [
            (v.dimension, v.outcome) for v in verdicts if v.outcome is not Outcome.INCONCLUSIVE
        ]

    def test_empty_analysis_fails(self, tmp_path):
        """ci/README: every tool reports success on an empty analysis, so a
        misconfigured contract looks exactly like a clean repo."""
        exit_code, summary = summarize(collect_evidence(tmp_path))
        assert exit_code == 1
        assert "analysed nothing" in summary.lower()


class TestWorking:
    def test_passing_suite(self, tmp_path):
        _junit(tmp_path, [("t1", 0.01, True), ("t2", 0.02, True)])
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert v.outcome is Outcome.PASS, v.detail

    def test_failing_suite(self, tmp_path):
        _junit(tmp_path, [("t1", 0.01, True), ("t2", 0.02, False)])
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert v.outcome is Outcome.FAIL
        assert "1" in v.detail

    def test_failure_makes_the_run_fail(self, tmp_path):
        _junit(tmp_path, [("t1", 0.01, False)])
        exit_code, _ = summarize(collect_evidence(tmp_path))
        assert exit_code == 1

    def test_zero_test_suite_is_inconclusive_not_pass(self, tmp_path):
        """A JUnit file reporting no tests is an empty analysis, not a clean one."""
        _junit(tmp_path, [])
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert v.outcome is Outcome.INCONCLUSIVE, v.detail

    def test_unreadable_artifact_is_error_not_pass(self, tmp_path):
        (tmp_path / "junit.xml").write_text("<not-xml", encoding="utf-8")
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert v.outcome is Outcome.ERROR, v.detail

    def test_error_makes_the_run_fail(self, tmp_path):
        (tmp_path / "junit.xml").write_text("<not-xml", encoding="utf-8")
        exit_code, _ = summarize(collect_evidence(tmp_path))
        assert exit_code == 1


class TestAccessibility:
    def test_no_violations(self, tmp_path):
        _axe(tmp_path, [])
        v = _by_dimension(collect_evidence(tmp_path))["Accessibility"]
        assert v.outcome is Outcome.PASS, v.detail

    @pytest.mark.parametrize("impact", ["critical", "serious"])
    def test_blocking_impacts_fail(self, tmp_path, impact):
        _axe(tmp_path, [impact])
        v = _by_dimension(collect_evidence(tmp_path))["Accessibility"]
        assert v.outcome is Outcome.FAIL
        assert impact in v.detail

    @pytest.mark.parametrize("impact", ["moderate", "minor"])
    def test_non_blocking_impacts_pass_but_are_reported(self, tmp_path, impact):
        """The UI rubric bands minor violations at 3, not 1 — they are not a
        merge blocker, but they must not vanish either."""
        _axe(tmp_path, [impact])
        v = _by_dimension(collect_evidence(tmp_path))["Accessibility"]
        assert v.outcome is Outcome.PASS
        assert impact in v.detail

    def test_playwright_array_shape_is_read(self, tmp_path):
        """Playwright axe runs commonly write an array of results."""
        import json

        (tmp_path / "axe.json").write_text(
            json.dumps([{"violations": [{"id": "x", "impact": "critical", "nodes": [{}]}]}]),
            encoding="utf-8",
        )
        v = _by_dimension(collect_evidence(tmp_path))["Accessibility"]
        assert v.outcome is Outcome.FAIL


class TestFastReportsWithoutJudging:
    def test_durations_observed_but_outcome_stays_inconclusive(self, tmp_path):
        """The measurement is real; the threshold is the team's calibration to
        make. Inventing one here would recreate the ceremony being removed."""
        _junit(tmp_path, [("t1", 0.001, True), ("t2", 1.5, True)])
        v = _by_dimension(collect_evidence(tmp_path))["Fast"]
        assert v.outcome is Outcome.INCONCLUSIVE
        assert "1.5" in v.detail or "1500" in v.detail

    def test_no_junit_means_no_observation(self, tmp_path):
        v = _by_dimension(collect_evidence(tmp_path))["Fast"]
        assert v.outcome is Outcome.INCONCLUSIVE
        assert "no" in v.detail.lower()


class TestSummary:
    def test_partial_coverage_passes_but_names_the_gap(self, tmp_path):
        """Some measured, none failing: not a blocker, but the summary must say
        how much went unmeasured rather than printing a bare green."""
        _junit(tmp_path, [("t1", 0.01, True)])
        _axe(tmp_path, [])
        exit_code, summary = summarize(collect_evidence(tmp_path))
        assert exit_code == 0
        assert "2 measured" in summary
        assert "unmeasured" in summary.lower()

    def test_summary_never_claims_a_dimension_it_did_not_measure(self, tmp_path):
        _junit(tmp_path, [("t1", 0.01, True)])
        _, summary = summarize(collect_evidence(tmp_path))
        assert "Clear" not in summary.split("unmeasured")[0]


def test_clear_is_never_measurable(tmp_path):
    """Its only proxies reward verbosity over clarity. The contract says it must
    stay advisory; this pins that it can never report PASS."""
    _junit(tmp_path, [("t1", 0.01, True)])
    _axe(tmp_path, [])
    v = _by_dimension(collect_evidence(tmp_path))["Clear"]
    assert v.outcome is Outcome.INCONCLUSIVE
    assert "judgement" in v.detail.lower()


def test_dimensions_match_the_shipped_rubrics():
    """Non-vacuous guard: the dimension list must be the rubrics' own, or this
    module is measuring something govkit never asked for."""
    first = (CONTRACTS / "docs" / "backend" / "evaluation" / "FIRST_SCORING_RUBRIC.md").read_text(
        encoding="utf-8"
    )
    virtues = (CONTRACTS / "docs" / "backend" / "evaluation" / "VIRTUE_SCORING_RUBRIC.md").read_text(
        encoding="utf-8"
    )
    for dim in ("Fast", "Isolated", "Repeatable", "Self-Verifying", "Timely"):
        assert dim in first, dim
    for dim in ("Working", "Unique", "Simple", "Clear", "Easy", "Developed", "Brief"):
        assert dim in virtues, dim


class TestFastThreshold:
    """A team can make Fast blocking by declaring the threshold they calibrated.

    The threshold is a flag rather than an eval_criteria.yaml field on purpose:
    it is repo-wide policy, and eval_criteria.yaml is per-feature. Putting it
    there would have meant one feature's file silently deciding the gate for the
    whole repo, and a closed-schema edit for a field nothing else reads.
    """

    def test_under_threshold_passes(self, tmp_path):
        _junit(tmp_path, [("t1", 0.01, True), ("t2", 0.05, True)])
        v = _by_dimension(collect_evidence(tmp_path, fast_max_seconds=0.2))["Fast"]
        assert v.outcome is Outcome.PASS, v.detail

    def test_over_threshold_fails_and_names_the_test(self, tmp_path):
        _junit(tmp_path, [("quick", 0.01, True), ("crawler", 1.4, True)])
        v = _by_dimension(collect_evidence(tmp_path, fast_max_seconds=0.2))["Fast"]
        assert v.outcome is Outcome.FAIL
        assert "crawler" in v.detail, v.detail

    def test_threshold_without_durations_is_still_inconclusive(self, tmp_path):
        """A declared threshold does not conjure evidence."""
        v = _by_dimension(collect_evidence(tmp_path, fast_max_seconds=0.2))["Fast"]
        assert v.outcome is Outcome.INCONCLUSIVE

    def test_no_threshold_keeps_the_observation_advisory(self, tmp_path):
        _junit(tmp_path, [("t1", 5.0, True)])
        v = _by_dimension(collect_evidence(tmp_path))["Fast"]
        assert v.outcome is Outcome.INCONCLUSIVE


class TestMalformedAxeIsNotAPass:
    """A parseable file is not the same as an evidence file.

    `{}`, `[]` and `{"violations": "oops"}` all previously read as "no
    violations found" and reported PASS — an artifact carrying no evidence
    producing the same verdict as a clean scan. The contract calls that out
    directly: insufficient or out-of-scope evidence is never a pass.
    """

    def _write(self, tmp_path: Path, payload) -> None:
        import json

        (tmp_path / "axe.json").write_text(json.dumps(payload), encoding="utf-8")

    @pytest.mark.parametrize(
        "payload, why",
        [
            ({}, "no violations key at all"),
            ([], "empty array carries no result objects"),
            ({"violations": "oops"}, "violations is not a list"),
            ({"violations": {"a": 1}}, "violations is a mapping, not a list"),
            ([{}], "result object has no violations key"),
            (["not-a-result"], "array of non-objects"),
            (None, "null document"),
            (42, "scalar document"),
        ],
    )
    def test_unsupported_shapes_do_not_pass(self, tmp_path, payload, why):
        self._write(tmp_path, payload)
        v = _by_dimension(collect_evidence(tmp_path))["Accessibility"]
        assert v.outcome is not Outcome.PASS, f"{why}: {v.detail}"
        assert v.outcome is Outcome.ERROR, f"{why}: got {v.outcome}"
        assert "shape" in v.detail.lower(), v.detail

    def test_only_a_real_empty_result_passes(self, tmp_path):
        """The one shape that legitimately means 'scanned, found nothing'."""
        self._write(tmp_path, {"violations": []})
        v = _by_dimension(collect_evidence(tmp_path))["Accessibility"]
        assert v.outcome is Outcome.PASS, v.detail

    def test_array_of_valid_results_passes(self, tmp_path):
        self._write(tmp_path, [{"violations": []}, {"violations": []}])
        v = _by_dimension(collect_evidence(tmp_path))["Accessibility"]
        assert v.outcome is Outcome.PASS, v.detail

    def test_one_malformed_file_among_valid_ones_is_not_masked(self, tmp_path):
        import json

        (tmp_path / "axe.json").write_text(json.dumps({"violations": []}), encoding="utf-8")
        (tmp_path / "axe-2.json").write_text(json.dumps({"nope": 1}), encoding="utf-8")
        v = _by_dimension(collect_evidence(tmp_path))["Accessibility"]
        assert v.outcome is Outcome.ERROR, v.detail

    def test_malformed_axe_fails_the_run(self, tmp_path):
        self._write(tmp_path, {})
        exit_code, _ = summarize(collect_evidence(tmp_path))
        assert exit_code == 1

    def test_the_file_name_is_named(self, tmp_path):
        """A reader has to know which artifact to go and look at."""
        self._write(tmp_path, {})
        v = _by_dimension(collect_evidence(tmp_path))["Accessibility"]
        assert "axe.json" in v.detail, v.detail


class TestDimensionsApplyByProjectType:
    """Report the dimensions that apply to this project, and no others.

    `cli/validate.py` already routes by `marker.options.type` — data features
    skip the prediction check entirely per ADR-0001, which says the 7 Virtues
    rubric "was written for application code" and the FIRST rubric "scores
    unit-test design; data features are verified by schema tests, singular
    tests, and query predicates — a different surface with its own contract".

    Evidence shipped type-blind, so a dbt project was told it had eleven
    unmeasured gaps that an accepted ADR says are not gaps. Reporting a
    dimension as INCONCLUSIVE asserts it *should* be measured; for a dimension
    that does not apply, that is a false claim in the quieter direction.
    """

    def _dims(self, tmp_path: Path, project_type=None) -> set:
        _junit(tmp_path, [("t1", 0.01, True)])
        return {v.dimension for v in collect_evidence(tmp_path, project_type=project_type)}

    def test_unknown_type_reports_everything(self, tmp_path):
        """Hiding a dimension because the type is unreadable would be the wrong
        direction to fail: silence reads as a pass."""
        assert self._dims(tmp_path) == set(DIMENSIONS)

    @pytest.mark.parametrize("project_type", ["api", "cli"])
    def test_backend_has_no_accessibility_dimension(self, tmp_path, project_type):
        """A backend project has no axe report and never will; reporting it as
        an unmeasured gap is noise, not honesty."""
        assert "Accessibility" not in self._dims(tmp_path, project_type)

    @pytest.mark.parametrize("project_type", ["ui-react", "ui-angular", "ui-nextjs"])
    def test_ui_keeps_accessibility(self, tmp_path, project_type):
        assert "Accessibility" in self._dims(tmp_path, project_type)

    @pytest.mark.parametrize("project_type", ["api", "cli", "ui-react"])
    def test_non_data_keeps_the_full_rubric(self, tmp_path, project_type):
        dims = self._dims(tmp_path, project_type)
        for d in (*FIRST_DIMENSIONS, *VIRTUE_DIMENSIONS):
            assert d in dims, d

    def test_data_drops_first_and_the_other_virtues(self, tmp_path):
        """ADR-0001: those rubrics do not describe a data feature's surface."""
        dims = self._dims(tmp_path, "data")
        for d in ("Fast", "Isolated", "Repeatable", "Self-Verifying", "Timely",
                  "Unique", "Simple", "Clear", "Easy", "Developed", "Brief"):
            assert d not in dims, f"{d} should not be reported for a data project"

    def test_data_keeps_working(self, tmp_path):
        """ADR-0001 replaced the prediction with deterministic CI outcomes —
        schema tests, singular tests, query predicates. Whether those passed is
        exactly what Working reports."""
        assert "Working" in self._dims(tmp_path, "data")

    def test_data_still_fails_on_a_failing_test_run(self, tmp_path):
        _junit(tmp_path, [("t1", 0.01, False)])
        verdicts = collect_evidence(tmp_path, project_type="data")
        exit_code, _ = summarize(verdicts)
        assert exit_code == 1

    def test_data_with_no_evidence_still_fails_empty_analysis(self, tmp_path):
        exit_code, summary = summarize(collect_evidence(tmp_path, project_type="data"))
        assert exit_code == 1
        assert "analysed nothing" in summary.lower()

    def test_narrowing_cannot_manufacture_a_pass(self, tmp_path):
        """The filter removes dimensions that do not apply — it must never turn
        a FAIL or an unmeasured run into a green one."""
        _axe(tmp_path, ["critical"])
        verdicts = collect_evidence(tmp_path, project_type="ui-react")
        assert summarize(verdicts)[0] == 1


def _junit_statuses(
    tmp_path: Path,
    cases: list[tuple[str, str]],
    *,
    skipped_attribute: bool = True,
    skipped_elements: bool = True,
    name: str = "junit.xml",
) -> Path:
    """cases = [(test name, "pass" | "fail" | "error" | "skip")]"""
    children = {
        "pass": "",
        "fail": '<failure message="boom">trace</failure>',
        "error": '<error message="broke">trace</error>',
        "skip": '<skipped message="not today"/>' if skipped_elements else "",
    }
    count = {status: sum(1 for _, s in cases if s == status) for status in children}
    body = "".join(
        f'<testcase classname="suite" name="{n}" time="0.01">{children[s]}</testcase>'
        for n, s in cases
    )
    skipped = f' skipped="{count["skip"]}"' if skipped_attribute else ""
    path = tmp_path / name
    path.write_text(
        f'<?xml version="1.0"?><testsuites><testsuite name="suite" tests="{len(cases)}" '
        f'failures="{count["fail"]}" errors="{count["error"]}"{skipped}>{body}'
        "</testsuite></testsuites>",
        encoding="utf-8",
    )
    return path


class TestSkippedTestsAreNotAPass:
    """A skipped test did not run, so it is unmeasured. Counting it as passed
    lets a red run turn green by skipping the tests that fail."""

    def test_a_skipped_test_makes_working_inconclusive(self, tmp_path):
        _junit_statuses(tmp_path, [("a", "pass"), ("b", "skip"), ("c", "skip"), ("d", "skip")])
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert v.outcome is Outcome.INCONCLUSIVE, v.detail

    def test_the_detail_gives_the_counts_and_names_skipped_tests(self, tmp_path):
        _junit_statuses(tmp_path, [("a", "pass"), ("b", "skip"), ("c", "skip"), ("d", "skip")])
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert "3 of 4 tests skipped" in v.detail, v.detail
        assert "1 passed" in v.detail, v.detail
        assert "b" in v.detail and "c" in v.detail and "d" in v.detail, v.detail

    def test_only_the_first_few_skipped_tests_are_named(self, tmp_path):
        cases = [("ran", "pass")] + [(f"skip{i}", "skip") for i in range(8)]
        _junit_statuses(tmp_path, cases)
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert "skip0" in v.detail and "skip2" in v.detail, v.detail
        assert "skip3" not in v.detail, v.detail
        assert "5 more" in v.detail, v.detail

    def test_every_test_skipped_is_inconclusive(self, tmp_path):
        _junit_statuses(tmp_path, [("a", "skip"), ("b", "skip")])
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert v.outcome is Outcome.INCONCLUSIVE, v.detail
        assert "every" in v.detail.lower(), v.detail

    def test_skipped_tests_with_nothing_else_measured_fail_the_run(self, tmp_path):
        _junit_statuses(tmp_path, [("a", "pass"), ("b", "skip")])
        exit_code, _ = summarize(collect_evidence(tmp_path))
        assert exit_code == 1

    @pytest.mark.parametrize("status", ["fail", "error"])
    def test_a_failure_or_error_takes_precedence(self, tmp_path, status):
        _junit_statuses(tmp_path, [("a", "pass"), ("b", "skip"), ("c", status)])
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert v.outcome is Outcome.FAIL, v.detail
        assert "1 skipped" in v.detail, v.detail

    def test_skipped_elements_are_counted_without_the_suite_attribute(self, tmp_path):
        """Some reporters write `<skipped>` in the test case and no suite count."""
        _junit_statuses(tmp_path, [("a", "pass"), ("b", "skip")], skipped_attribute=False)
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert v.outcome is Outcome.INCONCLUSIVE, v.detail
        assert "1 of 2 tests skipped" in v.detail, v.detail

    def test_the_suite_attribute_is_counted_without_skipped_elements(self, tmp_path):
        _junit_statuses(tmp_path, [("a", "pass"), ("b", "skip")], skipped_elements=False)
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert v.outcome is Outcome.INCONCLUSIVE, v.detail
        assert "1 of 2 tests skipped" in v.detail, v.detail

    def test_skips_are_summed_across_report_files(self, tmp_path):
        _junit_statuses(tmp_path, [("a", "pass"), ("b", "skip")], name="junit-one.xml")
        _junit_statuses(tmp_path, [("c", "skip"), ("d", "pass")], name="junit-two.xml")
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert "2 of 4 tests skipped" in v.detail, v.detail

    def test_a_malformed_skipped_count_is_an_error(self, tmp_path):
        (tmp_path / "junit.xml").write_text(
            '<testsuite tests="1" failures="0" errors="0" skipped="lots">'
            '<testcase name="a" time="0.01"/></testsuite>',
            encoding="utf-8",
        )
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert v.outcome is Outcome.ERROR, v.detail

    def test_a_report_with_no_skips_is_unchanged(self, tmp_path):
        _junit_statuses(tmp_path, [("a", "pass"), ("b", "pass")])
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert (v.outcome, v.detail) == (Outcome.PASS, "2 tests passed")

    def test_a_skipped_test_has_no_duration(self, tmp_path):
        """A test that did not run was not fast."""
        _junit_statuses(tmp_path, [("a", "skip"), ("b", "skip")])
        v = _by_dimension(collect_evidence(tmp_path, fast_max_seconds=0.2))["Fast"]
        assert v.outcome is Outcome.INCONCLUSIVE, v.detail

    def test_fast_counts_only_the_tests_that_ran(self, tmp_path):
        _junit_statuses(tmp_path, [("a", "pass"), ("b", "skip")])
        v = _by_dimension(collect_evidence(tmp_path, fast_max_seconds=0.2))["Fast"]
        assert v.outcome is Outcome.PASS, v.detail
        assert "all 1 tests" in v.detail, v.detail


class TestSkippedTestsBlockTheRun:
    """The evidence contract: missing execution never becomes a pass through
    aggregation. Another dimension passing does not make up for tests that a
    report says did not run."""

    def test_a_passing_dimension_does_not_outvote_skipped_tests(self, tmp_path):
        _junit_statuses(tmp_path, [("a", "pass"), ("b", "skip")])
        verdicts = collect_evidence(tmp_path, fast_max_seconds=0.2)
        assert _by_dimension(verdicts)["Fast"].outcome is Outcome.PASS
        exit_code, summary = summarize(verdicts)
        assert exit_code == 1
        assert "did not run" in summary, summary

    def test_a_clean_accessibility_scan_does_not_outvote_skipped_tests(self, tmp_path):
        _junit_statuses(tmp_path, [("a", "pass"), ("b", "skip")])
        _axe(tmp_path, [])
        exit_code, _ = summarize(collect_evidence(tmp_path))
        assert exit_code == 1

    def test_a_failure_is_reported_ahead_of_skipped_tests(self, tmp_path):
        _junit_statuses(tmp_path, [("a", "fail"), ("b", "skip")])
        exit_code, summary = summarize(collect_evidence(tmp_path))
        assert exit_code == 1
        assert "failed" in summary, summary

    def test_a_dimension_with_no_report_still_does_not_block(self, tmp_path):
        """Partial coverage stays possible: a missing report is not a skipped test."""
        _axe(tmp_path, [])
        exit_code, _ = summarize(collect_evidence(tmp_path))
        assert exit_code == 0


class TestSkippedTestReviewCases:
    def test_every_test_skipped_names_the_tests(self, tmp_path):
        _junit_statuses(tmp_path, [("first", "skip"), ("second", "skip")])
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert "first" in v.detail and "second" in v.detail, v.detail

    def test_skips_block_when_the_report_omits_the_test_count(self, tmp_path):
        """A report with no `tests` count and a skipped test is not an empty report."""
        (tmp_path / "junit.xml").write_text(
            '<testsuite skipped="1"><testcase name="a" time="0.01">'
            "<skipped/></testcase></testsuite>",
            encoding="utf-8",
        )
        _axe(tmp_path, [])
        verdicts = collect_evidence(tmp_path)
        assert _by_dimension(verdicts)["Working"].outcome is Outcome.INCONCLUSIVE
        exit_code, _ = summarize(verdicts)
        assert exit_code == 1

    def test_an_empty_report_without_skips_still_does_not_block(self, tmp_path):
        _junit(tmp_path, [])
        _axe(tmp_path, [])
        exit_code, _ = summarize(collect_evidence(tmp_path))
        assert exit_code == 0

    def test_fast_is_not_judged_when_skipped_tests_cannot_be_identified(self, tmp_path):
        """With only a suite count, any duration could belong to a skipped test."""
        _junit_statuses(tmp_path, [("a", "pass"), ("b", "skip")], skipped_elements=False)
        v = _by_dimension(collect_evidence(tmp_path, fast_max_seconds=0.2))["Fast"]
        assert v.outcome is Outcome.INCONCLUSIVE, v.detail
        assert "skipped" in v.detail, v.detail

    def test_fast_still_fails_a_slow_test_when_skips_cannot_be_identified(self, tmp_path):
        """A skipped test cannot make a slow one fast."""
        (tmp_path / "junit.xml").write_text(
            '<testsuite tests="2" failures="0" errors="0" skipped="1">'
            '<testcase name="slow" time="3.0"/><testcase name="b" time="0.0"/></testsuite>',
            encoding="utf-8",
        )
        v = _by_dimension(collect_evidence(tmp_path, fast_max_seconds=0.2))["Fast"]
        assert v.outcome is Outcome.FAIL, v.detail


def test_fast_sees_an_unmarked_skip_that_another_suite_would_cancel(tmp_path):
    (tmp_path / "junit.xml").write_text(
        '<testsuites><testsuite name="a" tests="1" skipped="1">'
        '<testcase name="unmarked" time="0.01"/></testsuite>'
        '<testsuite name="b" tests="2"><testcase name="marked" time="0.0">'
        '<skipped/></testcase><testcase name="ran" time="0.01"/></testsuite></testsuites>',
        encoding="utf-8",
    )
    verdicts = _by_dimension(collect_evidence(tmp_path, fast_max_seconds=0.2))
    assert verdicts["Fast"].outcome is Outcome.INCONCLUSIVE, verdicts["Fast"].detail
    assert "2 of 3 tests skipped" in verdicts["Working"].detail, verdicts["Working"].detail


class TestNestedSuites:
    """A suite's skipped count covers the suites nested in it."""

    NESTED = (
        '<testsuite name="outer" tests="2" failures="0" errors="0" skipped="1">'
        '<testsuite name="inner" tests="2" skipped="1">'
        '<testcase name="skipped_one" time="0.0"><skipped/></testcase>'
        '<testcase name="ran" time="0.01"/></testsuite></testsuite>'
    )

    def test_a_nested_skip_is_counted_once(self, tmp_path):
        (tmp_path / "junit.xml").write_text(self.NESTED, encoding="utf-8")
        v = _by_dimension(collect_evidence(tmp_path))["Working"]
        assert "1 of 2 tests skipped, 1 passed" in v.detail, v.detail

    def test_a_nested_marked_skip_is_not_unidentified(self, tmp_path):
        (tmp_path / "junit.xml").write_text(self.NESTED, encoding="utf-8")
        v = _by_dimension(collect_evidence(tmp_path, fast_max_seconds=0.2))["Fast"]
        assert v.outcome is Outcome.PASS, v.detail

    def test_a_parent_count_above_its_nested_suites_is_unidentified(self, tmp_path):
        (tmp_path / "junit.xml").write_text(
            self.NESTED.replace('tests="2" failures="0" errors="0" skipped="1"',
                                'tests="2" failures="0" errors="0" skipped="2"'),
            encoding="utf-8",
        )
        v = _by_dimension(collect_evidence(tmp_path, fast_max_seconds=0.2))["Fast"]
        assert v.outcome is Outcome.INCONCLUSIVE, v.detail


def test_suites_nested_too_deeply_are_an_error_not_a_crash(tmp_path):
    depth = 20000
    (tmp_path / "junit.xml").write_text(
        '<testsuite tests="1">' * depth + '<testcase name="a" time="0.01"/>' + "</testsuite>" * depth,
        encoding="utf-8",
    )
    v = _by_dimension(collect_evidence(tmp_path))["Working"]
    assert v.outcome is Outcome.ERROR, v.detail
    assert "nested" in v.detail, v.detail
