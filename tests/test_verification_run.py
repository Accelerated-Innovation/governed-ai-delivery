"""`govkit verification-run build`: the run for the Product Definition Graph, offline.

A verification run tells the graph what one build's tests and evaluations
found. The graph refuses a whole run when one result names a requirement its
baseline does not hold at that revision, so these tests are mostly about what
is left out, and that the rest is still sent.
"""

import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from cli import (
    agent_runs,
    baseline_drift,
    criterion_identity,
    evidence_record,
    paths,
    scenario_identity,
    tree_identity,
)
from cli import verification_run as vr
from cli.schema_validation import validate_document

EXAMPLE = paths.GOVERNANCE_DIR / "examples" / "evidence-report"
BUNDLED = paths.GOVERNANCE_DIR / "examples" / "verification-run"
FEATURE = "07_invoice_approval"
TAG = "baseline-1"
BY_AMOUNT = f"{FEATURE}#scenario:approval-routing-by-amount"
ABSENT = f"{FEATURE}#scenario:approval-routing-when-manager-absent"
P95 = f"{FEATURE}#scenario:routing-completes-within-200-ms-at-p95"
REJECTED = f"{FEATURE}#scenario:a-rejected-invoice-returns-to-its-author"
FAITHFUL = f"{FEATURE}#evaluation:routing-explanation-faithfulness"
LATENCY = f"{FEATURE}#evaluation:routing-p95-latency"
SENT = {
    BY_AMOUNT: ("test", "passed"),
    ABSENT: ("test", "skipped"),
    P95: ("test", "failed"),
    FAITHFUL: ("evaluation", "passed"),
    LATENCY: ("evaluation", "failed"),
}
FACTS = dict(
    run_reference="github:1234567890-1",
    repository="acme/invoices",
    baseline_tag=TAG,
    build_reference="https://ci.example.invalid/runs/1234567890",
    artifact_reference="https://ci.example.invalid/runs/1234567890/artifacts/1",
)


def _git(repo: Path, *args: str) -> str:
    inherited = {k: v for k, v in os.environ.items() if k not in tree_identity._LOCATION_VARIABLES}
    environment = dict(
        inherited,
        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
    )  # fmt: skip
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
        env=environment,
    ).stdout.strip()  # fmt: skip


def _commit(repo: Path, message: str = "change") -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)


def _results(repo: Path) -> None:
    """The result files of a test run, and the record written straight after it."""
    shutil.copy(EXAMPLE / "evaluation-run.json", repo / "govkit-eval-results.json")
    shutil.copy(EXAMPLE / "test-run.xml", repo / "junit.xml")
    evidence_record.write_record(repo)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A committed feature, tagged as the baseline. No results yet."""
    root = tmp_path / "repo"
    directory = root / "features" / FEATURE
    directory.mkdir(parents=True)
    shutil.copy(EXAMPLE / "acceptance.feature", directory)
    shutil.copy(EXAMPLE / "eval_criteria.yaml", directory)
    (root / ".gitignore").write_text(
        "junit.xml\ngovkit-eval-results.json\ngovkit-evidence-record.json\n", encoding="utf-8"
    )
    _git(root, "init", "-q", "-b", "main")
    _commit(root, "project")
    _git(root, "tag", TAG)
    return root


def _build(repo: Path, **facts) -> dict:
    return vr.build(repo, vr.check_facts(**{**FACTS, **facts}))


def _reasons(document: dict) -> dict:
    return {(e["requirement_id"] or e["feature"]): e["reason"] for e in document["left_out"]}


def _edit(repo: Path, name: str, old: str, new: str) -> None:
    path = repo / "features" / FEATURE / name
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


class TestRequest:
    def test_results_at_the_baseline_revision_are_sent(self, repo):
        _results(repo)
        document = _build(repo)
        request = document["request"]
        assert {r["requirement_id"]: (r["kind"], r["result"]) for r in request["results"]} == SENT
        assert vr.exit_code(document) == 0

    def test_the_run_states_the_recorded_commit_and_time(self, repo):
        _results(repo)
        record = json.loads((repo / evidence_record.NAME).read_text(encoding="utf-8"))
        request = _build(repo)["request"]
        assert request["build"] == {
            "commit": _git(repo, "rev-parse", "HEAD"),
            "ref": FACTS["build_reference"],
        }
        assert request["executed_at"] == record["recorded_at"]
        assert request["baseline_tag"] == TAG
        assert request["repository"] == "acme/invoices"
        assert request["run_reference"] == "github:1234567890-1"
        assert request["artifact_reference"] == FACTS["artifact_reference"]

    def test_building_twice_gives_the_same_document(self, repo):
        # The graph answers an identical re-send with the stored run and a
        # different one under the same reference with a conflict.
        _results(repo)
        assert _build(repo) == _build(repo)

    def test_the_request_holds_only_what_the_graph_accepts(self, repo):
        _results(repo)
        request = _build(repo)["request"]
        assert set(request) == {
            "run_reference", "repository", "baseline_tag", "build",
            "executed_at", "artifact_reference", "results",
            "definition", "revision_digest_contract_version",
        }  # fmt: skip
        assert {key for result in request["results"] for key in result} == {
            "requirement_id", "revision_digest", "kind", "result", "measurement",
        }  # fmt: skip
        assert [r["requirement_id"] for r in request["results"]] == sorted(SENT)

    def test_nothing_from_the_feature_text_or_the_results_is_in_the_request(self, repo):
        _results(repo)
        sent = json.dumps(_build(repo)["request"])
        for private in ("Invoice amount decides", "junit.xml", "deepeval", "govkit-eval-results"):
            assert private not in sent

    def test_the_document_validates(self, repo):
        _results(repo)
        validate_document(_build(repo), vr.SCHEMA)


class TestLeftOut:
    def test_a_requirement_with_no_result_is_left_out(self, repo):
        _results(repo)
        document = _build(repo)
        assert _reasons(document) == {
            REJECTED: vr.NO_RESULT,
            f"{FEATURE}#evaluation:refusal-safety": vr.NO_RESULT,
            f"{FEATURE}#evaluation:explanation-tone-review": vr.NO_RESULT,
        }
        assert document["summary"] == {
            "features": 1,
            "sent": 5,
            "left_out": 3,
            "reasons": {**{code: 0 for code in vr.CODES}, vr.NO_RESULT: 3},
            "scores": {"sent": 2, "left_out": 0, "reasons": {code: 0 for code in vr.SCORE_CODES}},
            "definition": {"features": 1, "requirements": 8},
            "drift": {"features": 0, "changes": {code: 0 for code in vr.DRIFT_CODES}},
        }
        assert document["features"] == [
            {"name": FEATURE, "evidence": "current", "sent": 5, "left_out": 3}
        ]

    def test_a_scenario_edited_since_the_baseline_withholds_its_feature(self, repo):
        _edit(
            repo,
            "acceptance.feature",
            "Given an invoice of <amount>",
            "Given a new invoice of <amount>",
        )
        _commit(repo)
        _results(repo)
        document = _build(repo)
        # Before #306 the one result was left out and the rest were sent.
        assert _drift(document) == {(BY_AMOUNT, "revised")}
        assert _reasons(document) == {FEATURE: vr.DEFINITION_CHANGED}
        assert document["request"] is None

    def test_a_scenario_renamed_since_the_baseline_is_one_added_and_one_removed(self, repo):
        _git(repo, "tag", "-d", TAG)
        _edit(repo, "acceptance.feature", "@scenario:approval-routing-by-amount", "@scenario:old")
        _commit(repo)
        _git(repo, "tag", TAG)
        _edit(repo, "acceptance.feature", "@scenario:old", "@scenario:approval-routing-by-amount")
        _commit(repo)
        _results(repo)
        document = _build(repo)
        assert _drift(document) == {
            (BY_AMOUNT, "added"),
            (f"{FEATURE}#scenario:old", "removed"),
        }
        assert document["request"] is None

    def test_an_edited_criteria_file_changes_every_criterion(self, repo):
        # A criterion's revision is the digest of the whole file.
        _edit(repo, "eval_criteria.yaml", "# Example criteria", "# Criteria")
        _commit(repo)
        _results(repo)
        changed = _drift(_build(repo))
        assert {(FAITHFUL, "revised"), (LATENCY, "revised")} <= changed
        assert {change for _, change in changed} == {"revised"}
        assert all("#evaluation:" in identifier for identifier, _ in changed)

    def test_a_feature_the_baseline_lacks_sends_nothing(self, repo):
        other = repo / "features" / "08_refunds"
        shutil.copytree(repo / "features" / FEATURE, other)
        shutil.rmtree(repo / "features" / FEATURE)
        _commit(repo)
        _results(repo)
        document = vr.build(repo, vr.check_facts(**FACTS))
        # The example's tests name the other feature, so nothing binds here, and
        # one feature left the baseline while another joined it.
        assert document["request"] is None
        assert {e["feature"] for e in document["drift"]} == {FEATURE, "08_refunds"}
        assert vr.exit_code(document) == 3

    def test_a_feature_absent_at_the_baseline_is_not_in_it(self, repo):
        _git(repo, "tag", "-d", TAG)
        _git(repo, "commit", "-q", "--allow-empty", "-m", "later")
        first = _git(repo, "rev-list", "--max-parents=0", "HEAD")
        _git(repo, "checkout", "-q", "--orphan", "empty")
        _git(repo, "rm", "-rq", "--cached", ".")
        _git(repo, "commit", "-q", "--allow-empty", "-m", "nothing")
        _git(repo, "tag", TAG)
        _git(repo, "checkout", "-q", "-f", "main")
        assert first
        _results(repo)
        document = _build(repo)
        assert document["request"] is None
        assert _reasons(document) == {FEATURE: vr.DEFINITION_CHANGED}
        assert {change for _, change in _drift(document)} == {"added"}

    def test_a_baseline_file_that_cannot_be_identified_leaves_the_feature_out(self, repo):
        _git(repo, "tag", "-d", TAG)
        path = repo / "features" / FEATURE / "acceptance.feature"
        good = path.read_bytes()
        path.write_bytes(
            good + b"\n  Scenario: Twin\n    Given x\n\n  Scenario: Twin\n    Given y\n"
        )
        _commit(repo, "collides")
        _git(repo, "tag", TAG)
        path.write_bytes(good)
        _commit(repo, "repaired")
        _results(repo)
        document = _build(repo)
        assert document["request"] is None
        assert set(_reasons(document).values()) == {vr.BASELINE_UNREADABLE, vr.NO_RESULT}

    def test_a_baseline_file_behind_a_link_leaves_the_feature_out(self, repo):
        _git(repo, "tag", "-d", TAG)
        path = repo / "features" / FEATURE / "acceptance.feature"
        good = path.read_bytes()
        (repo / "elsewhere.feature").write_bytes(good)
        path.unlink()
        path.symlink_to("../../elsewhere.feature")
        _commit(repo, "linked")
        _git(repo, "tag", TAG)
        path.unlink()
        path.write_bytes(good)
        _commit(repo, "repaired")
        _results(repo)
        assert vr.BASELINE_UNREADABLE in _reasons(_build(repo)).values()


def _drift(document: dict) -> set:
    return {(e["requirement_id"], e["change"]) for e in document["drift"]}


class TestDrift:
    """A feature whose definition changed since the baseline is withheld whole (#306)."""

    def test_a_definition_equal_to_the_baseline_has_no_drift_and_exits_0(self, repo):
        _results(repo)
        document = _build(repo)
        assert document["drift"] == []
        assert document["summary"]["drift"] == {
            "features": 0,
            "changes": {"added": 0, "revised": 0, "removed": 0},
        }
        assert vr.exit_code(document) == vr.EXIT_BUILT == 0

    def test_a_scenario_added_with_no_result_stops_the_build(self, repo):
        # The failure of 2026-12-09: scenarios added after the baseline had no
        # bound result, so no result named them and nothing was left out.
        path = repo / "features" / FEATURE / "acceptance.feature"
        path.write_text(
            path.read_text(encoding="utf-8").rstrip("\n")
            + "\n\n  Scenario: A later one\n    Given a later thing\n",
            encoding="utf-8",
        )
        _commit(repo)
        _results(repo)
        document = _build(repo)
        assert _drift(document) == {(f"{FEATURE}#scenario:a-later-one", "added")}
        assert document["request"] is None
        assert _reasons(document) == {FEATURE: vr.DEFINITION_CHANGED}
        assert vr.exit_code(document) == vr.EXIT_DRIFTED == 3

    def test_a_removed_scenario_stops_the_build(self, repo):
        _git(repo, "tag", "-d", TAG)
        path = repo / "features" / FEATURE / "acceptance.feature"
        good = path.read_text(encoding="utf-8")
        path.write_text(
            good.rstrip("\n") + "\n\n  Scenario: An earlier one\n    Given a thing\n",
            encoding="utf-8",
        )
        _commit(repo, "with one more")
        _git(repo, "tag", TAG)
        path.write_text(good, encoding="utf-8")
        _commit(repo, "without it")
        _results(repo)
        document = _build(repo)
        assert _drift(document) == {(f"{FEATURE}#scenario:an-earlier-one", "removed")}
        assert document["request"] is None and vr.exit_code(document) == 3

    def test_a_drifted_feature_is_withheld_and_another_is_still_built(self, repo):
        other = repo / "features" / "08_refunds"
        other.mkdir()
        (other / "acceptance.feature").write_text(
            "Feature: Refunds\n\n  Scenario: One\n    Given x\n", encoding="utf-8"
        )
        _commit(repo)
        _results(repo)
        document = _build(repo)
        # The new feature is not in the baseline; the unchanged one is still built.
        assert _drift(document) == {("08_refunds#scenario:one", "added")}
        assert _reasons(document)["08_refunds"] == vr.DEFINITION_CHANGED
        assert len(document["request"]["results"]) == 5
        assert document["summary"]["drift"]["features"] == 1
        # The status says a feature drifted even though a request was built.
        assert vr.exit_code(document) == 3

    def test_a_feature_removed_since_the_baseline_is_drift(self, repo):
        other = repo / "features" / "08_refunds"
        other.mkdir()
        (other / "acceptance.feature").write_text(
            "Feature: Refunds\n\n  Scenario: One\n    Given x\n", encoding="utf-8"
        )
        _commit(repo)
        _git(repo, "tag", "-f", TAG)
        shutil.rmtree(other)
        _commit(repo)
        _results(repo)
        document = _build(repo)
        assert _drift(document) == {("08_refunds#scenario:one", "removed")}
        assert [f["name"] for f in document["features"]] == [FEATURE]
        assert vr.exit_code(document) == 3

    def test_the_drift_holds_identifiers_and_codes_only(self, repo):
        _edit(repo, "acceptance.feature", "Given an invoice of <amount>", "Given a new invoice")
        _commit(repo)
        _results(repo)
        document = _build(repo)
        (entry,) = document["drift"]
        assert entry == {
            "feature": FEATURE,
            "requirement_id": BY_AMOUNT,
            "kind": "test",
            "change": "revised",
        }
        assert "a new invoice" not in json.dumps(document)
        validate_document(document, vr.SCHEMA)

    def test_the_account_names_the_features_and_says_what_is_needed(self, repo):
        _edit(repo, "acceptance.feature", "Given an invoice of <amount>", "Given a new invoice")
        _commit(repo)
        _results(repo)
        account = vr.render(_build(repo))
        assert "1 feature(s) changed since the baseline and send nothing" in account
        assert f"{FEATURE}: 1 revised" in account
        assert "new baseline" in account

    def test_a_document_written_before_drift_was_reported_still_validates(self, repo):
        _results(repo)
        document = _build(repo)
        del document["drift"], document["summary"]["drift"]
        del document["summary"]["reasons"][vr.DEFINITION_CHANGED]
        validate_document(document, vr.SCHEMA)
        assert vr.exit_code(document) == 0

    def test_the_changes_are_a_closed_set_the_schema_shares(self):
        schema = json.loads(
            (paths.GOVERNANCE_DIR / "schemas" / "verification-run.schema.json").read_text(
                encoding="utf-8"
            )
        )
        entry = schema["properties"]["drift"]["items"]["properties"]
        assert tuple(entry["change"]["enum"]) == vr.DRIFT_CODES == ("added", "revised", "removed")
        changes = schema["properties"]["summary"]["properties"]["drift"]["properties"]["changes"]
        assert tuple(changes["required"]) == tuple(changes["properties"]) == vr.DRIFT_CODES


class TestResultsThatDoNotCount:
    def test_without_result_files_nothing_is_sent(self, repo):
        document = _build(repo)
        assert document["request"] is None
        assert set(_reasons(document).values()) == {vr.NO_RESULT}
        assert document["features"][0]["evidence"] == "not-checked"

    def test_results_without_a_record_are_not_sent(self, repo):
        _results(repo)
        (repo / evidence_record.NAME).unlink()
        document = _build(repo)
        assert document["request"] is None
        assert _reasons(document) == {FEATURE: vr.RESULTS_NOT_CURRENT}
        assert document["features"][0]["evidence"] == "unrecorded"

    def test_results_from_another_commit_are_not_sent(self, repo):
        _results(repo)
        (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
        _commit(repo)
        document = _build(repo)
        assert _reasons(document) == {FEATURE: vr.RESULTS_NOT_CURRENT}
        assert document["features"][0]["evidence"] == "stale"

    def test_results_from_an_uncommitted_tree_are_not_sent(self, repo):
        # The run names a commit. A tree that differed from it ran other code.
        (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
        _results(repo)
        document = _build(repo)
        assert document["request"] is None
        assert _reasons(document) == {FEATURE: vr.TREE_NOT_CLEAN}

    def test_a_feature_that_cannot_be_read_is_left_out_whole(self, repo):
        path = repo / "features" / FEATURE / "acceptance.feature"
        path.write_bytes(
            path.read_bytes() + b"\n  Scenario: Twin\n    Given x\n\n  Scenario: Twin\n"
        )
        _commit(repo)
        _results(repo)
        document = _build(repo)
        assert _reasons(document) == {FEATURE: vr.FEATURE_UNREADABLE}

    def test_one_feature_left_out_does_not_stop_another(self, repo):
        other = repo / "features" / "08_refunds"
        other.mkdir()
        (other / "acceptance.feature").write_text(
            "Feature: Refunds\n\n  Scenario: Twin\n    Given x\n\n  Scenario: Twin\n    Given y\n",
            encoding="utf-8",
        )
        _commit(repo)
        _results(repo)
        document = _build(repo)
        assert _reasons(document)["08_refunds"] == vr.FEATURE_UNREADABLE
        assert len(document["request"]["results"]) == 5
        assert [f["name"] for f in document["features"]] == [FEATURE, "08_refunds"]


class TestBaseline:
    def test_a_tag_that_does_not_exist_stops_the_run(self, repo):
        _results(repo)
        with pytest.raises(vr.RunError, match="no tag named"):
            _build(repo, baseline_tag="v9")

    @pytest.mark.parametrize("name", ["main", "HEAD"])
    def test_a_branch_is_not_a_baseline(self, repo, name):
        _results(repo)
        with pytest.raises(vr.RunError, match="baseline"):
            _build(repo, baseline_tag=name)

    def test_revision_syntax_is_not_a_baseline(self, repo):
        _results(repo)
        with pytest.raises(vr.RunError, match="no tag named"):
            _build(repo, baseline_tag=TAG + "^{}")

    def test_every_feature_is_judged_against_one_reading_of_the_record(self, repo, monkeypatch):
        # A record rewritten while the run is built must not be half used.
        other = repo / "features" / "08_refunds"
        other.mkdir()
        (other / "acceptance.feature").write_text(
            "Feature: Refunds\n\n  Scenario: Refund\n    Given x\n", encoding="utf-8"
        )
        _commit(repo)
        _results(repo)
        real, readings = evidence_record.load, []

        def load(target):
            readings.append(target)
            return real(target)

        monkeypatch.setattr(evidence_record, "load", load)
        document = _build(repo)
        assert len(readings) == 1
        assert len(document["features"]) == 2 and document["request"]

    def test_an_annotated_tag_is_read(self, repo):
        _git(repo, "tag", "-a", "v1", "-m", "release")
        _results(repo)
        assert len(_build(repo, baseline_tag="v1")["request"]["results"]) == 5

    def test_outside_a_repository_the_run_stops(self, tmp_path):
        (tmp_path / "features").mkdir()
        with pytest.raises(vr.RunError, match="baseline"):
            vr.build(tmp_path, vr.check_facts(**FACTS))


class TestFacts:
    @pytest.mark.parametrize(
        "fact, value",
        [
            ("run_reference", "1234"),
            ("run_reference", "GitHub:1"),
            ("run_reference", "github:" + "1" * 129),
            ("repository", "invoices"),
            ("repository", "acme/invoices/extra"),
            ("baseline_tag", ""),
            ("build_reference", "   "),
            ("artifact_reference", "http://ci.example.invalid/1"),
            ("artifact_reference", "https://ci.example.invalid/a b"),
            ("artifact_reference", "https://" + "a" * 2048),
        ],
    )
    def test_a_fact_the_graph_would_refuse_stops_the_run(self, fact, value):
        with pytest.raises(vr.RunError):
            vr.check_facts(**{**FACTS, fact: value})

    def test_the_repository_is_lower_case_as_the_graph_registers_it(self):
        facts = vr.check_facts(**{**FACTS, "repository": "Acme/Invoices"})
        assert facts.repository == "acme/invoices"

    def test_surrounding_space_is_dropped_as_the_graph_does(self):
        facts = vr.check_facts(**{**FACTS, "build_reference": " 77 "})
        assert facts.build_reference == "77"


class TestStatedDefinition:
    """The graph refuses a run that does not state its definition (contract version 3)."""

    def test_every_requirement_of_a_reported_feature_is_stated(self, repo):
        _results(repo)
        document = _build(repo)
        request = document["request"]
        directory = repo / "features" / FEATURE
        held = baseline_drift.index(
            FEATURE,
            (directory / "acceptance.feature").read_bytes(),
            (directory / "eval_criteria.yaml").read_bytes(),
        )
        (stated,) = request["definition"]
        assert stated["feature_id"] == FEATURE
        assert {
            r["requirement_id"]: (r["kind"], r["revision_digest"]) for r in stated["requirements"]
        } == held
        # With or without a result: the example leaves some requirements without one.
        assert len(stated["requirements"]) > len(request["results"])
        assert all(set(r) == {"requirement_id", "kind", "revision_digest"}
                   for r in stated["requirements"])  # fmt: skip
        identifiers = [r["requirement_id"] for r in stated["requirements"]]
        assert identifiers == sorted(identifiers)

    def test_the_run_states_the_digest_contract_version_it_used(self, repo):
        _results(repo)
        document = _build(repo)
        assert document["request"]["revision_digest_contract_version"] == 2
        assert document["revision_digest_contract_version"] == 2

    def test_a_request_that_states_a_definition_needs_contract_version_3(self, repo):
        _results(repo)
        assert _build(repo)["contract_version"] == 3
        assert vr.CONTRACT_VERSION == 3 and vr.DEFINITION_VERSION == 3

    def test_the_account_counts_what_is_stated(self, repo):
        _results(repo)
        document = _build(repo)
        (stated,) = document["request"]["definition"]
        assert document["summary"]["definition"] == {
            "features": 1,
            "requirements": len(stated["requirements"]),
        }
        assert f"states {len(stated['requirements'])} requirement(s) of 1 feature(s)" in vr.render(
            document
        )

    def test_nothing_to_send_states_nothing(self, repo):
        document = _build(repo)
        assert document["request"] is None and document["contract_version"] == 1
        assert document["summary"]["definition"] == {"features": 0, "requirements": 0}


class TestStatedProjection:
    RECORD = {"commit": "c" * 40, "recorded_at": "2026-11-24T12:00:00Z", "clean": True}

    def _report(self, name, results, state="current"):
        return {
            "feature": {"name": name},
            "outcome": "PASS",
            "sources": [],
            "results": results,
            "provenance": {"state": state},
        }

    def _result(self, identifier, outcome="passed", kind="test"):
        return {
            "requirement_id": identifier,
            "revision_digest": "a" * 64,
            "kind": kind,
            "outcome": outcome,
        }

    def _project(self, reports, baselines):
        return vr.project(reports, baselines, vr.check_facts(**FACTS), self.RECORD)

    def test_a_requirement_without_a_result_is_stated(self):
        results = [self._result("f#a"), self._result("f#b", "missing")]
        baseline = {"f#a": ("test", "a" * 64), "f#b": ("test", "a" * 64)}
        request = self._project([self._report("f", results)], {"f": baseline})["request"]
        assert [r["requirement_id"] for r in request["results"]] == ["f#a"]
        assert request["definition"] == [
            {
                "feature_id": "f",
                "requirements": [
                    {"requirement_id": "f#a", "kind": "test", "revision_digest": "a" * 64},
                    {"requirement_id": "f#b", "kind": "test", "revision_digest": "a" * 64},
                ],
            }
        ]

    def test_only_a_feature_with_a_result_to_send_is_stated(self):
        # The graph refuses a stated feature that has no result.
        reports = [
            self._report("f", [self._result("f#a")]),
            self._report("g", [self._result("g#a")], state="stale"),
            self._report("h", [self._result("h#a", "missing")]),
        ]
        baselines = {n: {f"{n}#a": ("test", "a" * 64)} for n in "fgh"}
        request = self._project(reports, baselines)["request"]
        assert [stated["feature_id"] for stated in request["definition"]] == ["f"]

    def test_features_are_stated_in_order(self):
        reports = [self._report(n, [self._result(f"{n}#a")]) for n in ("g", "f")]
        baselines = {n: {f"{n}#a": ("test", "a" * 64)} for n in "fg"}
        request = self._project(reports, baselines)["request"]
        assert [stated["feature_id"] for stated in request["definition"]] == ["f", "g"]

    def test_a_definition_that_is_not_the_baselines_sends_nothing_for_its_feature(self):
        # The graph would refuse the whole run. `f` holds a requirement the
        # baseline lacks, with no result of its own.
        reports = [
            self._report("f", [self._result("f#a"), self._result("f#new", "missing")]),
            self._report("g", [self._result("g#a")]),
        ]
        baselines = {"f": {"f#a": ("test", "a" * 64)}, "g": {"g#a": ("test", "a" * 64)}}
        document = self._project(reports, baselines)
        assert [r["requirement_id"] for r in document["request"]["results"]] == ["g#a"]
        assert [s["feature_id"] for s in document["request"]["definition"]] == ["g"]
        assert _reasons(document) == {"f": vr.DEFINITION_CHANGED}

    def test_a_requirement_the_baseline_holds_and_the_feature_lost_sends_nothing(self):
        report = self._report("f", [self._result("f#a")])
        baseline = {"f#a": ("test", "a" * 64), "f#gone": ("test", "a" * 64)}
        document = self._project([report], {"f": baseline})
        assert document["request"] is None
        assert _reasons(document) == {"f": vr.DEFINITION_CHANGED}

    def test_more_stated_requirements_than_the_graph_accepts_stop_the_run(self):
        results = [self._result("f#a")] + [
            self._result(f"f#{n}", "missing") for n in range(vr.DEFINITION_BUDGET)
        ]
        baseline = {r["requirement_id"]: ("test", "a" * 64) for r in results}
        with pytest.raises(vr.RunError, match="at most 5000"):
            self._project([self._report("f", results)], {"f": baseline})


class TestProjection:
    def _report(self, name, results, state="current", outcome="PASS", sources=()):
        return {
            "feature": {"name": name},
            "outcome": outcome,
            "sources": list(sources),
            "results": results,
            "provenance": {"state": state},
        }

    def _result(self, identifier, outcome="passed", kind="test"):
        return {
            "requirement_id": identifier,
            "revision_digest": "a" * 64,
            "kind": kind,
            "outcome": outcome,
        }

    RECORD = {"commit": "c" * 40, "recorded_at": "2026-11-24T12:00:00Z", "clean": True}

    def test_a_requirement_of_the_other_kind_is_not_in_the_baseline(self):
        report = self._report("f", [self._result("f#x")])
        document = vr.project(
            [report], {"f": {"f#x": ("evaluation", "a" * 64)}}, vr.check_facts(**FACTS), self.RECORD
        )
        assert _reasons(document) == {"f#x": vr.NOT_IN_BASELINE}

    def test_a_pass_is_not_sent_when_a_result_file_hides_its_skips(self):
        results = [self._result("f#passed"), self._result("f#failed", "failed")]
        results.append(self._result("f#scored", kind="evaluation"))
        unmarked = [{"tool": "junit", "unidentified_skipped": 2}]
        baseline = {r["requirement_id"]: (r["kind"], "a" * 64) for r in results}
        document = vr.project(
            [self._report("f", results, outcome="INCONCLUSIVE", sources=unmarked)],
            {"f": baseline}, vr.check_facts(**FACTS), self.RECORD,
        )  # fmt: skip
        assert _reasons(document) == {"f#passed": vr.SKIPS_UNMARKED}
        assert len(document["request"]["results"]) == 2

    def test_an_error_in_stale_results_is_stale_and_not_unreadable(self):
        report = self._report("f", [self._result("f#x", "error")], "stale", "ERROR")
        document = vr.project([report], {}, vr.check_facts(**FACTS), self.RECORD)
        assert _reasons(document) == {"f": vr.RESULTS_NOT_CURRENT}

    def test_more_results_than_the_graph_accepts_stop_the_run(self):
        results = [self._result(f"f#{n}") for n in range(vr.RESULT_BUDGET + 1)]
        baseline = {r["requirement_id"]: ("test", "a" * 64) for r in results}
        with pytest.raises(vr.RunError, match="at most 5000"):
            vr.project(
                [self._report("f", results)], {"f": baseline},
                vr.check_facts(**FACTS), self.RECORD,
            )  # fmt: skip

    def test_a_requirement_named_twice_stops_the_run(self):
        reports = [self._report(n, [self._result("f#x")]) for n in ("f", "g")]
        baseline = {"f#x": ("test", "a" * 64)}
        with pytest.raises(vr.RunError, match="same requirement"):
            vr.project(
                reports, {"f": baseline, "g": baseline}, vr.check_facts(**FACTS), self.RECORD
            )

    def test_a_commit_the_graph_would_refuse_stops_the_run(self):
        # A repository with SHA-256 object names has 64-character commits.
        report = self._report("f", [self._result("f#x")])
        record = {**self.RECORD, "commit": "c" * 64}
        with pytest.raises(vr.RunError, match="commit"):
            vr.project(
                [report], {"f": {"f#x": ("test", "a" * 64)}}, vr.check_facts(**FACTS), record
            )

    def test_the_reasons_are_a_closed_set_the_schema_shares(self):
        schema = json.loads(
            (paths.GOVERNANCE_DIR / "schemas" / "verification-run.schema.json").read_text(
                encoding="utf-8"
            )
        )
        assert tuple(schema["$defs"]["reason"]["enum"]) == vr.CODES
        reasons = schema["properties"]["summary"]["properties"]["reasons"]
        assert tuple(reasons["properties"]) == vr.CODES
        # A document written before drift was reported has no count for it.
        assert tuple(reasons["required"]) == vr.CODES[:-1]
        assert vr.CODES[-1] == vr.DEFINITION_CHANGED
        states = schema["properties"]["features"]["items"]["properties"]["evidence"]["enum"]
        assert tuple(states) == evidence_record.STATES
        assert tuple(schema["$defs"]["score_reason"]["enum"]) == vr.SCORE_CODES
        scores = schema["properties"]["summary"]["properties"]["scores"]["properties"]["reasons"]
        assert tuple(scores["required"]) == tuple(scores["properties"]) == vr.SCORE_CODES
        measurement = schema["$defs"]["measurement"]["properties"]
        assert measurement["metric"]["pattern"] == f"^{vr.METRIC.pattern}$"
        # Every unit a criterion may state, less the one that needs a currency code.
        assert measurement["unit"]["enum"] == [
            unit for unit in criterion_identity.UNITS if unit != "currency"
        ]
        assert schema["properties"]["contract_version"]["enum"] == list(
            range(1, vr.CONTRACT_VERSION + 1)
        )
        request = schema["$defs"]["request"]["properties"]
        assert tuple(request["results"]["items"]["properties"]["result"]["enum"]) == vr.OUTCOMES
        assert request["results"]["maxItems"] == vr.RESULT_BUDGET
        assert request["run_reference"]["pattern"] == f"^{vr.RUN_REFERENCE.pattern}$"
        assert request["build"]["properties"]["commit"]["pattern"] == f"^{vr.COMMIT.pattern}$"


def _scores(document: dict) -> dict:
    return {
        r["requirement_id"]: r.get("measurement")
        for r in (document["request"] or {"results": []})["results"]
    }


def _not_scored(document: dict) -> dict:
    return {e["requirement_id"]: e["reason"] for e in document["scores_left_out"]}


def _evaluations(repo: Path, results: list) -> None:
    """The test results, these evaluation results, and the record written after them."""
    document = {"schema_version": 1, "kind": "govkit.evaluation-results", "results": results}
    (repo / "govkit-eval-results.json").write_text(json.dumps(document), encoding="utf-8")
    shutil.copy(EXAMPLE / "test-run.xml", repo / "junit.xml")
    evidence_record.write_record(repo)


class TestScores:
    """The graph accepts one measurement on a result, and refuses a whole run for a bad one."""

    def test_a_measured_criterion_carries_its_score(self, repo):
        _results(repo)
        document = _build(repo)
        scores = _scores(document)
        assert scores[FAITHFUL] == {
            "metric": "faithfulness", "value": 0.91, "unit": "ratio", "n": 50,
        }  # fmt: skip
        assert scores[LATENCY] == {
            "metric": "p95_latency", "value": 0.24, "unit": "seconds", "n": 100,
        }  # fmt: skip
        assert document["scores_left_out"] == []

    def test_a_failed_result_carries_its_score_too(self, repo):
        # The graph refuses a run whose outcome contradicts the target, so the
        # failing value is sent with the failure.
        _results(repo)
        sent = {r["requirement_id"]: r for r in _build(repo)["request"]["results"]}
        assert sent[LATENCY]["result"] == "failed" and sent[LATENCY]["measurement"]["value"] == 0.24

    def test_a_test_result_carries_none(self, repo):
        _results(repo)
        scores = _scores(_build(repo))
        assert scores[BY_AMOUNT] is None and scores[P95] is None and scores[ABSENT] is None

    def test_a_request_with_a_score_states_its_definition_and_needs_version_3(self, repo):
        _results(repo)
        assert _build(repo)["contract_version"] == 3

    def test_a_request_without_a_score_needs_version_3_as_well(self, repo):
        # Every request states its definition, which version 3 is the first to take.
        shutil.copy(EXAMPLE / "test-run.xml", repo / "junit.xml")
        evidence_record.write_record(repo)
        document = _build(repo)
        assert document["request"]["results"] and document["contract_version"] == 3
        assert document["summary"]["scores"]["sent"] == 0

    def test_nothing_to_send_follows_version_1(self, repo):
        assert _build(repo)["contract_version"] == 1

    def test_a_sample_size_that_was_not_stated_is_not_sent(self, repo):
        _evaluations(
            repo,
            [{"requirement_id": FAITHFUL, "value": 0.9, "unit": "ratio", "metric": "faithfulness"}],
        )
        assert _scores(_build(repo))[FAITHFUL] == {
            "metric": "faithfulness", "value": 0.9, "unit": "ratio",
        }  # fmt: skip

    @pytest.mark.parametrize("stated", [50, 50.0])
    def test_a_whole_sample_size_is_sent_as_an_integer(self, repo, stated):
        # A JSON `50.0` is an integer to the results schema and a float to Python.
        # The graph takes a strict integer.
        one = {"requirement_id": FAITHFUL, "value": 0.9, "unit": "ratio", "metric": "faithfulness"}
        _evaluations(repo, [{**one, "n": stated}])
        sent = _scores(_build(repo))[FAITHFUL]["n"]
        assert sent == 50 and type(sent) is int

    def test_a_sample_size_no_float_can_hold_does_not_stop_the_build(self, repo):
        one = {"requirement_id": FAITHFUL, "value": 0.9, "unit": "ratio", "metric": "faithfulness"}
        _evaluations(repo, [{**one, "n": 10**400}])
        assert _scores(_build(repo))[FAITHFUL]["n"] == 10**400

    @pytest.mark.parametrize("stated", [True, 2.5, 0, -3, float("inf"), "50"])
    def test_a_sample_size_the_graph_would_refuse_is_not_sent(self, stated):
        measured = {"metric": "drift", "unit": "ratio", "value": 0.5, "n": stated}
        document = self._projected([measured])
        assert document["request"]["results"][0]["measurement"] == {
            "metric": "drift", "value": 0.5, "unit": "ratio",
        }  # fmt: skip

    def test_several_measurements_for_one_criterion_send_the_outcome_only(self, repo):
        one = {"requirement_id": FAITHFUL, "unit": "ratio", "metric": "faithfulness"}
        _evaluations(repo, [{**one, "value": 0.9}, {**one, "value": 0.95}])
        document = _build(repo)
        sent = {r["requirement_id"]: r for r in document["request"]["results"]}
        assert sent[FAITHFUL]["result"] == "passed" and "measurement" not in sent[FAITHFUL]
        assert _not_scored(document) == {FAITHFUL: vr.SEVERAL_MEASUREMENTS}
        assert document["scores_left_out"][0]["feature"] == FEATURE
        assert document["summary"]["scores"] == {
            "sent": 0,
            "left_out": 1,
            "reasons": {**{code: 0 for code in vr.SCORE_CODES}, vr.SEVERAL_MEASUREMENTS: 1},
        }
        assert document["contract_version"] == 3

    def test_a_score_for_a_criterion_without_a_target_is_sent(self, repo):
        # The graph stores it and compares it with nothing.
        safety = f"{FEATURE}#evaluation:refusal-safety"
        _evaluations(
            repo,
            [{"requirement_id": safety, "value": 0.995, "unit": "ratio", "metric": "safety"}],
        )
        assert _scores(_build(repo))[safety] == {
            "metric": "safety", "value": 0.995, "unit": "ratio",
        }  # fmt: skip

    def test_a_score_with_no_metric_or_unit_sends_the_outcome_only(self, repo):
        safety = f"{FEATURE}#evaluation:refusal-safety"
        _evaluations(repo, [{"requirement_id": safety, "value": 0.995}])
        document = _build(repo)
        assert _scores(document)[safety] is None
        assert _not_scored(document) == {safety: vr.METRIC_OR_UNIT_NOT_STATED}

    def test_an_evaluation_that_produced_no_value_has_no_score_to_leave_out(self, repo):
        _evaluations(repo, [{"requirement_id": FAITHFUL, "error": "the judge timed out"}])
        document = _build(repo)
        sent = {r["requirement_id"]: r for r in document["request"]["results"]}
        assert sent[FAITHFUL]["result"] == "error" and "measurement" not in sent[FAITHFUL]
        assert document["scores_left_out"] == []

    def _projected(self, measurements, outcome="passed", kind="evaluation"):
        result = {
            "requirement_id": "f#evaluation:x",
            "revision_digest": "a" * 64,
            "kind": kind,
            "outcome": outcome,
            "measurements": measurements,
        }
        report = {
            "feature": {"name": "f"},
            "outcome": "PASS",
            "sources": [],
            "results": [result],
            "provenance": {"state": "current"},
        }
        document = vr.project(
            [report], {"f": {"f#evaluation:x": (kind, "a" * 64)}},
            vr.check_facts(**FACTS), TestProjection.RECORD,
        )  # fmt: skip
        return document

    @pytest.mark.parametrize(
        "measured, reason",
        [
            ({"metric": "Faithfulness", "unit": "ratio", "value": 0.9}, vr.METRIC_NOT_ACCEPTED),
            ({"metric": "ab", "unit": "ratio", "value": 0.9}, vr.METRIC_NOT_ACCEPTED),
            ({"metric": "p95 latency", "unit": "seconds", "value": 0.2}, vr.METRIC_NOT_ACCEPTED),
            ({"metric": "x" * 65, "unit": "ratio", "value": 0.9}, vr.METRIC_NOT_ACCEPTED),
            ({"metric": "cost", "unit": "currency", "value": 3.5}, vr.CURRENCY_NOT_STATED),
            ({"metric": "latency", "unit": "seconds", "value": -1.0}, vr.VALUE_NOT_ACCEPTED),
            ({"metric": "retries", "unit": "count", "value": 1.5}, vr.VALUE_NOT_ACCEPTED),
            ({"metric": "retries", "unit": "count", "value": -2.0}, vr.VALUE_NOT_ACCEPTED),
            ({"metric": "drift", "unit": "ratio", "value": float("inf")}, vr.VALUE_NOT_ACCEPTED),
            ({"metric": "drift", "unit": "ratio", "value": None}, vr.VALUE_NOT_ACCEPTED),
            ({"metric": None, "unit": "ratio", "value": 0.9}, vr.METRIC_OR_UNIT_NOT_STATED),
            ({"metric": "drift", "unit": None, "value": 0.9}, vr.METRIC_OR_UNIT_NOT_STATED),
        ],
    )
    def test_a_score_the_graph_would_refuse_sends_the_outcome_only(self, measured, reason):
        document = self._projected([{**measured, "n": None, "met": None, "source": "r.json"}])
        (sent,) = document["request"]["results"]
        assert sent["result"] == "passed" and "measurement" not in sent
        assert _not_scored(document) == {"f#evaluation:x": reason}

    @pytest.mark.parametrize(
        "measured",
        [
            {"metric": "drift", "unit": "ratio", "value": -0.5},
            {"metric": "gain", "unit": "percent", "value": -12.5},
            {"metric": "retries", "unit": "count", "value": 3.0},
            {"metric": "wait", "unit": "days", "value": 0.0},
        ],
    )
    def test_a_score_inside_the_graphs_bounds_is_sent(self, measured):
        document = self._projected([{**measured, "n": 7, "met": None, "source": "r.json"}])
        assert document["request"]["results"][0]["measurement"] == {**measured, "n": 7}

    @pytest.mark.parametrize("outcome", ["skipped", "error"])
    def test_an_outcome_the_graph_takes_no_measurement_with_carries_none(self, outcome):
        measured = {"metric": "drift", "unit": "ratio", "value": 0.5, "n": None}
        document = self._projected([measured], outcome=outcome)
        assert "measurement" not in document["request"]["results"][0]
        assert document["scores_left_out"] == []

    def test_no_source_path_or_comparison_travels_with_a_score(self):
        measured = {"metric": "drift", "unit": "ratio", "value": 0.5, "n": 3}
        document = self._projected([{**measured, "met": True, "source": "private/r.json"}])
        assert set(document["request"]["results"][0]["measurement"]) == {
            "metric", "value", "unit", "n",
        }  # fmt: skip
        assert "private" not in json.dumps(document)

    def test_the_account_counts_the_scores(self, repo):
        _results(repo)
        assert "2 score(s) to send; 0 sent as an outcome only." in vr.render(_build(repo))


PACK_EXAMPLES = paths.EXTENSION_PACKS_DIR / "loop-engineering" / "examples"


def _run_record(name: str = "run-record.json", **changes) -> dict:
    record = json.loads((PACK_EXAMPLES / name).read_text(encoding="utf-8"))
    record.update(changes)
    return record


class TestAgentRuns:
    """A run may carry the agent's self-reported run record (#305)."""

    def _built(self, repo, *records) -> dict:
        return vr.build(repo, vr.check_facts(**FACTS), run_records=list(records))

    def test_a_record_for_a_sent_feature_travels_with_the_run(self, repo):
        _results(repo)
        document = self._built(repo, _run_record())
        (run,) = document["request"]["agent_runs"]
        assert (run["feature_id"], run["kind"], run["stop"]) == (FEATURE, "feature", "done")
        assert [entry["state"] for entry in run["rounds"]] == ["continue", "done"]
        assert run["self_reported"] is True
        assert document["agent_runs_left_out"] == []
        assert document["summary"]["agent_runs"] == {
            "sent": 1,
            "rounds": 2,
            "left_out": 0,
            "reasons": dict.fromkeys(agent_runs.CODES, 0),
        }
        validate_document(document, vr.SCHEMA)

    def test_without_a_record_the_document_is_unchanged(self, repo):
        _results(repo)
        document = _build(repo)
        assert "agent_runs" not in document["request"]
        assert "agent_runs_left_out" not in document
        assert "agent_runs" not in document["summary"]
        assert "agent run" not in vr.render(document)

    def test_the_results_are_the_same_with_and_without_a_record(self, repo):
        _results(repo)
        plain, carried = _build(repo), self._built(repo, _run_record())
        del carried["request"]["agent_runs"]
        assert carried["request"] == plain["request"]
        assert carried["contract_version"] == plain["contract_version"] == 3

    def test_a_record_for_a_feature_that_sends_nothing_is_left_out(self, repo):
        # No result files: nothing is sent, so there is no run to carry the record.
        document = self._built(repo, _run_record())
        assert document["request"] is None
        assert document["agent_runs_left_out"] == [
            {"feature": FEATURE, "kind": "feature", "reason": agent_runs.FEATURE_NOT_SENT}
        ]
        assert vr.exit_code(document) == 1
        validate_document(document, vr.SCHEMA)

    def test_a_record_for_a_drifted_feature_is_left_out(self, repo):
        _edit(repo, "acceptance.feature", "Scenario: A rejected invoice", "Scenario: A refused invoice")
        _commit(repo)
        _results(repo)
        document = self._built(repo, _run_record())
        assert document["request"] is None and vr.exit_code(document) == 3
        assert [e["reason"] for e in document["agent_runs_left_out"]] == [
            agent_runs.FEATURE_NOT_SENT
        ]

    def test_a_record_still_running_is_left_out_and_the_results_are_sent(self, repo):
        _results(repo)
        document = self._built(repo, _run_record(stopped=False, stop=None))
        assert document["request"]["results"] and "agent_runs" not in document["request"]
        assert [e["reason"] for e in document["agent_runs_left_out"]] == [agent_runs.NOT_STOPPED]
        assert vr.exit_code(document) == 0

    def test_a_feature_record_and_a_pull_request_record_are_both_sent(self, repo):
        _results(repo)
        document = self._built(repo, _run_record(), _run_record("run-record-pull-request.json"))
        assert [run["kind"] for run in document["request"]["agent_runs"]] == [
            "feature",
            "pull-request",
        ]

    def test_building_twice_gives_the_same_document(self, repo):
        _results(repo)
        assert self._built(repo, _run_record()) == self._built(repo, _run_record())

    def test_more_than_the_graph_accepts_stops_the_run(self, repo):
        _results(repo)
        with pytest.raises(vr.RunError, match="at most 50"):
            self._built(repo, *[_run_record()] * 51)

    def test_the_account_counts_the_agent_runs(self, repo):
        _results(repo)
        document = self._built(repo, _run_record(), _run_record(features=["99_other"], rounds=[]))
        text = vr.render(document)
        assert "1 self-reported agent run(s) to send, 2 round(s); 1 left out." in text
        assert "1 agent run(s) left out: feature-not-sent" in text

    def test_the_request_carries_no_key_the_graph_refuses(self, repo):
        _results(repo)
        document = self._built(repo, _run_record("run-record-pull-request.json"))
        (run,) = document["request"]["agent_runs"]
        assert set(run) == {"feature_id", "kind", "agent", "rounds", "stop", "self_reported"}

    def test_the_reasons_are_a_closed_set_the_schema_shares(self):
        schema = json.loads(
            (paths.GOVERNANCE_DIR / "schemas" / "verification-run.schema.json").read_text(
                encoding="utf-8"
            )
        )
        assert tuple(schema["$defs"]["agent_run_reason"]["enum"]) == agent_runs.CODES
        counted = schema["properties"]["summary"]["properties"]["agent_runs"]["properties"]
        assert tuple(counted["reasons"]["required"]) == agent_runs.CODES
        stated = schema["$defs"]["agent_run"]["properties"]
        assert stated["rounds"]["maxItems"] == agent_runs.ROUND_BUDGET
        assert stated["rounds"]["items"]["properties"]["reasons"]["maxItems"] == (
            agent_runs.REASON_BUDGET
        )
        assert schema["$defs"]["request"]["properties"]["agent_runs"]["maxItems"] == (
            agent_runs.AGENT_RUN_BUDGET
        )
        assert tuple(stated["kind"]["enum"]) == agent_runs.KINDS
        assert tuple(stated["rounds"]["items"]["properties"]["state"]["enum"]) == agent_runs.STATES


class TestRunRecordOption:
    def _command(self, repo, monkeypatch, capsys, *records):
        from cli import govkit

        argv = ["govkit", "verification-run", "build", "--target", str(repo), "--baseline", TAG]
        argv += ["--repository", FACTS["repository"], "--run-reference", FACTS["run_reference"]]
        argv += ["--build-ref", FACTS["build_reference"], "--artifact", FACTS["artifact_reference"]]
        for record in records:
            argv += ["--run-record", str(record)]
        monkeypatch.setattr("sys.argv", argv)
        with pytest.raises(SystemExit) as stopped:
            govkit.main()
        captured = capsys.readouterr()
        return stopped.value.code, captured.out, captured.err

    def _written(self, tmp_path, record, name="record.json") -> Path:
        path = tmp_path / name
        path.write_text(json.dumps(record), encoding="utf-8")
        return path

    def test_a_record_given_by_path_travels_with_the_run(self, repo, tmp_path, monkeypatch, capsys):
        _results(repo)
        record = self._written(tmp_path, _run_record())
        code, out, err = self._command(repo, monkeypatch, capsys, record)
        assert code == 0
        assert len(json.loads(out)["request"]["agent_runs"]) == 1
        assert "1 self-reported agent run(s) to send" in err

    def test_the_option_may_be_given_more_than_once(self, repo, tmp_path, monkeypatch, capsys):
        _results(repo)
        first = self._written(tmp_path, _run_record())
        second = self._written(tmp_path, _run_record("run-record-pull-request.json"), "pull.json")
        code, out, _ = self._command(repo, monkeypatch, capsys, first, second)
        assert code == 0
        assert [r["kind"] for r in json.loads(out)["request"]["agent_runs"]] == [
            "feature",
            "pull-request",
        ]

    def test_without_the_option_the_output_holds_no_agent_runs(self, repo, monkeypatch, capsys):
        _results(repo)
        code, out, err = self._command(repo, monkeypatch, capsys)
        assert code == 0 and "agent_runs" not in out and "agent run" not in err

    def test_an_unusable_record_stops_the_run_and_is_never_read_as_empty(
        self, repo, tmp_path, monkeypatch, capsys
    ):
        _results(repo)
        record = self._written(tmp_path, _run_record(note="stuck on the login test"))
        code, out, err = self._command(repo, monkeypatch, capsys, record)
        assert code == 2 and out == ""
        assert "run record" in err and "login" not in err

    def test_too_many_records_are_refused_before_one_is_read(
        self, repo, tmp_path, monkeypatch, capsys
    ):
        _results(repo)
        absent = [tmp_path / f"absent-{n}.json" for n in range(51)]
        code, out, err = self._command(repo, monkeypatch, capsys, *absent)
        assert code == 2 and out == ""
        assert "51 run records were given; at most 50" in err and "cannot be read" not in err

    def test_a_missing_record_stops_the_run(self, repo, tmp_path, monkeypatch, capsys):
        _results(repo)
        code, out, _ = self._command(repo, monkeypatch, capsys, tmp_path / "absent.json")
        assert code == 2 and out == ""


class TestBundledExample:
    def _built(self, tmp_path, baseline_definition: Path, run_records=None) -> dict:
        directory = tmp_path / "features" / FEATURE
        directory.mkdir(parents=True)
        shutil.copy(EXAMPLE / "acceptance.feature", directory)
        shutil.copy(EXAMPLE / "eval_criteria.yaml", directory)
        shutil.copy(EXAMPLE / "evaluation-run.json", tmp_path / "govkit-eval-results.json")
        shutil.copy(EXAMPLE / "test-run.xml", tmp_path / "junit.xml")

        def tree(target, exclude=()):
            return tree_identity.Identity("c" * 40, "d" * 64, True)

        evidence_record.write_record(
            tmp_path, observe=tree, now=datetime(2026, 11, 24, 12, 0, 0, tzinfo=timezone.utc)
        )
        baseline = {
            f"features/{FEATURE}/acceptance.feature": baseline_definition.read_bytes(),
            f"features/{FEATURE}/eval_criteria.yaml": (EXAMPLE / "eval_criteria.yaml").read_bytes(),
        }
        return vr.build(
            tmp_path,
            vr.check_facts(**FACTS),
            observe=tree,
            read=baseline.get,
            run_records=run_records,
        )

    def test_the_example_is_the_real_output_for_its_own_inputs(self, tmp_path):
        document = self._built(tmp_path, EXAMPLE / "acceptance.feature")
        example = json.loads((BUNDLED / "verification-run.json").read_text(encoding="utf-8"))
        validate_document(example, vr.SCHEMA)
        assert document == example
        # The feature equals its baseline: results are sent, and the rest have no result.
        assert {e["reason"] for e in example["left_out"]} == {vr.NO_RESULT}
        assert example["request"]["results"] and example["drift"] == []
        assert vr.exit_code(example) == 0

    def test_the_agent_runs_example_is_the_real_output_for_its_own_inputs(self, tmp_path):
        document = self._built(tmp_path, EXAMPLE / "acceptance.feature", [_run_record()])
        example = json.loads(
            (BUNDLED / "verification-run-agent-runs.json").read_text(encoding="utf-8")
        )
        validate_document(example, vr.SCHEMA)
        assert document == example
        plain = json.loads((BUNDLED / "verification-run.json").read_text(encoding="utf-8"))
        (run,) = example["request"].pop("agent_runs")
        assert example["request"] == plain["request"]
        assert run["feature_id"] == FEATURE and len(run["rounds"]) == 2
        assert example["agent_runs_left_out"] == [] and vr.exit_code(example) == 0

    def test_the_drift_example_is_the_real_output_for_its_own_inputs(self, tmp_path):
        document = self._built(tmp_path, BUNDLED / "acceptance.baseline.feature")
        example = json.loads((BUNDLED / "verification-run-drift.json").read_text(encoding="utf-8"))
        validate_document(example, vr.SCHEMA)
        assert document == example
        # The baseline lacks one scenario and holds another with different text.
        assert {e["change"] for e in example["drift"]} == {"added", "revised"}
        assert example["request"] is None
        assert [e["reason"] for e in example["left_out"]] == [vr.DEFINITION_CHANGED]
        assert vr.exit_code(example) == 3


SHARED = "  Background:\n    Given an open ledger\n\n"


def _definition(repo: Path) -> Path:
    return repo / "features" / FEATURE / "acceptance.feature"


def _retag(repo: Path, text: str) -> None:
    """Commit the feature file with this text and move the baseline to it."""
    _definition(repo).write_text(text, encoding="utf-8")
    _commit(repo, "definition")
    _git(repo, "tag", "-f", TAG)


def _scenario_digests(text: str, version: int) -> dict:
    scenarios = scenario_identity.read_scenarios(FEATURE, text.encode(), version=version)
    return {s.id: s.revision_digest for s in scenarios}


def _sent(document: dict) -> dict:
    return {
        r["requirement_id"]: r["revision_digest"]
        for r in (document["request"] or {"results": []})["results"]
        if r["kind"] == "test"
    }


class TestDigestContract:
    @pytest.fixture
    def shared(self, repo) -> str:
        """The baseline's feature file, with a Background above every scenario."""
        text = _definition(repo).read_text(encoding="utf-8").replace("\n", "\n\n" + SHARED, 1)
        _retag(repo, text)
        return text

    def test_version_2_is_the_default_and_the_document_states_it(self, repo, shared):
        _results(repo)
        document = _build(repo)
        assert document["revision_digest_contract_version"] == 2
        two, one = _scenario_digests(shared, 2), _scenario_digests(shared, 1)
        assert _sent(document) == {k: two[k] for k in _sent(document)} and _sent(document)
        assert not set(two.values()) & set(one.values())
        assert document["request"]["revision_digest_contract_version"] == 2

    def test_a_version_1_baseline_gets_version_1_digests(self, repo, shared):
        _results(repo)
        document = _build(repo, digest_version=1)
        assert document["revision_digest_contract_version"] == 1
        one = _scenario_digests(shared, 1)
        assert _sent(document) == {k: one[k] for k in _sent(document)} and _sent(document)
        validate_document(document, "verification-run")

    def test_a_file_with_no_background_sends_the_same_run_under_both(self, repo):
        _results(repo)
        one, two = _build(repo, digest_version=1), _build(repo)
        # Apart from the version each states, which the graph compares with the baseline's.
        key = "revision_digest_contract_version"
        assert (one["request"][key], two["request"][key]) == (1, 2)
        assert {**one["request"], key: 2} == two["request"] and one["request"]["results"]

    def test_a_background_edit_changes_every_scenario_under_version_2_only(self, repo, shared):
        _edit(repo, "acceptance.feature", "an open ledger", "a closed ledger")
        _commit(repo)
        _results(repo)
        two, one = _build(repo), _build(repo, digest_version=1)
        scenarios = set(_scenario_digests(shared, 2))
        assert _drift(two) == {(identifier, "revised") for identifier in scenarios}
        assert _sent(two) == {} and vr.exit_code(two) == 3
        # Version 1 holds no Background in a revision, as the graph does for that baseline.
        assert _sent(one) and one["drift"] == []

    def test_a_misplaced_background_is_read_under_version_1_only(self, repo):
        text = _definition(repo).read_text(encoding="utf-8") + "\n" + SHARED
        _retag(repo, text)
        _results(repo)
        one, two = _build(repo, digest_version=1), _build(repo)
        assert _sent(one) == {k: _scenario_digests(text, 1)[k] for k in _sent(one)} and _sent(one)
        assert two["request"] is None
        assert _reasons(two) == {FEATURE: vr.FEATURE_UNREADABLE}

    def test_a_baseline_the_graph_refused_under_version_2_leaves_the_feature_out(self, repo):
        good = _definition(repo).read_text(encoding="utf-8")
        _retag(repo, good + "\n" + SHARED)
        _definition(repo).write_text(good, encoding="utf-8")
        _commit(repo)
        _results(repo)
        reasons = _reasons(_build(repo))
        assert {reasons[k] for k, (kind, _) in SENT.items() if kind == "test"} == {
            vr.BASELINE_UNREADABLE
        }

    def test_a_wrong_version_1_does_not_see_a_background_added_since_the_baseline(self, repo):
        """Recorded, not endorsed: the guide and the document's limitations say so."""
        text = _definition(repo).read_text(encoding="utf-8")
        _definition(repo).write_text(text.replace("\n", "\n\n" + SHARED, 1), encoding="utf-8")
        _commit(repo)
        _results(repo)
        one, two = _build(repo, digest_version=1), _build(repo)
        assert _sent(one) and one["drift"] == []
        assert _sent(two) == {} and {change for _, change in _drift(two)} == {"revised"}
        assert any("only where it changes a digest" in line for line in one["limitations"])

    @pytest.mark.parametrize("version", [0, 3, "2", None, True])
    def test_a_version_the_contract_does_not_have_stops_the_run(self, version):
        with pytest.raises(vr.RunError, match="revision digest contract version"):
            vr.check_facts(**FACTS, digest_version=version)

    def test_a_report_computed_under_another_version_stops_the_run(self):
        report = {
            "revision_digest_contract_version": 1,
            "feature": {"name": "f"},
            "outcome": "PASS",
            "sources": [],
            "results": [],
            "provenance": {"state": "current"},
        }
        with pytest.raises(vr.RunError, match="another revision digest contract version"):
            vr.project([report], {}, vr.check_facts(**FACTS), None)

    def test_the_option_states_the_baselines_version(self, repo, shared, monkeypatch, capsys):
        _results(repo)
        code, out, _ = _run(monkeypatch, capsys, repo, "--digest-contract", "1")
        assert code == 0 and json.loads(out)["revision_digest_contract_version"] == 1
        code, out, _ = _run(monkeypatch, capsys, repo)
        assert code == 0 and json.loads(out)["revision_digest_contract_version"] == 2

    def test_an_unknown_version_exits_2_and_prints_no_document(self, repo, monkeypatch, capsys):
        code, out, err = _run(monkeypatch, capsys, repo, "--digest-contract", "3")
        assert code == 2 and out == "" and "--digest-contract" in err


def _run(monkeypatch, capsys, repo: Path, *extra: str, **facts) -> tuple[int, str, str]:
    from cli import govkit

    stated = {**FACTS, **facts}
    monkeypatch.setattr(
        "sys.argv",
        [
            "govkit", "verification-run", "build", "--target", str(repo),
            "--baseline", stated["baseline_tag"],
            "--repository", stated["repository"],
            "--run-reference", stated["run_reference"],
            "--build-ref", stated["build_reference"],
            "--artifact", stated["artifact_reference"],
            *extra,
        ],
    )  # fmt: skip
    with pytest.raises(SystemExit) as stopped:
        govkit.main()
    captured = capsys.readouterr()
    return stopped.value.code, captured.out, captured.err


class TestCommand:
    def test_the_document_is_printed_and_the_account_goes_to_standard_error(
        self, repo, monkeypatch, capsys
    ):
        _results(repo)
        code, out, err = _run(monkeypatch, capsys, repo)
        assert code == 0
        assert json.loads(out) == _build(repo)
        assert "5 result(s) to send from 1 feature(s); 3 left out." in err
        assert "3 left out: no-result" in err

    def test_nothing_to_send_exits_1_and_still_prints_the_document(self, repo, monkeypatch, capsys):
        code, out, err = _run(monkeypatch, capsys, repo)
        assert code == 1
        assert json.loads(out)["request"] is None
        assert "Nothing can be sent." in err

    def test_a_run_that_cannot_start_exits_2_and_prints_no_document(
        self, repo, monkeypatch, capsys
    ):
        code, out, err = _run(monkeypatch, capsys, repo, baseline_tag="v9")
        assert (code, out) == (2, "")
        assert "no tag named" in err
        code, out, _ = _run(monkeypatch, capsys, repo, repository="invoices")
        assert (code, out) == (2, "")

    def test_the_document_is_written_to_a_new_file_outside_the_target(
        self, repo, tmp_path, monkeypatch, capsys
    ):
        _results(repo)
        output = tmp_path / "run.json"
        code, out, _ = _run(monkeypatch, capsys, repo, "--output", str(output))
        assert (code, out) == (0, "")
        assert json.loads(output.read_text(encoding="utf-8")) == _build(repo)

    def test_a_relative_path_beside_the_target_is_written(self, repo, monkeypatch, capsys):
        # The guide's first example: `--target . --output ../run.json` (#317).
        _results(repo)
        monkeypatch.chdir(repo)
        code, _, err = _run(monkeypatch, capsys, repo, "--output", "../run.json")
        assert code == 0, err
        assert json.loads((repo.parent / "run.json").read_text(encoding="utf-8")) == _build(repo)

    def test_an_existing_file_is_never_replaced(self, repo, tmp_path, monkeypatch, capsys):
        _results(repo)
        output = tmp_path / "run.json"
        output.write_text("mine", encoding="utf-8")
        code, _, err = _run(monkeypatch, capsys, repo, "--output", str(output))
        assert code == 2 and "never replaced" in err
        assert output.read_text(encoding="utf-8") == "mine"

    def test_a_file_inside_the_target_is_refused(self, repo, monkeypatch, capsys):
        # A new file in the tree would make the recorded results stale.
        _results(repo)
        code, _, _ = _run(monkeypatch, capsys, repo, "--output", str(repo / "run.json"))
        assert code == 2
        assert not (repo / "run.json").exists()

    def test_the_command_writes_nothing_in_the_target(self, repo, monkeypatch, capsys):
        _results(repo)
        before = sorted(p.as_posix() for p in repo.rglob("*") if ".git/" not in p.as_posix())
        _run(monkeypatch, capsys, repo)
        after = sorted(p.as_posix() for p in repo.rglob("*") if ".git/" not in p.as_posix())
        assert before == after
        assert _build(repo)["features"][0]["evidence"] == "current"


class TestTheBaselineIsDerivedFromGit:
    """Without `--baseline`, the nearest `baseline/*` ancestor tag (D2, #312)."""

    DERIVED = "baseline/2026-12-01"

    def _run(self, monkeypatch, capsys, repo: Path, *extra: str) -> tuple[int, str, str]:
        from cli import govkit

        monkeypatch.setattr(
            "sys.argv",
            [
                "govkit", "verification-run", "build", "--target", str(repo),
                "--repository", FACTS["repository"],
                "--run-reference", FACTS["run_reference"],
                "--build-ref", FACTS["build_reference"],
                "--artifact", FACTS["artifact_reference"],
                *extra,
            ],
        )  # fmt: skip
        with pytest.raises(SystemExit) as stopped:
            govkit.main()
        captured = capsys.readouterr()
        return stopped.value.code, captured.out, captured.err

    def test_the_nearest_baseline_tag_is_the_runs_baseline(self, repo, monkeypatch, capsys):
        _git(repo, "tag", self.DERIVED)
        _results(repo)
        code, out, _ = self._run(monkeypatch, capsys, repo)
        assert code == 0
        assert json.loads(out)["request"]["baseline_tag"] == self.DERIVED

    def test_a_stated_baseline_still_wins(self, repo, monkeypatch, capsys):
        _git(repo, "tag", self.DERIVED)
        _results(repo)
        code, out, _ = self._run(monkeypatch, capsys, repo, "--baseline", TAG)
        assert code == 0
        assert json.loads(out)["request"]["baseline_tag"] == TAG

    def test_no_baseline_tag_exits_2_and_prints_no_document(self, repo, monkeypatch, capsys):
        code, out, err = self._run(monkeypatch, capsys, repo)
        assert (code, out) == (2, "")
        assert "no baseline/* tag" in err

    def test_two_baselines_on_one_commit_are_never_chosen_between(
        self, repo, monkeypatch, capsys
    ):
        _git(repo, "tag", self.DERIVED)
        _git(repo, "tag", "baseline/2026-12-02")
        code, out, err = self._run(monkeypatch, capsys, repo)
        assert (code, out) == (2, "")
        assert self.DERIVED in err and "baseline/2026-12-02" in err
