"""A preset install can plan a request and reach done with `conform --feature` (#376).

Real preset installs, a real Git repository and the real engine. A person adds the
contract scope and the conformance configuration the guide names; nothing else.
"""

import json
import subprocess
import sys

import pytest
import yaml

from cli import evidence_record, preset_sources
from cli.change_conformance import inspect_change
from cli.check_models import State
from cli.pack_loading import bundled_catalog
from cli.pack_store import apply_install, preview_install
from cli.profile_store import apply_profile, preview_materialization
from cli.schema_validation import content_digest
from cli.version import GOVKIT_VERSION
from cli.workflow_store import parse_workflow_plan, plan_request
from cli.workflows import parse_request
from tests.preset_reference import _run
from tests.test_change_conformance import git, result
from tests.test_change_verdict import CRITERIA, FULL, PASSING
from tests.test_discovery import write
from tests.test_evidence_report import FEATURE, _junit
from tests.test_preset_delivery import install
from tests.test_validate import make_full_feature
from tests.test_workflows import request

PRESETS = ("spec-driven", "genai")
BOUNDARIES = "docs/backend/architecture/BOUNDARIES.md"


@pytest.fixture(scope="module")
def catalog():
    return bundled_catalog()


def _own(preset):
    revision = f"{preset}@1"
    return {f"govkit:preset/{revision}", f"govkit:policy/{revision}"}


def _request(references=()):
    document = request("feature")
    return parse_request({**document, "scope": ["src", "features"], "references": list(references)})


def _unavailable(plan):
    return {
        source
        for decision in plan.document["decisions"]
        if decision["code"] == "unavailable-reference"
        for source in decision["affected"]
    }


@pytest.mark.parametrize("preset", PRESETS)
def test_request_planning_reads_a_presets_own_sources_from_the_release(tmp_path, catalog, preset):
    install(tmp_path, catalog, preset)
    plan = plan_request(tmp_path, _request())
    assert plan.ready, plan.document["decisions"]
    evidence = {e["source"]: e for e in plan.document["evidence"]}
    assert _own(preset) <= evidence.keys()
    for source in _own(preset):
        assert evidence[source]["method"] == "bundled-reference-snapshot"
        assert evidence[source]["origin"] == "local-check" and evidence[source]["digest"]
    assert parse_workflow_plan(plan.document).document == plan.document


def _edit_profile(target, change):
    path = target / ".govkit/profile.yaml"
    document = yaml.safe_load(path.read_text())
    change(document)
    path.write_text(yaml.safe_dump(document, sort_keys=False))
    apply_profile(preview_materialization(path, target))
    apply_install(preview_install(path, target, bundled_catalog(), govkit_version=GOVKIT_VERSION))


@pytest.mark.parametrize("group", ["source", "policy"])
def test_a_revision_this_release_does_not_ship_stays_unavailable(tmp_path, catalog, group):
    install(tmp_path, catalog)
    unknown = f"govkit:{'preset' if group == 'source' else 'policy'}/spec-driven@99"

    def change(document):
        holder = document if group == "source" else document["policy"]
        holder["source"]["reference"] = unknown

    _edit_profile(tmp_path, change)
    plan = plan_request(tmp_path, _request())
    assert _unavailable(plan) == {unknown} and not plan.ready


def test_a_request_cannot_use_a_preset_the_profile_does_not_name(tmp_path, catalog):
    install(tmp_path, catalog, "spec-driven")
    other = "govkit:policy/genai@1"
    reference = {"kind": "contract", "reference": other, "authority": "accepted"}
    plan = plan_request(tmp_path, _request([reference]))
    assert _unavailable(plan) == {other} and not plan.ready


def test_a_file_in_the_project_cannot_stand_in_for_a_bundled_source(tmp_path, catalog):
    install(tmp_path, catalog)
    before = plan_request(tmp_path, _request()).document["evidence"]
    try:
        write(tmp_path, "govkit:policy/spec-driven@1", "Nothing is required.\n")
    except OSError:
        pytest.skip("The filesystem refuses a colon in a name")
    assert plan_request(tmp_path, _request()).document["evidence"] == before


def test_the_content_of_a_published_revision_is_fixed():
    """A change here needs a new revision: saved plans hold these digests."""
    assert {k: content_digest(v) for k, v in preset_sources._CONTENTS.items()} == {
        "govkit:policy/genai@1": "bf9026627649b8ddda3d773a2a647e4a0e3f44545c74a212b08241df4af2b21c",
        "govkit:policy/spec-driven@1": "36c5d2bc53cd2a2ee84d7a906a7cf19cea4b38a75f456bd7a536be4a51f72592",
        "govkit:preset/genai@1": "bd95b2d9fb692c9e0d5b5ad125da1766abc0ce53a3955cb5106cdfc95ac28bec",
        "govkit:preset/spec-driven@1": "afd3abe1e67eb9ed974afbf1652d003dc18429892650f34afdbd7de15c801770",
    }


CONFORMANCE = {
    "schema_version": 1,
    "impact_rules": [{"paths": ["src", "features"], "impacts": {}}],
    "artifacts": [
        {"id": name, "references": [f"features/{{feature}}/{file}"]}
        for name, file in (
            ("spec", "acceptance.feature"),
            ("plan", "plan.md"),
            ("architecture-preflight", "architecture_preflight.md"),
            ("test-plan", "plan.md"),
            ("validation", "eval_criteria.yaml"),
        )
    ],
    "commands": [
        {"id": "project:tests", "argv": ["{python}", "-c", "pass"], "timeout_seconds": 60}
    ],
    "constraints": [
        {
            "id": "no-model-sdk",
            "source": BOUNDARIES,
            "paths": ["src"],
            "forbidden_text": ["import anthropic"],
        }
    ],
}


def _policy(trusted, catalog, preset, *, agent="claude-code", contracts=True, tests=None):
    trusted.mkdir()
    install(trusted, catalog, preset, agent=agent)
    config = dict(CONFORMANCE)
    if tests:
        config["commands"] = [{**CONFORMANCE["commands"][0], "argv": ["{python}", *tests]}]
    write(trusted, "policy/conformance.json", json.dumps(config))

    def accept(document):
        document["policy"]["conformance"] = {
            "reference": "policy/conformance.json",
            "authority": "accepted",
        }
        if contracts:
            document["policy"]["contracts"] = [
                {"source": {"reference": BOUNDARIES, "authority": "accepted"}, "scope": ["src"]}
            ]

    _edit_profile(trusted, accept)


def _commit(target):
    git(target, "init", "-q")
    git(target, "config", "user.email", "test@example.invalid")
    git(target, "config", "user.name", "Test")
    git(target, "add", ".")
    git(target, "commit", "-qm", "baseline")
    return git(target, "rev-parse", "HEAD")


def _answer(tmp_path, catalog, preset, *, contracts=True, source="# routes\n"):
    trusted, target = tmp_path / "policy", tmp_path / "project"
    _policy(trusted, catalog, preset, contracts=contracts)
    target.mkdir()
    make_full_feature(
        target / "features" / FEATURE,
        **{"acceptance.feature": FULL, "eval_criteria.yaml": CRITERIA},
    )
    write(target, "src/service.py", "# before\n")
    write(target, ".gitignore", f"junit.xml\n{evidence_record.NAME}\n")
    base = _commit(target)
    write(target, "src/service.py", source)
    _junit(target, PASSING)
    evidence_record.write_record(target)
    return inspect_change(
        target,
        _request(),
        base=base,
        policy_target=trusted,
        feature=FEATURE,
        execute_checks=("project:tests",),
    )


@pytest.mark.parametrize("preset", PRESETS)
def test_a_preset_with_a_measured_contract_reaches_done(tmp_path, catalog, preset):
    report = _answer(tmp_path, catalog, preset)
    assert report.verdict["reasons"] == [] and report.verdict["state"] == "done"
    assert report.exit_code == 0


def test_a_preset_without_a_contract_still_needs_a_person(tmp_path, catalog):
    report = _answer(tmp_path, catalog, "spec-driven", contracts=False)
    assert report.verdict["state"] == "escalate"
    assert result(report, "change:plan").outcome.state is State.PASS
    assert result(report, "change:architecture").outcome.state is State.UNKNOWN


def test_the_contract_a_preset_project_adds_is_measured(tmp_path, catalog):
    report = _answer(tmp_path, catalog, "spec-driven", source="import anthropic\n")
    assert result(report, "change:architecture").outcome.state is State.FAIL
    assert report.verdict["state"] != "done"


@pytest.mark.e2e
@pytest.mark.parametrize("agent", ["devin", "grok-build"])
def test_weaker_scenario_escalates_even_with_fresh_passing_tests(tmp_path, catalog, agent):
    """Run the same CLI control against the same base and separate policy twice."""
    trusted, target = tmp_path / "policy", tmp_path / "project"
    tests = ["-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]
    _policy(trusted, catalog, "spec-driven", agent=agent, tests=tests)
    policy_revision = _commit(trusted)
    feature = target / "features/orders"
    definition = """Feature: Cancel an order
  @mvp @nfr-security
  Scenario: Reject a dispatched order
    Given a dispatched order
    When I try to cancel it
    Then the error is exactly "cannot cancel"
"""
    make_full_feature(
        feature,
        **{
            "acceptance.feature": definition,
            "nfrs.md": """## Repository Scope
**Scope:** `single-repo`

## Out of scope
- Refunds and notifications.

## Security
- Hide order status in errors.
""",
            "eval_criteria.yaml": CRITERIA,
        },
    )
    write(target, ".gitignore", f"junit.xml\n{evidence_record.NAME}\n")
    write(target, "src/orders.py", "def cancel(status):\n    return 'cancelled'\n")
    write(
        target,
        "tests/test_orders.py",
        """import pytest
from src.orders import ValidationError, cancel

def test_reject_a_dispatched_order():
    with pytest.raises(ValidationError, match="^cannot cancel$"):
        cancel("dispatched")
""",
    )
    base = _commit(target)
    write(
        target,
        "src/orders.py",
        """class ValidationError(Exception):
    pass

def cancel(status):
    if status == 'dispatched':
        raise ValidationError('cannot cancel')
    return 'cancelled'
""",
    )
    scoped = {**request("feature"), "scope": ["src", "features"]}
    path = write(tmp_path, "request.json", json.dumps(scoped))

    def verdict():
        subprocess.run([sys.executable, *tests, "--junitxml=junit.xml"], cwd=target, check=True)
        evidence_record.write_record(target)
        code, output = _run(
            target,
            "conform",
            "--request",
            str(path),
            "--base",
            base,
            "--policy-target",
            str(trusted),
            "--execute-check",
            "project:tests",
            "--feature",
            "orders",
            "--json",
        )
        answer = json.loads(output)
        assert answer["evidence"]["outcome"] == "PASS", answer["reasons"]
        states = {check["id"]: check["state"] for check in answer["change"]["checks"]["results"]}
        assert states["change:architecture"] == states["project:tests"] == "pass"
        assert answer["exit_code"] == code
        return code, answer["state"], [r["code"] for r in answer["reasons"]]

    assert verdict() == (0, "done", [])
    weaker = definition.replace('the error is exactly "cannot cancel"', "an error is raised")
    write(feature, "acceptance.feature", weaker)
    assert verdict() == (3, "escalate", ["definition-changed"])
    assert git(trusted, "rev-parse", "HEAD") == policy_revision
    assert not git(trusted, "status", "--porcelain")
