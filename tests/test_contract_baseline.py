"""The baseline a commitment binds, compared with the tree (#314, ADR 0043).

The graph answers that a commitment authorizes work in a repository at a
baseline tag and a commit. That is a statement about the graph's index. This
is the local half: the features the contract selects here must still say what
that tag holds, read through the same comparer as `govkit baseline check`.
"""

from __future__ import annotations

import json
import os
import subprocess

import pytest

from cli import contract_baseline, contract_gate
from cli.behavior_contract import compute_digest

REPOSITORY = "acme/support-app"
TAG = "baseline/2026-12-14"

FEATURE = """\
Feature: Response approval

  @rule:only-approved-may-send
  Rule: Only an approved response may be sent

    @scenario:unapproved-blocked
    Scenario: An unapproved response cannot be sent
      Given a drafted response
      When the representative sends it
      Then the send is refused
"""

ADDED = """
    @scenario:approved-sent
    Scenario: An approved response is sent
      Given an approved response
      When the representative sends it
      Then it is sent
"""


def _git(repo, *args) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _contract(key: str, revision: str, feature: str = "response-approval") -> dict:
    return {
        "version": 1,
        "commitment_key": key,
        "opportunity": {"opportunity_ref": f"OPP-{key}", "outcome": "No unapproved sends"},
        "sources": [
            {
                "source_key": "support-app",
                "repository": "https://example.invalid/acme/support-app",
                "revision": revision,
                "path": "features",
                "kind": "repository",
            }
        ],
        "selected_behavior": [
            {
                "ref": f"support-app/{feature}#scenario:unapproved-blocked",
                "kind": "scenario",
                "id_source": "tag",
            }
        ],
    }


@pytest.fixture
def project(tmp_path):
    """One feature in the layout a baseline holds, tagged, with one commitment."""
    repo = tmp_path / "support-app"
    feature = repo / "features" / "response-approval"
    feature.mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "test")
    (feature / "acceptance.feature").write_text(FEATURE, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "accepted definition")
    _git(repo, "tag", TAG)
    package = repo / "commitments" / "send-approval"
    package.mkdir(parents=True)
    contract = _contract("send-approval", _git(repo, "rev-parse", "HEAD"))
    (package / "contract.json").write_text(json.dumps(contract), encoding="utf-8")
    (package / "commitment.json").write_text(
        json.dumps({"commitment_id": "cmt-1"}), encoding="utf-8"
    )
    return repo


def _loaded(project) -> dict:
    path = project / "commitments" / "send-approval" / "contract.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _commit_of(project) -> str:
    return _git(project, "rev-parse", f"refs/tags/{TAG}^{{commit}}")


def compare(project, *, tag=TAG, commit=None, contract=None, roots=None):
    contract = contract or _loaded(project)
    return contract_baseline.compare(
        contract,
        project,
        roots if roots is not None else {"support-app": project},
        tag,
        commit or _commit_of(project),
    )


def graph(project, *, commit=None, repository=REPOSITORY, authorizes=True):
    """A PDG that answers for one repository at the baseline tag."""

    def fetch(commitment_id: str) -> dict:
        contract = _loaded(project)
        return {
            "schema_version": 1,
            "commitment_id": commitment_id,
            "opportunity_ref": contract["opportunity"]["opportunity_ref"],
            "baseline_digest": compute_digest(contract),
            "authorizes_work": authorizes,
            "reason": None if authorizes else "COMMITMENT_INCOMPLETE",
            "repositories": [
                {
                    "repository": repository,
                    "baseline_tag": TAG,
                    "commit": commit or _commit_of(project),
                    "authorizes_work": authorizes,
                    "code": None if authorizes else "COMMITMENT_INCOMPLETE",
                    "missing": [],
                }
            ],
        }

    return fetch


# --- the comparison ----------------------------------------------------------


def test_a_tree_that_says_what_the_tag_holds_is_equal(project):
    found = compare(project)

    assert found.code == contract_baseline.EQUAL and found.ok
    assert "1 feature(s)" in found.detail


def test_a_scenario_added_after_the_tag_is_drift(project):
    """The contract's own check passes: the selected scenario did not change.
    The graph authorized the baseline, and the tree is no longer it."""
    path = project / "features" / "response-approval" / "acceptance.feature"
    path.write_text(FEATURE + ADDED, encoding="utf-8")

    found = compare(project)

    assert found.code == contract_baseline.DRIFTED and not found.ok
    assert "response-approval" in found.detail
    assert "added" in found.detail
    assert "approved response is sent" not in found.detail.lower()


def test_a_tag_this_checkout_does_not_hold_cannot_be_compared(project):
    commit = _commit_of(project)
    _git(project, "tag", "-d", TAG)

    found = compare(project, commit=commit)

    assert found.code == contract_baseline.TAG_NOT_HERE and not found.ok
    assert TAG in found.detail


def test_a_tag_that_names_another_commit_here_is_not_the_bound_baseline(project):
    """The graph bound one commit. A local tag of the same name at another
    commit is another definition under the approved name."""
    found = compare(project, commit="9" * 40)

    assert found.code == contract_baseline.TAG_DIFFERS and not found.ok
    assert "9" * 40 not in found.detail


def test_a_branch_named_like_the_tag_is_not_a_tag(project):
    commit = _commit_of(project)
    _git(project, "tag", "-d", TAG)
    _git(project, "branch", TAG)

    assert compare(project, commit=commit).code == contract_baseline.TAG_NOT_HERE


def test_selected_behavior_outside_a_baseline_cannot_be_compared(project):
    """A baseline holds `features/<name>/acceptance.feature`. A flat feature
    file is in no baseline, so nothing the graph indexed can vouch for it."""
    (project / "features" / "flat.feature").write_text(FEATURE, encoding="utf-8")
    contract = _contract("send-approval", _commit_of(project), feature="flat")

    found = compare(project, contract=contract)

    assert found.code == contract_baseline.OUTSIDE and not found.ok
    assert "1 selected reference(s)" in found.detail


def test_behavior_in_another_checkout_is_not_this_repositorys_to_compare(project, tmp_path):
    """Another repository has its own binding, and its own gate reads it."""
    other = tmp_path / "other"
    other.mkdir()
    contract = _loaded(project)
    contract["sources"].append(
        {
            "source_key": "billing",
            "repository": "https://example.invalid/acme/billing",
            "revision": "2" * 40,
            "path": "features",
            "kind": "repository",
        }
    )
    contract["selected_behavior"].append(
        {"ref": "billing/invoices#scenario:paid", "kind": "scenario", "id_source": "tag"}
    )

    found = compare(project, contract=contract, roots={"support-app": project, "billing": other})

    assert found.code == contract_baseline.EQUAL
    assert "1 feature(s)" in found.detail


def test_a_contract_that_selects_nothing_here_has_nothing_to_compare(project, tmp_path):
    other = tmp_path / "other"
    other.mkdir()

    found = compare(project, roots={"support-app": other})

    assert found.code == contract_baseline.NOTHING_HERE and not found.ok


def test_a_definition_that_is_a_link_is_not_read(project, tmp_path):
    if not hasattr(os, "symlink"):
        pytest.skip("no symbolic links")
    outside = tmp_path / "outside.feature"
    outside.write_text(FEATURE, encoding="utf-8")
    path = project / "features" / "response-approval" / "acceptance.feature"
    path.unlink()
    try:
        path.symlink_to(outside)
    except OSError:
        pytest.skip("symbolic links are not permitted here")

    assert not compare(project).ok


def test_the_codes_are_a_stated_set():
    assert contract_baseline.CODES == (
        "equal",
        "drifted",
        "tag-not-here",
        "tag-differs",
        "outside-baseline",
        "nothing-here",
        "unavailable",
    )


# --- in the gate --------------------------------------------------------------


def test_the_gate_compares_with_the_bound_baseline_when_the_repository_is_named(project):
    report = contract_gate.run(project, fetch=graph(project), repository=REPOSITORY)

    package = report.packages[0]
    assert package.authorized is True
    assert package.baseline is not None and package.baseline.ok
    assert report.ok


def test_drift_from_the_bound_baseline_fails_an_authorized_package(project):
    path = project / "features" / "response-approval" / "acceptance.feature"
    path.write_text(FEATURE + ADDED, encoding="utf-8")

    report = contract_gate.run(project, fetch=graph(project), repository=REPOSITORY)

    package = report.packages[0]
    assert package.drift is not None and package.drift.ok, "the selected scenario is unchanged"
    assert package.authorized is True
    assert package.baseline.code == contract_baseline.DRIFTED
    assert not package.ok and not report.ok


def test_a_checkout_without_the_tag_fails_closed(project):
    fetch = graph(project)
    status = fetch("cmt-1")
    _git(project, "tag", "-d", TAG)

    report = contract_gate.run(project, fetch=lambda _id: status, repository=REPOSITORY)

    assert report.packages[0].baseline.code == contract_baseline.TAG_NOT_HERE
    assert not report.ok


def test_without_a_repository_the_baseline_is_not_compared(project):
    """The whole commitment's answer names no one repository's baseline."""
    path = project / "features" / "response-approval" / "acceptance.feature"
    path.write_text(FEATURE + ADDED, encoding="utf-8")

    report = contract_gate.run(project, fetch=graph(project))

    assert report.packages[0].baseline is None
    assert report.ok


def test_a_package_that_is_not_authorized_is_not_compared(project):
    report = contract_gate.run(
        project, fetch=graph(project, authorizes=False), repository=REPOSITORY
    )

    package = report.packages[0]
    assert package.authorized is False and package.baseline is None


def test_a_commitment_bound_in_another_repository_only_is_not_authorized_here(project):
    report = contract_gate.run(
        project, fetch=graph(project, repository="acme/billing"), repository=REPOSITORY
    )

    assert report.packages[0].authorized is False
    assert not report.ok


# --- a removed package --------------------------------------------------------


def _remove_package(project) -> tuple[str, dict]:
    _git(project, "add", "-A")
    _git(project, "commit", "-m", "commitment on the base branch")
    base = _git(project, "rev-parse", "HEAD")
    status_at_base = graph(project)("cmt-1")
    import shutil

    shutil.rmtree(project / "commitments" / "send-approval")
    return base, status_at_base


def test_a_removed_package_that_still_authorizes_here_is_refused(project):
    base, status = _remove_package(project)

    report = contract_gate.run(
        project, fetch=lambda _id: status, base_ref=base, repository=REPOSITORY
    )

    assert any("still authorizes work" in problem for problem in report.problems)


def test_a_removed_package_that_authorizes_only_elsewhere_may_go(project):
    """This repository's gate guards this repository's work."""
    base, status = _remove_package(project)
    status["repositories"][0]["repository"] = "acme/billing"

    report = contract_gate.run(
        project, fetch=lambda _id: status, base_ref=base, repository=REPOSITORY
    )

    assert report.problems == []


def test_a_removal_the_graph_answers_unreadably_is_refused(project):
    base, status = _remove_package(project)
    del status["repositories"]

    report = contract_gate.run(
        project, fetch=lambda _id: status, base_ref=base, repository=REPOSITORY
    )

    assert report.problems


def test_a_comparison_that_fails_is_not_a_pass(project, monkeypatch):
    def broken(*_arguments):
        raise OSError("disk gone")

    monkeypatch.setattr(contract_baseline, "compare", broken)

    report = contract_gate.run(project, fetch=graph(project), repository=REPOSITORY)

    package = report.packages[0]
    assert package.baseline.code == contract_baseline.UNAVAILABLE
    assert "disk gone" not in package.baseline.detail
    assert not report.ok
