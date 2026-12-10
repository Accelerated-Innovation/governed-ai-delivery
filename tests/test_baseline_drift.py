"""A feature's definition compared with its baseline, by identifier (B3, #309).

The comparer is pure: every test hands it bytes. It reads no file and no Git.
"""

import pytest

from cli import baseline_drift as drift
from cli import paths, verification_run

EXAMPLE = paths.GOVERNANCE_DIR / "examples" / "evidence-report"
FEATURE = "07_invoice_approval"

DEFINITION = b"""Feature: Invoice approval

  Background:
    Given an approver is signed in

  @scenario:approve
  Scenario: An approver approves an invoice
    Given 100 invoices
    When the approver approves one
    Then it is approved

  Scenario: An approver rejects an invoice
    Given 100 invoices
    When the approver rejects one
    Then it is rejected
"""
CRITERIA = b"""llm_evaluation:
  criteria:
    - name: answer_relevancy
      threshold: 0.8
    - name: faithfulness
      threshold: 0.9
"""
APPROVE = f"{FEATURE}#scenario:approve"
REJECT = f"{FEATURE}#scenario:an-approver-rejects-an-invoice"
RELEVANCY = f"{FEATURE}#evaluation:answer_relevancy"
FAITHFULNESS = f"{FEATURE}#evaluation:faithfulness"


def _files(definition=DEFINITION, criteria=CRITERIA, **more):
    return drift.Files(definition, criteria, **more)


def _compare(tree, baseline=None, version=2):
    return drift.compare(FEATURE, tree, baseline or _files(), version)


def _found(differences):
    return sorted((d.code, d.requirement_id) for d in differences)


class TestCompare:
    def test_identical_files_do_not_differ(self):
        assert _compare(_files()) == ()

    def test_the_bundled_example_equals_itself(self):
        files = drift.Files(
            (EXAMPLE / "acceptance.feature").read_bytes(),
            (EXAMPLE / "eval_criteria.yaml").read_bytes(),
        )
        assert drift.compare("example", files, files, 2) == ()

    def test_a_new_scenario_is_added(self):
        more = DEFINITION + b"\n  Scenario: A late approval\n    Given a late invoice\n"
        differences = _compare(_files(more))
        assert _found(differences) == [("added", f"{FEATURE}#scenario:a-late-approval")]
        assert differences[0].kind == "test" and differences[0].feature == FEATURE

    def test_an_edited_step_revises_that_scenario_only(self):
        edited = DEFINITION.replace(b"When the approver approves one", b"When they approve two")
        assert _found(_compare(_files(edited))) == [("revised", APPROVE)]

    def test_a_deleted_scenario_is_removed(self):
        cut = DEFINITION[: DEFINITION.index(b"  Scenario: An approver rejects")]
        assert _found(_compare(_files(cut))) == [("removed", REJECT)]

    def test_a_renamed_untagged_scenario_is_one_removed_and_one_added(self):
        renamed = DEFINITION.replace(b"An approver rejects an invoice", b"An approver declines")
        assert _found(_compare(_files(renamed))) == [
            ("added", f"{FEATURE}#scenario:an-approver-declines"),
            ("removed", REJECT),
        ]

    def test_a_changed_background_revises_every_scenario_under_version_2(self):
        edited = DEFINITION.replace(b"an approver is signed in", b"two approvers are signed in")
        assert _found(_compare(_files(edited))) == [("revised", REJECT), ("revised", APPROVE)]

    def test_under_version_1_a_changed_background_is_not_in_the_digest(self):
        edited = DEFINITION.replace(b"an approver is signed in", b"two approvers are signed in")
        assert _compare(_files(edited), version=1) == ()

    def test_a_new_criterion_is_added_and_the_file_change_revises_the_others(self):
        """A criterion's revision digest is the digest of its whole file, as the graph holds it."""
        more = CRITERIA + b"    - name: toxicity\n      threshold: 0.1\n"
        assert _found(_compare(_files(criteria=more))) == [
            ("added", f"{FEATURE}#evaluation:toxicity"),
            ("revised", RELEVANCY),
            ("revised", FAITHFULNESS),
        ]

    def test_a_changed_threshold_revises_the_criteria(self):
        edited = CRITERIA.replace(b"0.8", b"0.5")
        differences = _compare(_files(criteria=edited))
        assert _found(differences) == [("revised", RELEVANCY), ("revised", FAITHFULNESS)]
        assert {d.kind for d in differences} == {"evaluation"}

    def test_a_removed_criteria_file_removes_its_criteria(self):
        assert _found(_compare(_files(criteria=None))) == [
            ("removed", RELEVANCY),
            ("removed", FAITHFULNESS),
        ]

    def test_a_feature_the_baseline_does_not_hold_is_all_added(self):
        differences = _compare(_files(), drift.Files(None, None))
        assert _found(differences) == [
            ("added", RELEVANCY),
            ("added", FAITHFULNESS),
            ("added", REJECT),
            ("added", APPROVE),
        ]

    def test_a_feature_the_tree_no_longer_holds_is_all_removed(self):
        differences = _compare(drift.Files(None, None))
        assert {d.code for d in differences} == {"removed"} and len(differences) == 4

    @pytest.mark.parametrize(
        "definition",
        [
            b"not gherkin",
            b"Feature: a\nFeature: b\n",
            b"\xff\xfe",
            b"Feature: x\n  @scenario:Bad_Slug\n  Scenario: s\n",
        ],
    )
    def test_a_tree_definition_that_cannot_be_identified_is_unreadable(self, definition):
        differences = _compare(_files(definition))
        assert _found(differences) == [("unreadable", None)]

    def test_a_baseline_definition_that_cannot_be_identified_says_so(self):
        differences = _compare(_files(), _files(b"not gherkin"))
        assert _found(differences) == [("baseline-unreadable", None)]

    def test_criteria_that_cannot_be_read_are_unreadable(self):
        assert _found(_compare(_files(criteria=b"- [unclosed"))) == [("unreadable", None)]

    def test_a_file_the_caller_could_not_read_is_unreadable(self):
        assert _found(_compare(drift.Files(None, None, unreadable=True))) == [("unreadable", None)]
        assert _found(_compare(_files(), drift.Files(None, None, unreadable=True))) == [
            ("baseline-unreadable", None)
        ]

    def test_differences_are_in_a_fixed_order(self):
        edited = DEFINITION.replace(b"When the approver approves one", b"When they approve two")
        edited += b"\n  Scenario: A late approval\n    Given a late invoice\n"
        codes = [d.code for d in _compare(_files(edited, criteria=None))]
        assert codes == ["added", "revised", "removed", "removed"]

    def test_no_difference_holds_step_text_or_a_title(self):
        edited = DEFINITION.replace(b"When the approver approves one", b"When SECRET STEP TEXT")
        for difference in _compare(_files(edited)):
            assert "SECRET" not in repr(difference)

    def test_a_version_the_contract_does_not_have_is_a_value_error(self):
        with pytest.raises(ValueError):
            _compare(_files(), version=3)


class TestIndex:
    def test_it_is_the_index_the_verification_run_compares_with(self):
        assert drift.index(FEATURE, DEFINITION, CRITERIA, 2) == verification_run.baseline_of(
            FEATURE, DEFINITION, CRITERIA, 2
        )
        assert verification_run.baseline_of(FEATURE, b"not gherkin", None) is None

    def test_each_identifier_maps_to_its_kind_and_digest(self):
        held = drift.index(FEATURE, DEFINITION, CRITERIA, 2)
        assert set(held) == {APPROVE, REJECT, RELEVANCY, FAITHFULNESS}
        assert held[APPROVE][0] == "test" and held[RELEVANCY][0] == "evaluation"
        assert all(len(digest) == 64 for _, digest in held.values())


class TestAssess:
    def _assessment(self):
        edited = DEFINITION.replace(b"When the approver approves one", b"When they approve two")
        return drift.assess(
            {
                "b_same": (_files(), _files()),
                "a_edited": (_files(edited), _files()),
                "c_new": (_files(criteria=None), drift.Files(None, None)),
            },
            2,
        )

    def test_every_feature_is_compared_and_the_drifted_ones_are_named(self):
        assessment = self._assessment()
        assert assessment.features == ("a_edited", "b_same", "c_new")
        assert assessment.drifted == ("a_edited", "c_new")
        assert assessment.equal is False and assessment.digest_version == 2

    def test_features_that_equal_their_baseline_are_equal(self):
        assessment = drift.assess({"one": (_files(), _files())}, 2)
        assert assessment.equal is True and assessment.differences == ()

    def test_nothing_to_compare_is_equal(self):
        assert drift.assess({}, 2).equal is True

    def test_of_names_one_features_differences(self):
        assessment = self._assessment()
        assert [d.code for d in assessment.of("a_edited")] == ["revised"]
        assert assessment.of("b_same") == ()


class TestRender:
    def test_drift_names_each_identifier_and_what_a_person_does_next(self):
        edited = DEFINITION.replace(b"When the approver approves one", b"When they approve two")
        assessment = drift.assess(
            {FEATURE: (_files(edited), _files()), "same": (_files(), _files())}, 2
        )
        text = drift.render(assessment, "baseline/2026-12-01", "a" * 40)
        assert "baseline/2026-12-01" in text and "aaaaaaaaaaaa" in text and "a" * 13 not in text
        assert "2 feature(s) compared, 1 differs" in text
        assert f"revised  {APPROVE}" in text
        assert "new baseline" in text and "they approve" not in text
        assert "revision digest contract version 2" in text

    def test_equal_says_so_in_one_line(self):
        text = drift.render(drift.assess({"one": (_files(), _files())}, 2), "baseline/1", "b" * 40)
        assert text.splitlines() == [
            "Baseline baseline/1 (commit bbbbbbbbbbbb): 1 feature(s) compared, none differs."
        ]

    def test_an_unreadable_feature_is_named_without_an_identifier(self):
        assessment = drift.assess({FEATURE: (_files(b"not gherkin"), _files())}, 2)
        text = drift.render(assessment, "baseline/1", "c" * 40)
        assert f"  {FEATURE}: unreadable" in text

    def test_a_long_list_is_cut_and_counted(self):
        many = b"Feature: many\n" + b"".join(
            f"\n  Scenario: number {n}\n    Given step {n}\n".encode() for n in range(60)
        )
        assessment = drift.assess({"many": (drift.Files(many, None), drift.Files(None, None))}, 2)
        text = drift.render(assessment, "baseline/1", "d" * 40)
        assert "60 added" in text and "and 10 more" in text
        assert text.count("many#scenario:") == 50


def test_the_codes_are_a_closed_set():
    assert drift.CODES == ("added", "revised", "removed", "unreadable", "baseline-unreadable")
