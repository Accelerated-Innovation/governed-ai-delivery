"""`govkit validate --contract` — increment 10's command surface.

The check is only useful if it can be run, and its exit status is what a CI
gate reads. Two things matter here beyond wiring: a refusal must not be
reported as a pass, and the command must not be able to modify the tree it
is checking.
"""

from __future__ import annotations

import json
import subprocess

import pytest

from cli import cmd_validate_contract

FEATURE = """\
Feature: Response approval

  @scenario:unapproved-blocked
  Scenario: An unapproved response cannot be sent
    Given a drafted response
    When the representative sends it
    Then the send is refused
"""


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


@pytest.fixture
def project(tmp_path):
    repo = tmp_path / "app"
    (repo / "features").mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    (repo / "features" / "response-approval.feature").write_text(FEATURE, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "approved")
    revision = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                              check=True, capture_output=True, text=True).stdout.strip()
    contract = repo / "contract.json"
    contract.write_text(json.dumps({
        "version": 1,
        "commitment_key": "k",
        "sources": [{
            "source_key": "app",
            "repository": "https://example.invalid/app",
            "revision": revision,
            "path": "features",
            "kind": "repository",
        }],
        "selected_behavior": [{
            "ref": "app/response-approval#scenario:unapproved-blocked",
            "kind": "scenario",
            "id_source": "tag",
        }],
    }), encoding="utf-8")
    return repo, contract


def run(target, contract, sources=None) -> tuple[int, str]:
    import argparse
    import contextlib
    import io

    args = argparse.Namespace(target=str(target), contract=str(contract), source=sources or [])
    out = io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            cmd_validate_contract.cmd_validate_contract(args)
        except SystemExit as exit_:
            code = exit_.code or 0
    return code, out.getvalue()


def test_an_unchanged_tree_exits_zero(project):
    repo, contract = project

    code, output = run(repo, contract)

    assert code == 0, output
    assert "no differences" in output.lower()


def test_a_semantic_change_exits_non_zero_and_names_the_clause(project):
    repo, contract = project
    path = repo / "features" / "response-approval.feature"
    path.write_text(path.read_text().replace("Then the send is refused",
                                             "Then the send is queued"), encoding="utf-8")

    code, output = run(repo, contract)

    assert code != 0
    assert "then" in output.lower()
    assert "development_token" in output


def test_a_refusal_exits_non_zero_rather_than_reporting_clean(project):
    """"I could not check" must never read as "nothing changed". A CI gate
    sees only the exit status."""
    repo, contract = project
    path = repo / "features" / "response-approval.feature"
    path.write_text(path.read_text().replace("  @scenario:unapproved-blocked\n", ""),
                    encoding="utf-8")

    code, output = run(repo, contract)

    assert code != 0
    assert "unresolvable" in output.lower()


def test_a_formatting_only_change_exits_zero(project):
    repo, contract = project
    path = repo / "features" / "response-approval.feature"
    path.write_text(path.read_text().replace("    Given a drafted response",
                                             "        Given a drafted response   "),
                    encoding="utf-8")

    code, output = run(repo, contract)

    assert code == 0, output


def test_the_command_does_not_modify_the_tree(project):
    repo, contract = project
    path = repo / "features" / "response-approval.feature"
    path.write_text(path.read_text().replace("Then the send is refused",
                                             "Then the send is queued"), encoding="utf-8")
    before = path.read_text(encoding="utf-8")

    run(repo, contract)

    assert path.read_text(encoding="utf-8") == before


def test_a_missing_contract_file_is_refused_clearly(project, tmp_path):
    repo, _contract = project

    code, output = run(repo, tmp_path / "absent.json")

    assert code != 0
    assert "contract" in output.lower()


# --- review of PR #163 -------------------------------------------------------

def test_each_source_can_be_given_its_own_checkout(project, tmp_path):
    """Mapping every declared source to the single `--target` inspected later
    sources inside the first repository — false refusals, or a clean result
    against unrelated content wherever paths and revisions happened to
    overlap."""
    repo, contract_path = project
    contract = json.loads(contract_path.read_text())
    contract["sources"].append({
        "source_key": "other",
        "repository": "https://example.invalid/other",
        "revision": "0" * 40,
        "path": "features",
        "kind": "repository",
    })
    contract["selected_behavior"].append({
        "ref": "other/elsewhere#scenario:something",
        "kind": "scenario",
        "id_source": "tag",
    })
    contract_path.write_text(json.dumps(contract), encoding="utf-8")

    code, output = run(repo, contract_path, sources=[f"app={repo}"])

    # `other` has no checkout, so it is refused by name rather than silently
    # inspected inside `app`.
    assert code != 0
    assert "other" in output


def test_the_command_lives_in_its_own_module():
    """One command, one module with its own registrar — the convention every
    other `govkit` subcommand follows. Sharing `cmd_validate`'s registrar
    meant neither command's registration could change without touching the
    other's."""
    from cli import cmd_validate_contract as module

    assert hasattr(module, "register")
    assert hasattr(module, "cmd_validate_contract")


def test_the_subcommand_is_registered_on_the_real_parser():
    """The module existing is not the same as the CLI exposing it."""
    import argparse

    from cli import govkit

    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")
    for register in govkit._REGISTRARS:
        register(subparsers)

    assert "validate-contract" in subparsers.choices
    assert "validate-baseline" not in subparsers.choices
