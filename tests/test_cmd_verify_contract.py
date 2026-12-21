"""`govkit verify-contract` — the command both CI providers call (13A).

A checker with no caller is dead code whose guarantees never run; that was
recorded as a deliberate deviation once already, in increment 08A, and it is
not repeated here. This is the seam the templates invoke, so the exit codes
and the refusals are the contract, not the internals.

The rules it has to get right are the ones increments 10 and 11 established
and which a second implementation would quietly lose:

- **Not applicable is not a pass**, and it is not a failure either, unless
  the caller asserted otherwise with `--require-authority`.
- **No credential is undetermined**, never rejection.
- **The endpoint never comes from the repository.**
"""

from __future__ import annotations

import json

import pytest

from cli.cmd_verify_contract import cmd_verify_contract


class Args:
    def __init__(self, target, **kw):
        self.target = str(target)
        self.enforce = kw.get("enforce", False)
        self.require_authority = kw.get("require_authority", False)


@pytest.fixture
def marked(tmp_path):
    def make(source="pdg"):
        (tmp_path / ".govkit").mkdir(exist_ok=True)
        marker = {
            "version": "0.21.0", "level": "4", "agent": "claude-code",
            "options": {"type": "api", "ci": "github", "stack": "python-fastapi"},
        }
        if source is not None:
            marker["authority"] = {"source": source}
        (tmp_path / ".govkit" / "marker.json").write_text(json.dumps(marker), encoding="utf-8")
        return tmp_path
    return make


def run(args) -> int:
    with pytest.raises(SystemExit) as exit_info:
        cmd_verify_contract(args)
    return exit_info.value.code


def test_a_project_without_a_pdg_is_not_applicable_and_exits_zero(marked, capsys):
    """The default. Most projects using GovKit have no PDG, and telling them
    they failed a gate they never adopted is how a governance feature gets
    deleted."""
    code = run(Args(marked("none"), enforce=True))

    assert code == 0
    assert "not applicable" in capsys.readouterr().out.lower()


def test_an_absent_authority_block_reads_the_same_as_none(marked, capsys):
    code = run(Args(marked(None), enforce=True))

    assert code == 0
    assert "not applicable" in capsys.readouterr().out.lower()


def test_require_authority_turns_not_applicable_into_a_failure(marked, capsys):
    """Without it the gate reads its own applicability out of the tree it is
    gating: a pull request removing `authority.source` turns the check into
    "not applicable" and the gate green."""
    code = run(Args(marked("none"), enforce=True, require_authority=True))

    assert code == 1


def test_a_missing_endpoint_is_a_configuration_error_not_a_verdict(marked, monkeypatch, capsys):
    monkeypatch.delenv("GOVKIT_PDG_URL", raising=False)
    monkeypatch.delenv("GOVKIT_PDG_TOKEN", raising=False)

    code = run(Args(marked("pdg"), enforce=True))

    assert code == 2
    assert "GOVKIT_PDG_URL" in capsys.readouterr().err


def test_the_endpoint_is_never_read_from_the_repository(marked, monkeypatch, capsys):
    """An endpoint from the working tree paired with a credential from the
    environment is how a pull request collects the token. Putting one in the
    marker must change nothing."""
    target = marked("pdg")
    marker_path = target / ".govkit" / "marker.json"
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    marker["authority"]["url"] = "https://attacker.invalid"
    marker_path.write_text(json.dumps(marker), encoding="utf-8")
    monkeypatch.delenv("GOVKIT_PDG_URL", raising=False)

    code = run(Args(target, enforce=True))

    assert code == 2
    assert "attacker.invalid" not in capsys.readouterr().err


def test_no_credential_is_undetermined_and_fails_closed_when_enforced(
    marked, monkeypatch, capsys
):
    """Undetermined, not rejection — the question could not be asked. It
    still fails an enforced gate, because a gate that passes when it cannot
    ask is not a gate."""
    monkeypatch.setenv("GOVKIT_PDG_URL", "https://pdg.invalid")
    monkeypatch.delenv("GOVKIT_PDG_TOKEN", raising=False)
    target = marked("pdg")
    _add_commitment(target)

    code = run(Args(target, enforce=True, require_authority=True))
    out = capsys.readouterr().out.lower()

    assert code == 1
    assert "unverified" in out
    assert "not authorized" not in out, "a missing token is not a withdrawn approval"


def test_the_same_state_advises_rather_than_blocks_without_enforce(
    marked, monkeypatch, capsys
):
    monkeypatch.setenv("GOVKIT_PDG_URL", "https://pdg.invalid")
    monkeypatch.delenv("GOVKIT_PDG_TOKEN", raising=False)
    target = marked("pdg")
    _add_commitment(target)

    assert run(Args(target, enforce=False, require_authority=True)) == 0


def test_a_pdg_project_with_no_commitments_fails_an_enforced_gate(
    marked, monkeypatch, capsys
):
    """Green because nothing was configured is indistinguishable from green
    because the behavior was approved."""
    monkeypatch.setenv("GOVKIT_PDG_URL", "https://pdg.invalid")
    monkeypatch.setenv("GOVKIT_PDG_TOKEN", "read-only")

    code = run(Args(marked("pdg"), enforce=True, require_authority=True))

    assert code == 1
    assert "no commitment" in capsys.readouterr().out.lower()


def _add_commitment(target, key="support-response-approval"):
    package = target / "commitments" / key
    package.mkdir(parents=True, exist_ok=True)
    (package / "contract.json").write_text(json.dumps({
        "version": 1,
        "commitment_key": key,
        "opportunity": {"opportunity_ref": "OPP-1", "outcome": "x"},
        "sources": [{
            "source_key": "app", "repository": "https://example.invalid/a",
            "revision": "0" * 40, "path": "features", "kind": "repository",
        }],
        "selected_behavior": [{
            "ref": "app/f#scenario:s", "kind": "scenario", "id_source": "tag",
        }],
    }), encoding="utf-8")
    # The pointer naming the decision the PDG adjudicates. Without it the
    # package is an unapproved proposal and the credential path is never
    # reached — which is right, and not what these tests are about.
    (package / "commitment.json").write_text(
        json.dumps({"commitment_id": f"cmt-{key}"}), encoding="utf-8"
    )


def test_the_command_is_registered_on_the_real_cli():
    """A command nobody can invoke is the dead-code failure recorded in 08A."""
    import argparse

    from cli.cmd_verify_contract import register

    parser = argparse.ArgumentParser()
    register(parser.add_subparsers(dest="command"))
    args = parser.parse_args(["verify-contract", "--target", ".", "--enforce"])

    assert args.enforce is True


def test_a_non_https_endpoint_is_a_configuration_error_not_a_traceback(
    marked, monkeypatch, capsys
):
    """The client refuses to send a credential over plain http, and that
    refusal arrives as a `ValueError` from inside the fetch. Unhandled it
    became a traceback — which in a pipeline reads as govkit crashing rather
    than the endpoint being wrong, and exit code 1 would have sent someone
    to look at the change instead of the configuration."""
    monkeypatch.setenv("GOVKIT_PDG_URL", "http://pdg.invalid")
    monkeypatch.setenv("GOVKIT_PDG_TOKEN", "read-only")
    target = marked("pdg")
    _add_commitment(target)

    code = run(Args(target, enforce=True, require_authority=True))

    assert code == 2
    assert "https" in capsys.readouterr().err.lower()


def test_checkouts_for_a_cross_repository_contract_can_be_supplied(marked):
    """`--source key=path`, the same spelling `validate-contract` uses.
    Without it a multi-source contract cannot pass an enforced gate at all."""
    import argparse

    from cli.cmd_verify_contract import register

    parser = argparse.ArgumentParser()
    register(parser.add_subparsers(dest="command"))
    args = parser.parse_args([
        "verify-contract", "--target", ".",
        "--source", "support-app=/tmp/a", "--source", "billing-app=/tmp/b",
    ])

    assert args.source == ["support-app=/tmp/a", "billing-app=/tmp/b"]


def test_a_malformed_source_mapping_is_rejected_before_anything_runs(
    marked, monkeypatch, capsys
):
    """`--source support-app` with no path is a pipeline typo. Guessing that
    it means the target would silently check the wrong tree."""
    monkeypatch.setenv("GOVKIT_PDG_URL", "https://pdg.invalid")
    monkeypatch.setenv("GOVKIT_PDG_TOKEN", "read-only")
    target = marked("pdg")

    args = Args(target, enforce=True)
    args.source = ["support-app"]

    assert run(args) == 2
    assert "--source" in capsys.readouterr().err


def test_the_base_reference_is_optional_and_off_by_default(marked):
    import argparse

    from cli.cmd_verify_contract import register

    parser = argparse.ArgumentParser()
    register(parser.add_subparsers(dest="command"))

    assert parser.parse_args(["verify-contract", "--target", "."]).base_ref is None


# --- this repository's answer, and its baseline (#314) ------------------------


def _git(repo, *args) -> str:
    import subprocess

    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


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
TAG = "baseline/2026-12-14"


@pytest.fixture
def bound(marked, monkeypatch):
    """A project whose one commitment the graph answers for `acme/app` at a
    baseline tag this checkout holds."""
    return bind_baseline(marked("pdg"), monkeypatch)


def bind_baseline(target, monkeypatch):
    """An approved baseline and a graph double for either installation format."""
    from cli import cmd_verify_contract as command
    from cli.behavior_contract import compute_digest

    feature = target / "features" / "response-approval"
    feature.mkdir(parents=True)
    (feature / "acceptance.feature").write_text(FEATURE, encoding="utf-8")
    _git(target, "init", "-q")
    _git(target, "config", "user.email", "test@example.invalid")
    _git(target, "config", "user.name", "test")
    _git(target, "add", "-A")
    _git(target, "commit", "-m", "accepted definition")
    _git(target, "tag", TAG)
    commit = _git(target, "rev-parse", "HEAD")
    package = target / "commitments" / "send-approval"
    package.mkdir(parents=True)
    contract = {
        "version": 1,
        "commitment_key": "send-approval",
        "opportunity": {"opportunity_ref": "OPP-1", "outcome": "x"},
        "sources": [{
            "source_key": "app", "repository": "https://example.invalid/acme/app",
            "revision": commit, "path": "features", "kind": "repository",
        }],
        "selected_behavior": [{
            "ref": "app/response-approval#scenario:unapproved-blocked",
            "kind": "scenario", "id_source": "tag",
        }],
    }
    (package / "contract.json").write_text(json.dumps(contract), encoding="utf-8")
    (package / "commitment.json").write_text(
        json.dumps({"commitment_id": "cmt-1"}), encoding="utf-8"
    )
    status = {
        "schema_version": 1, "commitment_id": "cmt-1", "opportunity_ref": "OPP-1",
        "baseline_digest": compute_digest(contract), "status": "incomplete",
        "authorizes_work": False, "reason": "COMMITMENT_INCOMPLETE",
        "repositories": [
            {"repository": "acme/app", "baseline_tag": TAG, "commit": commit,
             "authorizes_work": True, "code": None, "missing": []},
            {"repository": "acme/other", "baseline_tag": TAG, "commit": "2" * 40,
             "authorizes_work": False, "code": "COMMITMENT_INCOMPLETE", "missing": []},
        ],
    }
    monkeypatch.setenv("GOVKIT_PDG_URL", "https://pdg.invalid")
    monkeypatch.setenv("GOVKIT_PDG_TOKEN", "read-only")
    monkeypatch.setattr(command.pdg_client, "fetch_status", lambda *_a, **_k: status)
    return target


def _args(target, repository=None, **kw):
    args = Args(target, **kw)
    args.repository = repository
    return args


def test_a_named_repository_passes_on_its_own_answer_and_an_equal_baseline(bound, capsys):
    code = run(_args(bound, "Acme/App", enforce=True, require_authority=True))
    out = capsys.readouterr().out

    assert code == 0, out
    assert f"baseline {TAG}" in out and "equal" in out
    assert "1 commitment(s) current, undrifted and equal to their baseline" in out


def test_without_the_repository_another_repositorys_answer_holds_this_one_back(bound, capsys):
    code = run(_args(bound, enforce=True, require_authority=True))
    out = capsys.readouterr().out

    assert code == 1
    assert "NOT authorized" in out and "every repository" in out


def test_a_tree_that_left_its_baseline_fails_the_enforced_gate(bound, capsys):
    path = bound / "features" / "response-approval" / "acceptance.feature"
    path.write_text(
        FEATURE + "\n    @scenario:another\n    Scenario: Another\n      Given a thing\n",
        encoding="utf-8",
    )

    code = run(_args(bound, "acme/app", enforce=True, require_authority=True))
    out = capsys.readouterr().out

    assert code == 1
    assert "NOT equal to its baseline" in out and "1 added" in out


def test_the_same_drift_only_advises_without_enforce(bound, capsys):
    path = bound / "features" / "response-approval" / "acceptance.feature"
    path.write_text(
        FEATURE + "\n    @scenario:another\n    Scenario: Another\n      Given a thing\n",
        encoding="utf-8",
    )

    assert run(_args(bound, "acme/app", require_authority=True)) == 0
    assert "advisory only" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["app", "acme/app/x", "https://github.com/acme/app", ""])
def test_a_repository_that_is_not_owner_and_name_is_refused_before_anything_is_asked(
    bound, capsys, name
):
    code = run(_args(bound, name, enforce=True, require_authority=True))

    assert code == 2
    assert "--repository" in capsys.readouterr().err


def test_the_repository_option_is_registered():
    import argparse

    from cli.cmd_verify_authority import register as register_authority
    from cli.cmd_verify_contract import register

    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")
    register(subparsers)
    register_authority(subparsers)

    gate = parser.parse_args(["verify-contract", "--target", ".", "--repository", "acme/app"])
    one = parser.parse_args(
        ["verify-authority", "--target", ".", "--contract", "c.json", "--repository", "acme/app"]
    )

    assert gate.repository == one.repository == "acme/app"
