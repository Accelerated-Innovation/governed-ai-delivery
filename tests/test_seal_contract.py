"""`govkit seal-contract` (#382): complete a contract and print the digest an approval binds.

Real repositories and real commits, as in `test_contract_check.py`: what is sealed is what
Git holds at the bound revision, and a fake would prove the plumbing against itself.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys

import pytest

from cli import authority_check, cmd_seal_contract, contract_check, paths
from cli.behavior_contract import compute_digest
from cli.govkit import _REGISTRARS

FEATURE = """\
Feature: Response approval

  Background:
    Given a representative is signed in

  @rule:only-approved-may-send
  Rule: Only an approved response may be sent

    @scenario:unapproved-blocked
    Scenario: An unapproved response cannot be sent
      Given a drafted response
      When the representative sends it
      Then the send is refused

    @scenario:approved-sent @nfr:audited
    Scenario: An approved response is sent
      Given an approved response
      When the representative sends it
      Then the customer receives it
"""
BLOCKED = "app/response-approval#scenario:unapproved-blocked"
SENT = "app/response-approval#scenario:approved-sent"
WRONG = "sha256:" + "0" * 64


def _git(repo, *args) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), "-c", "user.email=t@example.invalid", "-c", "user.name=t", *args],
        check=True, capture_output=True, text=True,
    )
    return done.stdout.strip()


def _repo(path, files):
    path.mkdir()
    _git(path, "init", "-q")
    for name, text in files.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_text(text, encoding="utf-8")
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "-m", "approved state")
    return path, _git(path, "rev-parse", "HEAD")


@pytest.fixture
def app(tmp_path):
    return _repo(tmp_path / "app", {"features/response-approval/acceptance.feature": FEATURE})


def entry(ref, **more):
    return {"ref": ref, "kind": ref.partition("#")[2].partition(":")[0], "id_source": "tag", **more}


def source(revision, key="app"):
    return {"source_key": key, "repository": f"acme/{key}", "revision": revision,
            "path": "features", "kind": "repository"}


def contract_for(revision, **changed):
    return {
        "version": 1,
        "commitment_key": "response-approval",
        "opportunity": {"opportunity_ref": "opp-1", "outcome": "No unapproved réponse is sent"},
        "sources": [source(revision)],
        "selected_behavior": [entry(BLOCKED), entry(SENT)],
        **changed,
    }


@pytest.fixture
def seal(tmp_path, app):
    """Run the command on a contract: its exit code, its output and the file afterwards."""
    path = tmp_path / "contract.json"

    def run(contract, *extra, target=app[0]):
        text = contract if isinstance(contract, str) else json.dumps(contract, ensure_ascii=False)
        path.write_text(text, encoding="utf-8")
        done = subprocess.run(
            [sys.executable, "-m", "cli.govkit", "seal-contract", "--contract", str(path),
             "--target", str(target), *extra],
            capture_output=True, text=True, encoding="utf-8",
        )
        after = path.read_text(encoding="utf-8")
        if done.returncode:
            assert after == text, "a refusal must leave the file as it was"
            assert "sha256:" not in done.stdout, "a refusal must not print a digest to copy"
        assert "Traceback" not in done.stderr, done.stderr
        return done.returncode, done.stdout + done.stderr, after

    return run


def test_the_command_is_registered():
    assert any(r.__module__ == "cli.cmd_seal_contract" for r in _REGISTRARS)


def test_it_fills_the_digests_and_prints_the_one_an_approval_binds(seal, app):
    repo, revision = app
    code, output, after = seal(contract_for(revision))
    assert code == 0, output
    sealed = json.loads(after)
    assert f"digest: {compute_digest(sealed)}\n" in output
    assert "not an approval" in output.lower()
    assert "réponse" in after
    assert contract_check.check(sealed, {"app": repo}).ok
    # The gate's own comparison accepts an approval that carries the printed digest.
    status = {"commitment_id": "c-1", "opportunity_ref": "opp-1", "authorizes_work": True,
              "baseline_digest": compute_digest(sealed)}
    assert authority_check._binding_mismatch(sealed, status) is None


def test_only_the_digests_are_added(seal, app):
    contract = contract_for(app[1])
    sealed = json.loads(seal(contract)[2])
    for one in sealed["selected_behavior"]:
        assert one.pop("content_digest").startswith("sha256:")
    assert sealed == contract


def test_sealing_a_sealed_contract_changes_nothing(seal, app):
    _, first, after = seal(contract_for(app[1]))
    compact = json.dumps(json.loads(after), separators=(",", ":"))
    code, second, again = seal(compact)
    assert (code, again) == (0, compact)
    assert first.splitlines()[-1] == second.splitlines()[-1]


@pytest.mark.parametrize("spoil", ["edited", "deleted"])
def test_the_working_tree_does_not_count(seal, app, spoil):
    repo, revision = app
    clean = seal(contract_for(revision))[2]
    path = repo / "features/response-approval/acceptance.feature"
    if spoil == "edited":
        path.write_text(FEATURE.replace("is refused", "is queued"), encoding="utf-8")
    else:
        path.unlink()
    assert seal(contract_for(revision))[2] == clean


def test_a_later_commit_does_not_count_either(seal, app):
    repo, revision = app
    clean = seal(contract_for(revision))[2]
    path = repo / "features/response-approval/acceptance.feature"
    path.write_text(FEATURE.replace("is refused", "is queued"), encoding="utf-8")
    _git(repo, "commit", "-qam", "later")
    assert seal(contract_for(revision))[2] == clean


def test_a_flat_feature_file_resolves_as_the_checker_resolves_it(seal, tmp_path):
    repo, revision = _repo(tmp_path / "flat", {"features/response-approval.feature": FEATURE})
    code, output, after = seal(contract_for(revision), target=repo)
    assert code == 0, output
    assert contract_check.check(json.loads(after), {"app": repo}).ok


def test_two_sources_are_each_read_from_their_own_checkout(seal, app, tmp_path):
    other, there = _repo(tmp_path / "web", {
        "features/response-approval/acceptance.feature": FEATURE.replace("is refused", "is hidden")})
    contract = contract_for(app[1], sources=[source(app[1]), source(there, "web")],
                            selected_behavior=[entry(BLOCKED), entry(BLOCKED.replace("app/", "web/"))])
    code, output, _ = seal(contract)
    assert code == 1
    assert "no checkout" in output
    code, output, after = seal(contract, "--source", f"app={app[0]}", "--source", f"web={other}")
    assert code == 0, output
    here, away = json.loads(after)["selected_behavior"]
    assert here["content_digest"] != away["content_digest"]


@pytest.mark.parametrize("changed, says", [
    ({"selected_behavior": [entry(BLOCKED, content_digest=WRONG)]}, "differs"),
    ({"selected_behavior": [entry(BLOCKED), entry(SENT, content_digest=WRONG)]}, "differs"),
    ({"selected_behavior": [entry("app/response-approval#scenario:gone")]}, "unresolvable"),
    ({"selected_behavior": [entry("app/other#scenario:unapproved-blocked")]}, "no feature file"),
    ({"selected_behavior": [entry("web/response-approval#scenario:unapproved-blocked")]}, "declared"),
    ({"selected_behavior": [{**entry(BLOCKED), "id_source": "derived"}]}, "derived"),
    ({"selected_behavior": []}, "selected_behavior"),
    ({"constraints": [entry("app/response-approval#nfr:audited")]}, "constraint"),
    ({"unresolved_questions": [{"question": "Who approves?", "blocks_commitment": True}]}, "Who approves?"),
    ({"opportunity": {"opportunity_ref": "opp-1"}}, "outcome"),
    ({"approved": True}, "approved"),
    ({"version": 2}, "version 2"),
    ({"sources": [source("main")]}, "revision"),
    ({"sources": [source("--output=x")]}, "revision"),
    ({"sources": [source("f" * 40)]}, "not reachable"),
])
def test_what_cannot_be_sealed_is_refused(seal, app, changed, says):
    code, output, _ = seal(contract_for(app[1], **changed))
    assert code == 1, output
    assert says in output


def test_a_package_source_is_refused(seal, app):
    package = {**source("1.2.3"), "kind": "package"}
    code, output, _ = seal(contract_for(app[1], sources=[package]))
    assert code == 1
    assert "package source" in output


@pytest.mark.parametrize("key", [["app"], {"app": 1}, 7, None])
def test_a_source_key_that_is_no_text_is_refused_by_the_schema(seal, app, key):
    code, output, _ = seal(contract_for(app[1], sources=[{**source(app[1]), "source_key": key}]))
    assert code == 1
    assert "source_key" in output


@pytest.mark.parametrize("where", ["advisory", "outcome"])
def test_text_that_cannot_be_written_is_refused_and_the_file_is_kept(seal, app, where):
    contract = contract_for(app[1])
    if where == "advisory":
        contract["advisory"] = [{"kind": "ai-analysis", "ref": "a", "note": "LONE"}]
    else:
        contract["opportunity"]["outcome"] = "LONE"
    code, output, _ = seal(json.dumps(contract).replace("LONE", "\\ud800"))
    assert code == 1, output
    assert "UTF-8" in output


def test_a_write_that_fails_keeps_the_file(tmp_path, app, monkeypatch):
    path = tmp_path / "contract.json"
    path.write_text(json.dumps(contract_for(app[1])), encoding="utf-8")
    before = path.read_bytes()

    def full(*_args):
        raise OSError("No space left on device")

    monkeypatch.setattr(cmd_seal_contract.os, "replace", full)
    args = argparse.Namespace(contract=str(path), target=str(app[0]), source=[])
    with pytest.raises(SystemExit) as stopped:
        cmd_seal_contract.cmd_seal_contract(args)
    assert stopped.value.code == 2
    assert path.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir() if "contract" in p.name] == ["contract.json"]


def test_a_feature_that_is_not_utf8_is_refused_and_never_passed_over(seal, tmp_path):
    repo, _ = _repo(tmp_path / "both", {"features/response-approval/acceptance.feature": FEATURE})
    (repo / "features/response-approval.feature").write_bytes(FEATURE.encode("utf-16"))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "not utf-8")
    code, output, _ = seal(contract_for(_git(repo, "rev-parse", "HEAD")), target=repo)
    assert code == 1
    assert "not UTF-8" in output


@pytest.mark.parametrize("link", ["response-approval.feature", "response-approval/a.feature"])
def test_a_committed_link_is_refused_by_name(seal, app, link):
    repo = app[0]
    try:
        (repo / "features" / link).symlink_to(repo / "features/response-approval/acceptance.feature")
    except OSError:
        pytest.skip("symlinks need a privilege this account does not have")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "a link")
    code, output, _ = seal(contract_for(_git(repo, "rev-parse", "HEAD")))
    assert code == 1
    assert "is a link" in output


def test_every_reference_that_fails_is_named(seal, app):
    gone = [entry("app/response-approval#scenario:gone"), entry("app/response-approval#rule:gone-too")]
    output = seal(contract_for(app[1], selected_behavior=gone))[1]
    assert "scenario:gone" in output
    assert "rule:gone-too" in output


@pytest.mark.parametrize("text", ["{", "[]", '"x"'])
def test_a_file_that_is_no_contract_could_not_start(seal, text):
    assert seal(text)[0] == 2


def test_a_missing_file_could_not_start(tmp_path):
    done = subprocess.run([sys.executable, "-m", "cli.govkit", "seal-contract", "--target", str(tmp_path),
                           "--contract", str(tmp_path / "none.json")], capture_output=True, text=True)
    assert done.returncode == 2


def test_the_worked_example_schema_is_the_bundled_one():
    from cli import contract_seal
    assert contract_seal.schema() == json.loads(
        (paths.GOVERNANCE_DIR / "schemas/behavior_contract.schema.json").read_text(encoding="utf-8"))
