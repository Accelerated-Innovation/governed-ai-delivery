"""An artifact reference may stand for the feature being judged (#319, ADR 0045).

The pure rule first, then the real engine in a real Git repository.
"""

import json

import pytest

from cli import artifact_references as ar
from cli.check_models import State
from cli.schema_validation import DocumentError
from tests.test_change_conformance import inspect, result
from tests.test_change_verdicts import FEATURE, OTHER, SCOPE, TESTS, _project, _touch

PLAN = "features/{feature}/plan.md"


# --- the rule ------------------------------------------------------------------


def test_a_reference_without_the_placeholder_is_left_alone():
    assert not ar.uses("docs/plan.md")
    assert ar.expand(["docs/plan.md"], []) == ar.Expanded(("docs/plan.md",), False)
    assert ar.expand(["docs/plan.md"], ["a", "b"]) == ar.Expanded(("docs/plan.md",), False)
    # Braces that are not the placeholder are an ordinary part of a name.
    assert ar.validate("docs/{draft}/plan.md") == "docs/{draft}/plan.md"
    assert not ar.uses("docs/{draft}/plan.md")


def test_literal_references_keep_their_order_and_number():
    """Review of #319: a literal configuration's report must not change, so
    nothing is merged or reordered, also when a feature is judged."""
    twice = ["docs/plan.md", "docs/a.md", "docs/plan.md"]
    assert ar.expand(twice, []).references == tuple(twice)
    assert ar.expand(twice, ["refunds"]).references == tuple(twice)


def test_the_placeholder_becomes_each_judged_feature_in_order():
    assert ar.uses(PLAN)
    assert ar.expand([PLAN], ["refunds"]).references == ("features/refunds/plan.md",)
    both = ar.expand(["docs/spec.md", PLAN], ["b", "a"])
    assert both == ar.Expanded(("docs/spec.md", "features/a/plan.md", "features/b/plan.md"), False)


def test_with_no_judged_feature_the_placeholder_is_unresolved_not_dropped():
    assert ar.expand(["docs/spec.md", PLAN], []) == ar.Expanded(("docs/spec.md",), True)


@pytest.mark.parametrize(
    "reference",
    [
        "features/x{feature}/plan.md",
        "features/{feature}.md",
        "features/{feature}/{feature}.md",
        "{feature}{feature}/plan.md",
    ],
)
def test_the_placeholder_is_one_whole_path_segment_once(reference):
    with pytest.raises(DocumentError, match="placeholder"):
        ar.validate(reference)


@pytest.mark.parametrize("reference", ["/features/{feature}/plan.md", "../{feature}/plan.md"])
def test_a_reference_with_the_placeholder_is_still_a_literal_contained_path(reference):
    with pytest.raises(DocumentError):
        ar.validate(reference)


@pytest.mark.parametrize("name", ["..", "a/b", "a\\b", "", "a*", "c:d"])
def test_a_feature_name_that_is_not_one_plain_segment_resolves_nothing(name):
    """The name comes from the command line or from Git, never from the policy."""
    assert ar.expand([PLAN], [name]) == ar.Expanded((), True)


# --- the engine ----------------------------------------------------------------


def _with_placeholder(trusted, *identifiers):
    path = trusted / "conformance.json"
    config = json.loads(path.read_text())
    names = {"plan": "plan.md", "architecture-preflight": "architecture_preflight.md"}
    for artifact in config["artifacts"]:
        if artifact["id"] in identifiers:
            artifact["references"] = ["features/{feature}/" + names[artifact["id"]]]
    path.write_text(json.dumps(config))


def _run(target, trusted, base, **kwargs):
    kwargs.setdefault("execute_checks", TESTS)
    return inspect(target, trusted, base, doc=SCOPE, **kwargs)


def test_one_accepted_policy_serves_the_feature_that_is_judged(tmp_path):
    target, trusted, base = _project(tmp_path)
    _with_placeholder(trusted, "plan", "architecture-preflight")
    _touch(target, FEATURE)

    report = _run(target, trusted, base, feature=FEATURE)

    for identifier, name in (("plan", "plan.md"), ("architecture-preflight", "architecture_preflight.md")):
        checked = result(report, "artifact:" + identifier)
        assert checked.outcome.state is State.PASS, checked.outcome.summary
        assert [e.source for e in checked.outcome.evidence] == [f"features/{FEATURE}/{name}"]

    other = _run(target, trusted, base, feature=OTHER)
    plan = result(other, "artifact:plan")
    assert [e.source for e in plan.outcome.evidence] == [f"features/{OTHER}/plan.md"]


def test_a_judged_feature_without_the_artifact_does_not_pass(tmp_path):
    target, trusted, base = _project(tmp_path)
    _with_placeholder(trusted, "plan")
    (target / "features" / FEATURE / "plan.md").unlink()

    checked = result(_run(target, trusted, base, feature=FEATURE), "artifact:plan")

    assert checked.outcome.state is not State.PASS
    assert f"features/{FEATURE}/plan.md" in checked.outcome.summary


def test_every_touched_feature_must_hold_the_artifact(tmp_path):
    target, trusted, base = _project(tmp_path)
    _with_placeholder(trusted, "plan")
    _touch(target, FEATURE, OTHER)

    checked = result(_run(target, trusted, base, changed_features=True), "artifact:plan")
    assert checked.outcome.state is State.PASS
    assert sorted(e.source for e in checked.outcome.evidence) == sorted(
        f"features/{name}/plan.md" for name in (FEATURE, OTHER)
    )

    (target / "features" / OTHER / "plan.md").unlink()
    short = result(_run(target, trusted, base, changed_features=True), "artifact:plan")
    assert short.outcome.state is not State.PASS
    assert f"features/{OTHER}/plan.md" in short.outcome.summary


def test_with_no_feature_judged_the_artifact_is_unknown_never_passed(tmp_path):
    target, trusted, base = _project(tmp_path)
    _with_placeholder(trusted, "plan")
    _touch(target, FEATURE)

    checked = result(_run(target, trusted, base), "artifact:plan")

    assert checked.outcome.state is State.UNKNOWN
    assert [f.code for f in checked.outcome.findings] == ["feature-not-selected"]
    assert "{feature}" in checked.outcome.summary


def test_a_policy_without_the_placeholder_reads_the_same_files_as_before(tmp_path):
    target, trusted, base = _project(tmp_path)
    _touch(target, FEATURE)

    checked = result(_run(target, trusted, base, feature=FEATURE), "artifact:plan")

    assert [e.source for e in checked.outcome.evidence] == ["docs/plan.md"]


def test_a_misplaced_placeholder_makes_the_accepted_policy_unusable(tmp_path):
    target, trusted, base = _project(tmp_path)
    path = trusted / "conformance.json"
    config = json.loads(path.read_text())
    config["artifacts"][0]["references"] = ["features/x{feature}/plan.md"]
    path.write_text(json.dumps(config))
    _touch(target, FEATURE)

    # An unusable policy configures no command, so none is selected.
    report = _run(target, trusted, base, feature=FEATURE, execute_checks=())

    assert report.exit_code != 0
    assert result(report, "artifact:plan").outcome.state is not State.PASS


def test_a_fix_record_with_an_unresolved_placeholder_does_not_pass_on_its_literal_path(tmp_path):
    """Review of #319. A literal fix record beside an unresolved placeholder
    must not make the defect eligible: the two checks would disagree."""
    import shutil

    from tests.test_change_conformance import git, setup
    from tests.test_discovery import write
    from tests.test_fixes import _valid_record
    from tests.test_workflows import request

    target, trusted, _ = setup(tmp_path)
    doc = request("defect")
    doc["references"] = [
        {"kind": "established-behavior", "reference": "architecture.md", "authority": "accepted"},
        {"kind": "regression-test", "reference": "tests/test_service.py", "authority": "observed"},
    ]
    shutil.copy(trusted / "architecture.md", target / "architecture.md")
    write(target, "tests/test_service.py", "# existing regression\n")
    record = _valid_record("restore")
    record["expectation"]["source"] = "architecture.md"
    record["reproduction"]["test"] = "tests/test_service.py"
    record["surface"]["paths"] = ["src/service.py"]
    write(target, "fixes/restore/fix.yaml", json.dumps(record))
    path = trusted / "conformance.json"
    config = json.loads(path.read_text())
    config["artifacts"].append(
        {"id": "fix-record", "references": ["fixes/restore/fix.yaml", "fixes/{feature}/fix.yaml"]}
    )
    path.write_text(json.dumps(config))
    write(target, "src/service.py", "# broken baseline\n")
    git(target, "add", ".")
    git(target, "commit", "-qm", "reproduce bug")
    base = git(target, "rev-parse", "HEAD")
    write(target, "src/service.py", "# good fixed\n")

    report = inspect(
        target, trusted, base, doc, execute_checks=("project:tests", "defect:eligibility")
    )

    eligibility = result(report, "defect:eligibility")
    assert eligibility.outcome.state is State.UNKNOWN
    assert "{feature}" in eligibility.outcome.summary
