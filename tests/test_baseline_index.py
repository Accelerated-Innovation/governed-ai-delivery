"""`govkit baseline indexed`: is the baseline the graph's to take results for? (B5, #312).

The tests drive the client through its `opener` seam. No test opens a
connection, and nothing here shows that a real graph answers this way.
"""

import argparse
import io
import json
import urllib.error
import urllib.parse

import pytest

from cli import baseline_index as bi
from cli import cmd_baseline
from tests.test_verification_run import _commit, _git, repo  # noqa: F401

URL = "https://graph.example.invalid"
TOKEN = "service-token-value"
REPOSITORY = "acme/claims"
TAG = "baseline/2026-12-01"
COMMIT = "a" * 40


def _baseline(tag=TAG, commit=COMMIT, version=2, partial=False) -> dict:
    return {
        "tag": tag,
        "commit": commit,
        "predecessor": None,
        "revision_digest_contract_version": version,
        "partial": partial,
        "ingested_at": "2026-12-14T10:00:00Z",
    }


class _Response:
    def __init__(self, body) -> None:
        self.status = 200
        self._body = body if isinstance(body, bytes) else json.dumps(body).encode()

    def read(self, limit=-1):
        return self._body if limit < 0 else self._body[:limit]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _Graph:
    """Stands in for the graph: serves `baselines` a page at a time."""

    def __init__(self, baselines=(), status=200, body=None, raises=None, total=None) -> None:
        self.baselines, self.status, self.body, self.raises = list(baselines), status, body, raises
        self.total, self.calls = total, []

    def __call__(self, request, timeout):
        self.calls.append(request)
        if self.raises is not None:
            raise self.raises
        if self.status >= 300:
            raise urllib.error.HTTPError(
                request.full_url, self.status, "refused", {},
                io.BytesIO(json.dumps(self.body or {}).encode()),
            )  # fmt: skip
        if self.body is not None:
            return _Response(self.body)
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(request.full_url).query)
        offset, limit = int(query["offset"][0]), int(query["limit"][0])
        return _Response(
            {
                "data": {
                    "repository": query["repository"][0],
                    "items": (
                        self.baselines[:limit]
                        if self.total is not None
                        else self.baselines[offset : offset + limit]
                    ),
                    "total": len(self.baselines) if self.total is None else self.total,
                    "offset": offset,
                    "limit": limit,
                    "schema_version": 1,
                }
            }
        )


def _find(graph, repository=REPOSITORY, tag=TAG, url=URL, token=TOKEN):
    return bi.find(url, repository, tag, token=token, opener=graph)


class TestFind:
    def test_it_reads_the_repositorys_baselines_and_sends_nothing_else(self):
        graph = _Graph([_baseline()])
        _find(graph, repository="Acme/Claims")
        (call,) = graph.calls
        parts = urllib.parse.urlsplit(call.full_url)
        assert call.get_method() == "GET" and call.data is None
        assert parts.path == "/v1/baselines"
        assert urllib.parse.parse_qs(parts.query) == {
            "repository": ["acme/claims"],
            "offset": ["0"],
            "limit": ["100"],
        }
        assert call.get_header("Authorization") == f"Bearer {TOKEN}"

    def test_an_indexed_baseline_is_returned_with_its_commit_and_version(self):
        found = _find(_Graph([_baseline("baseline/other"), _baseline(version=1, partial=True)]))
        assert found == bi.Indexed(TAG, COMMIT, 1, True)

    def test_a_tag_the_graph_does_not_list_is_none(self):
        assert _find(_Graph([_baseline("baseline/other")])) is None
        assert _find(_Graph([])) is None

    def test_a_later_page_is_read(self):
        graph = _Graph([_baseline(f"baseline/{n}") for n in range(150)] + [_baseline()])
        assert _find(graph) is not None
        assert len(graph.calls) == 2

    def test_the_pages_read_are_bounded(self):
        graph = _Graph([_baseline("baseline/other")] * 100, total=10**9)
        with pytest.raises(bi.Unanswered, match="more baselines"):
            _find(graph)
        assert len(graph.calls) == bi.MAX_PAGES

    @pytest.mark.parametrize("repository", ["claims", "a/b/c", "", None])
    def test_a_repository_that_is_not_owner_and_name_sends_nothing(self, repository):
        graph = _Graph([_baseline()])
        with pytest.raises(bi.IndexError_):
            _find(graph, repository=repository)
        assert graph.calls == []

    def test_plain_http_sends_nothing(self):
        graph = _Graph([_baseline()])
        with pytest.raises(bi.IndexError_):
            _find(graph, url="http://graph.example.invalid")
        assert graph.calls == []


class TestRefusedAndUnanswered:
    def test_a_refusal_carries_its_status_and_code(self):
        graph = _Graph(status=403, body={"detail": {"code": "INSUFFICIENT_SCOPE", "message": "x"}})
        with pytest.raises(bi.Refused) as refused:
            _find(graph)
        assert (refused.value.status, refused.value.code) == (403, "INSUFFICIENT_SCOPE")

    def test_a_refusal_with_no_readable_code_is_still_a_refusal(self):
        with pytest.raises(bi.Refused) as refused:
            _find(_Graph(status=422, body={"error": {"code": "two words\nand a line"}}))
        assert refused.value.code == "UNSPECIFIED"

    def test_a_server_error_is_no_answer(self):
        with pytest.raises(bi.Unanswered):
            _find(_Graph(status=503))

    def test_no_connection_is_no_answer(self):
        with pytest.raises(bi.Unanswered):
            _find(_Graph(raises=urllib.error.URLError("no route")))

    @pytest.mark.parametrize(
        "body",
        [
            b"<html>",
            {"data": []},
            {"data": {"items": "none", "total": 0}},
            {"data": {"items": [], "total": "many"}},
            {"data": {"items": ["baseline/x"], "total": 1}},
            {"data": {"items": [_baseline(commit="abc")], "total": 1}},
            {"data": {"items": [_baseline(version=0)], "total": 1}},
            {"data": {"items": [_baseline(version=True)], "total": 1}},
            {"data": {"items": [_baseline(partial="no")], "total": 1}},
            {"data": {"items": [_baseline(), _baseline()], "total": 2}},
        ],
    )
    def test_an_answer_that_is_not_the_published_list_is_no_answer(self, body):
        with pytest.raises(bi.Unanswered):
            _find(_Graph(body=body))


class TestFindings:
    def test_an_indexed_baseline_at_the_local_commit_and_version_has_none(self):
        assert bi.findings(bi.Indexed(TAG, COMMIT, 2, False), COMMIT, 2) == ()

    def test_each_reason_has_its_code(self):
        assert bi.findings(None, COMMIT, 2) == (bi.NOT_INDEXED,)
        assert bi.findings(bi.Indexed(TAG, "b" * 40, 2, False), COMMIT, 2) == (bi.COMMIT_DIFFERS,)
        assert bi.findings(bi.Indexed(TAG, COMMIT, 1, False), COMMIT, 2) == (
            bi.DIGEST_CONTRACT_DIFFERS,
        )
        assert bi.findings(bi.Indexed(TAG, COMMIT, 2, True), COMMIT, 2) == (bi.PARTIAL,)

    def test_the_codes_are_a_stated_set(self):
        assert bi.CODES == ("not-indexed", "commit-differs", "digest-contract-differs", "partial")


# --- the command --------------------------------------------------------------


def _args(target, **changes):
    values = {"target": str(target), "repository": REPOSITORY, "baseline": None,
              "digest_contract": 2}  # fmt: skip
    values.update(changes)
    return argparse.Namespace(**values)


def _run(monkeypatch, capsys, target, graph=None, environment=None, **changes):
    for name in ("GOVKIT_PDG_URL", "GOVKIT_PDG_SERVICE_TOKEN", "GOVKIT_PDG_SERVICE_CLIENT_ID",
                 "GOVKIT_PDG_SERVICE_CLIENT_SECRET", "GOVKIT_PDG_TOKEN_URL", "GOVKIT_PDG_SCOPE",
                 "GOVKIT_PDG_TOKEN"):  # fmt: skip
        monkeypatch.delenv(name, raising=False)
    settings = {"GOVKIT_PDG_URL": URL, "GOVKIT_PDG_SERVICE_TOKEN": TOKEN}
    for name, value in (settings if environment is None else environment).items():
        monkeypatch.setenv(name, value)
    if graph is not None:
        monkeypatch.setattr(bi, "_open", graph)
    with pytest.raises(SystemExit) as stopped:
        cmd_baseline.cmd_indexed(_args(target, **changes))
    captured = capsys.readouterr()
    return stopped.value.code, captured.out, captured.err


@pytest.fixture
def tagged(repo):  # noqa: F811
    _git(repo, "tag", TAG)
    return repo, _git(repo, "rev-parse", f"refs/tags/{TAG}^{{commit}}")


class TestCommand:
    def test_an_indexed_baseline_exits_0_and_states_the_version(self, tagged, monkeypatch, capsys):
        target, commit = tagged
        code, out, _ = _run(monkeypatch, capsys, target, _Graph([_baseline(commit=commit)]))
        assert code == 0
        assert TAG in out and commit[:12] in out
        assert "revision digest contract version 2" in out

    def test_the_nearest_baseline_tag_is_the_one_asked_about(self, tagged, monkeypatch, capsys):
        target, commit = tagged
        graph = _Graph([_baseline(commit=commit)])
        code, _, _ = _run(monkeypatch, capsys, target, graph)
        assert code == 0 and len(graph.calls) == 1

    def test_a_baseline_the_graph_does_not_hold_exits_1(self, tagged, monkeypatch, capsys):
        target, _ = tagged
        code, _, err = _run(monkeypatch, capsys, target, _Graph([]))
        assert code == 1
        assert "not-indexed" in err and "govkit baseline publish" in err

    def test_a_tag_indexed_at_another_commit_exits_1(self, tagged, monkeypatch, capsys):
        target, _ = tagged
        code, _, err = _run(monkeypatch, capsys, target, _Graph([_baseline(commit="b" * 40)]))
        assert code == 1 and "commit-differs" in err

    def test_another_digest_contract_version_exits_1(self, tagged, monkeypatch, capsys):
        target, commit = tagged
        graph = _Graph([_baseline(commit=commit, version=1)])
        code, _, err = _run(monkeypatch, capsys, target, graph)
        assert code == 1
        assert "digest-contract-differs" in err and "--digest-contract 1" in err

    def test_the_stated_digest_contract_version_is_the_one_compared(
        self, tagged, monkeypatch, capsys
    ):
        target, commit = tagged
        graph = _Graph([_baseline(commit=commit, version=1)])
        code, _, _ = _run(monkeypatch, capsys, target, graph, digest_contract=1)
        assert code == 0

    def test_a_partial_baseline_exits_1(self, tagged, monkeypatch, capsys):
        target, commit = tagged
        graph = _Graph([_baseline(commit=commit, partial=True)])
        code, _, err = _run(monkeypatch, capsys, target, graph)
        assert code == 1 and "partial" in err

    def test_no_baseline_tag_is_exit_2_and_asks_nothing(self, tmp_path, monkeypatch, capsys):
        _git(tmp_path, "init", "-q")
        (tmp_path / "README.md").write_text("x", encoding="utf-8")
        _commit(tmp_path, "first")
        graph = _Graph([_baseline()])
        code, _, err = _run(monkeypatch, capsys, tmp_path, graph)
        assert code == 2 and graph.calls == []
        assert "baseline" in err

    def test_no_settings_is_exit_2_and_asks_nothing(self, tagged, monkeypatch, capsys):
        target, _ = tagged
        graph = _Graph([_baseline()])
        code, _, err = _run(monkeypatch, capsys, target, graph, environment={})
        assert code == 2 and graph.calls == []
        assert "GOVKIT_PDG_URL" in err

    def test_the_read_only_token_is_not_used(self, tagged, monkeypatch, capsys):
        target, _ = tagged
        graph = _Graph([_baseline()])
        code, _, _ = _run(
            monkeypatch, capsys, target, graph,
            environment={"GOVKIT_PDG_URL": URL, "GOVKIT_PDG_TOKEN": "read-only"},
        )  # fmt: skip
        assert code == 2 and graph.calls == []

    def test_a_refusal_exits_1_with_its_code_only(self, tagged, monkeypatch, capsys):
        target, _ = tagged
        graph = _Graph(status=403, body={"detail": {"code": "INSUFFICIENT_SCOPE", "message": "secret words"}})
        code, out, err = _run(monkeypatch, capsys, target, graph)
        assert code == 1
        assert "403 INSUFFICIENT_SCOPE" in err
        assert "secret words" not in out + err and TOKEN not in out + err

    def test_no_answer_exits_3(self, tagged, monkeypatch, capsys):
        target, _ = tagged
        code, _, err = _run(monkeypatch, capsys, target, _Graph(status=502))
        assert code == 3 and "not known" in err

    def test_the_command_is_registered(self):
        parser = argparse.ArgumentParser()
        cmd_baseline.register(parser.add_subparsers(dest="command"))
        args = parser.parse_args(["baseline", "indexed", "--repository", REPOSITORY])
        assert args.func is cmd_baseline.cmd_indexed
        assert args.digest_contract == 2 and args.baseline is None
