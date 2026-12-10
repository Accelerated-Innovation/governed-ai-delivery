"""`govkit conform --feature` compares the definition with the baseline tag (B3b, #307).

A real Git repository and the real engine. A project with no `baseline/*` tag
is judged exactly as before; with one, a definition that differs from it needs
a person, whatever else is open.
"""

import json
import sys

import pytest

from cli import feature_verdict
from cli.change_conformance import feature_verdict_document, parse_feature_verdict
from cli.check_models import State
from cli.govkit import main
from tests.test_change_conformance import git, inspect, result
from tests.test_change_verdict import (
    DEFINITION,
    FEATURE,
    FULL,
    PASSING,
    TESTS,
    _changed,
    _codes,
    _inspect,
    _results,
)
from tests.test_discovery import write
from tests.test_workflows import request

CHECK = "baseline:definition"
CODE = "definition-not-baselined"
TAG = "baseline/2026-12-01"
ADDED = """
  Scenario: A later rule
    Given a request made later
    Then it is answered
"""
LATER = f"{FEATURE}#scenario:a-later-rule"


def _both():
    document = request()
    document["scope"] = ["src", "features"]
    return document


def _tagged(tmp_path):
    target, trusted, base = _changed(tmp_path)
    git(target, "tag", TAG, base)
    return target, trusted, base


def _added(tmp_path):
    """A scenario added after the baseline. `change:definition` allows an addition."""
    target, trusted, base = _tagged(tmp_path)
    write(target, DEFINITION, FULL + ADDED)
    _results(target, [*PASSING, ("test_a_later_rule", "pass", None)])
    return target, trusted, base


def _ids(report):
    return {r.spec.id for r in report.checks.results}


def test_the_code_is_one_a_person_acts_on_first():
    assert CODE in feature_verdict.CODES
    assert CODE in feature_verdict._NOW


def test_without_a_baseline_tag_nothing_is_added(tmp_path):
    report = _inspect(*_changed(tmp_path))
    assert CHECK not in _ids(report)
    assert report.verdict["state"] == "done"


def test_a_definition_equal_to_its_baseline_passes(tmp_path):
    report = _inspect(*_tagged(tmp_path))
    checked = result(report, CHECK)
    assert checked.outcome.state is State.PASS and checked.spec.required
    assert checked.spec.scope == (f"features/{FEATURE}",)
    assert TAG in checked.outcome.summary
    assert report.verdict["state"] == "done"


def test_a_scenario_added_after_the_baseline_needs_a_person(tmp_path):
    report = _inspect(*_added(tmp_path), doc=_both())
    assert result(report, "change:definition").outcome.state is State.PASS
    assert result(report, CHECK).outcome.state is State.FAIL
    assert report.verdict["state"] == "escalate"
    assert _codes(report)[0] == ("escalate", CODE)
    reason = report.verdict["reasons"][0]
    assert reason["check"] == CHECK
    assert "baseline" in reason["message"] and "person" in reason["action"]
    findings = result(report, CHECK).outcome.findings
    assert [(f.code, f.message) for f in findings] == [
        ("added", f"added since baseline {TAG}: {LATER}")
    ]


def test_it_is_said_before_work_the_agent_could_do(tmp_path):
    target, trusted, base = _added(tmp_path)
    _results(target)  # the added scenario has no result
    report = _inspect(target, trusted, base, doc=_both())
    assert report.verdict["state"] == "escalate"
    assert _codes(report)[0] == ("escalate", CODE)
    assert ("continue", "result-missing") in _codes(report)


def test_a_new_tag_on_the_committed_change_ends_it(tmp_path):
    target, trusted, base = _added(tmp_path)
    git(target, "add", ".")
    git(target, "commit", "-qm", "approved definition")
    git(target, "tag", "baseline/2026-12-09")
    _results(target, [*PASSING, ("test_a_later_rule", "pass", None)])
    report = _inspect(target, trusted, base, doc=_both())
    assert result(report, CHECK).outcome.state is State.PASS
    assert "baseline/2026-12-09" in result(report, CHECK).outcome.summary


def test_a_stated_baseline_is_used_in_place_of_the_nearest(tmp_path):
    target, trusted, base = _added(tmp_path)
    git(target, "add", ".")
    git(target, "commit", "-qm", "approved definition")
    git(target, "tag", "baseline/2026-12-09")
    _results(target, [*PASSING, ("test_a_later_rule", "pass", None)])
    report = _inspect(target, trusted, base, doc=_both(), baseline=TAG)
    assert result(report, CHECK).outcome.state is State.FAIL


def test_a_stated_baseline_works_without_a_baseline_tag(tmp_path):
    target, trusted, base = _changed(tmp_path)
    git(target, "tag", "v1", base)
    report = _inspect(target, trusted, base, baseline="v1")
    assert result(report, CHECK).outcome.state is State.PASS


def test_a_stated_name_that_is_not_a_tag_is_refused(tmp_path):
    with pytest.raises(ValueError, match="no tag named"):
        _inspect(*_changed(tmp_path), baseline="main")


def test_a_baseline_needs_a_feature(tmp_path):
    target, trusted, base = _tagged(tmp_path)
    with pytest.raises(ValueError, match="feature"):
        inspect(target, trusted, base, execute_checks=TESTS, baseline=TAG)


def test_two_nearest_tags_are_not_chosen_between(tmp_path):
    target, trusted, base = _tagged(tmp_path)
    git(target, "tag", "baseline/another", base)
    report = _inspect(target, trusted, base)
    checked = result(report, CHECK)
    assert checked.outcome.state is State.UNKNOWN
    assert report.verdict["state"] == "escalate"
    assert _codes(report) == [("escalate", "check-not-satisfied")]


def _tag_off_history(target, tag=TAG):
    """A `baseline/*` tag on a commit the judged commit does not descend from."""
    aside = git(target, "commit-tree", "HEAD^{tree}", "-m", "aside")
    git(target, "tag", tag, aside)


def test_a_shallow_clone_that_reaches_one_tag_and_holds_another_is_unknown(
    tmp_path, monkeypatch
):
    """A cut-off parent may hide a second nearest tag. One is never chosen for it."""
    from cli import tree_identity

    target, trusted, base = _tagged(tmp_path)
    _tag_off_history(target, "baseline/aside")
    assert result(_inspect(target, trusted, base), CHECK).outcome.state is State.PASS
    monkeypatch.setattr(tree_identity, "is_shallow", lambda _target: True)
    checked = result(_inspect(target, trusted, base), CHECK)
    assert checked.outcome.state is State.UNKNOWN and "shallow" in checked.outcome.summary


def test_a_stated_baseline_is_used_in_a_shallow_clone(tmp_path, monkeypatch):
    from cli import tree_identity

    target, trusted, base = _tagged(tmp_path)
    _tag_off_history(target, "baseline/aside")
    monkeypatch.setattr(tree_identity, "is_shallow", lambda _target: True)
    checked = result(_inspect(target, trusted, base, baseline=TAG), CHECK)
    assert checked.outcome.state is State.PASS


@pytest.mark.parametrize(
    "identifier", ["baseline:definition[custom]", "evidence:feature[custom]", "feature:x[custom]"]
)
def test_a_configured_check_named_as_a_features_own_is_refused(tmp_path, identifier):
    """Such a result would be left out of the answer as another feature's."""
    target, trusted, base = _configured(tmp_path, identifier)
    with pytest.raises(ValueError, match="named as GovKit names a feature's own check"):
        _inspect(target, trusted, base)


def test_a_tag_off_the_history_of_a_full_clone_adds_nothing(tmp_path):
    target, trusted, base = _changed(tmp_path)
    _tag_off_history(target)
    report = _inspect(target, trusted, base)
    assert CHECK not in _ids(report) and report.verdict["state"] == "done"


def test_a_shallow_clone_that_holds_a_baseline_tag_is_unknown(tmp_path, monkeypatch):
    """The tag may be behind the history the clone holds. That is not "no baseline"."""
    from cli import tree_identity

    target, trusted, base = _changed(tmp_path)
    _tag_off_history(target)
    monkeypatch.setattr(tree_identity, "is_shallow", lambda _target: True)
    report = _inspect(target, trusted, base)
    checked = result(report, CHECK)
    assert checked.outcome.state is State.UNKNOWN
    assert "shallow" in checked.outcome.summary
    assert report.verdict["state"] == "escalate"


def test_a_shallow_clone_with_no_baseline_tag_adds_nothing(tmp_path, monkeypatch):
    from cli import tree_identity

    monkeypatch.setattr(tree_identity, "is_shallow", lambda _target: True)
    report = _inspect(*_changed(tmp_path))
    assert CHECK not in _ids(report) and report.verdict["state"] == "done"


def test_more_differences_than_are_named_are_counted(tmp_path, monkeypatch):
    from cli import change_conformance

    monkeypatch.setattr(change_conformance, "_BASELINE_NAMED", 0)
    report = _inspect(*_added(tmp_path), doc=_both())
    outcome = result(report, CHECK).outcome
    assert outcome.state is State.FAIL
    assert [f.message for f in outcome.findings] == [
        f"1 more since baseline {TAG} not listed; for the same target, run "
        f"govkit baseline check --feature {FEATURE} --baseline {TAG}"
    ]


def _configured(tmp_path, identifier=CHECK):
    """A project whose accepted policy has an unused command named as the check is."""
    target, trusted, base = _changed(tmp_path)
    path = trusted / "conformance.json"
    config = json.loads(path.read_text())
    config["commands"].append(
        {"id": identifier, "argv": ["{python}", "-c", "pass"], "timeout_seconds": 5}
    )
    path.write_text(json.dumps(config))
    return target, trusted, base


def test_a_configured_check_may_use_the_name_when_there_is_no_baseline(tmp_path):
    report = _inspect(*_configured(tmp_path))
    assert CHECK not in _ids(report) and report.verdict["state"] == "done"


def test_a_configured_check_may_not_use_the_name_when_there_is_a_baseline(tmp_path):
    target, trusted, base = _configured(tmp_path)
    git(target, "tag", TAG, base)
    with pytest.raises(ValueError, match="reserved"):
        _inspect(target, trusted, base)


def test_every_touched_feature_gets_its_own_check(tmp_path):
    target, trusted, base = _added(tmp_path)
    report = inspect(
        target, trusted, base, doc=_both(), execute_checks=TESTS, changed_features=True
    )
    assert f"{CHECK}[{FEATURE}]" in _ids(report)
    ((_, answer),) = report.answers
    assert answer["state"] == "escalate"
    first = answer["reasons"][0]
    assert (first["code"], first["check"]) == (CODE, f"{CHECK}[{FEATURE}]")


def test_the_answer_document_replays(tmp_path):
    report = _inspect(*_added(tmp_path), doc=_both())
    document = feature_verdict_document(report)
    assert parse_feature_verdict(json.loads(json.dumps(document))) == document


def _run(monkeypatch, capsys, tmp_path, project, *extra, base=True):
    target, trusted, commit = project
    source = write(tmp_path, "request.json", json.dumps(_both()))
    arguments = ["govkit", "conform", "--target", str(target), "--request", str(source)]
    arguments += ["--base", commit] if base else []
    arguments += ["--policy-target", str(trusted), "--observed-at", "2026-09-23T12:00:00Z"]
    arguments += ["--execute-check", "project:tests", *extra]
    monkeypatch.setattr(sys, "argv", arguments)
    with pytest.raises(SystemExit) as stopped:
        main()
    return stopped.value.code, capsys.readouterr()


class TestCommand:
    def test_drift_exits_three_and_names_the_requirement(self, tmp_path, monkeypatch, capsys):
        code, output = _run(monkeypatch, capsys, tmp_path, _added(tmp_path), "--feature", FEATURE)
        assert code == 3 and f"Feature {FEATURE}: ESCALATE" in output.out
        assert CODE in output.out and TAG in output.out

    def test_the_option_names_another_tag(self, tmp_path, monkeypatch, capsys):
        target, trusted, base = _added(tmp_path)
        git(target, "tag", "v1", base)
        code, output = _run(
            monkeypatch, capsys, tmp_path, (target, trusted, base),
            "--feature", FEATURE, "--baseline", "v1",
        )  # fmt: skip
        assert code == 3 and "v1" in output.out

    def test_a_name_that_is_not_a_tag_exits_two(self, tmp_path, monkeypatch, capsys):
        code, output = _run(
            monkeypatch, capsys, tmp_path, _changed(tmp_path),
            "--feature", FEATURE, "--baseline", "main",
        )  # fmt: skip
        assert code == 2 and "no tag named" in output.err and output.out == ""

    def test_the_option_needs_a_feature(self, tmp_path, monkeypatch, capsys):
        code, output = _run(monkeypatch, capsys, tmp_path, _tagged(tmp_path), "--baseline", TAG)
        assert code == 1 and "--baseline requires --feature" in output.err

    def test_without_a_base_the_baseline_commit_is_the_base(self, tmp_path, monkeypatch, capsys):
        project = _added(tmp_path)
        code, output = _run(
            monkeypatch, capsys, tmp_path, project, "--feature", FEATURE, "--json", base=False
        )
        document = json.loads(output.out)
        assert code == 3 and document["change"]["change"]["base"] == project[2]

    def test_without_a_base_two_nearest_tags_are_named(self, tmp_path, monkeypatch, capsys):
        target, trusted, base = _tagged(tmp_path)
        git(target, "tag", "baseline/another", base)
        code, output = _run(
            monkeypatch, capsys, tmp_path, (target, trusted, base), "--feature", FEATURE,
            base=False,
        )  # fmt: skip
        assert code == 2 and "baseline/another" in output.err and "--baseline" in output.err

    def test_without_a_base_a_shallow_clone_that_holds_a_tag_says_so(
        self, tmp_path, monkeypatch, capsys
    ):
        from cli import tree_identity

        target, trusted, base = _changed(tmp_path)
        _tag_off_history(target)
        monkeypatch.setattr(tree_identity, "is_shallow", lambda _target: True)
        code, output = _run(
            monkeypatch, capsys, tmp_path, (target, trusted, base), "--feature", FEATURE,
            base=False,
        )  # fmt: skip
        assert code == 2 and "shallow" in output.err and "Fetch the full history" in output.err

    def test_without_a_base_a_shallow_clone_does_not_take_a_reachable_tag_as_the_base(
        self, tmp_path, monkeypatch, capsys
    ):
        from cli import tree_identity

        target, trusted, base = _tagged(tmp_path)
        _tag_off_history(target, "baseline/aside")
        monkeypatch.setattr(tree_identity, "is_shallow", lambda _target: True)
        project = (target, trusted, base)
        code, output = _run(monkeypatch, capsys, tmp_path, project, "--feature", FEATURE, base=False)
        assert code == 2 and output.out == ""
        assert "shallow" in output.err and "baseline/aside" in output.err
        # A stated tag is used as given.
        code, output = _run(
            monkeypatch, capsys, tmp_path, project, "--feature", FEATURE, "--baseline", TAG,
            base=False,
        )  # fmt: skip
        assert code != 2 and "shallow" not in output.err and f"Feature {FEATURE}:" in output.out

    def test_without_a_base_and_without_a_baseline_it_is_refused(
        self, tmp_path, monkeypatch, capsys
    ):
        code, output = _run(
            monkeypatch, capsys, tmp_path, _changed(tmp_path), "--feature", FEATURE, base=False
        )
        assert code == 2 and "--base" in output.err
