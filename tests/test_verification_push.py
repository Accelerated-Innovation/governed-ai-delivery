"""`govkit verification-run push`: one explicit write to the Product Definition Graph.

The tests drive the client through its `opener` seam. No test opens a
connection, and nothing here shows that a real graph accepts a run.
"""

import http.client
import io
import json
import urllib.error
from pathlib import Path

import pytest

from cli import paths
from cli import verification_push as vp

EXAMPLE = paths.GOVERNANCE_DIR / "examples" / "verification-run" / "verification-run.json"
URL = "https://graph.example.invalid"
TOKEN = "service-token-value"


def _document() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


class _Response:
    def __init__(self, status: int, body) -> None:
        self.status = status
        self._body = body if isinstance(body, bytes) else json.dumps(body).encode()

    def read(self, limit=-1):
        return self._body if limit < 0 else self._body[:limit]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _Truncated(_Response):
    """A response whose body ends early, as a closed chunked response does."""

    def read(self, limit=-1):
        raise http.client.IncompleteRead(b"{")


class _Graph:
    """Stands in for the graph: records the call and answers as told."""

    def __init__(self, status=201, body=None, raises=None, version=3, health=None) -> None:
        self.status, self.body, self.raises, self.calls = status, body, raises, []
        # `version` is what /health reports (None leaves the field out, as an
        # older graph does); `health` replaces that answer altogether.
        self.version, self.health, self.reads = version, health, []

    def _health(self, request):
        self.reads.append(request)
        if isinstance(self.health, Exception):
            raise self.health
        if isinstance(self.health, int):
            raise urllib.error.HTTPError(request.full_url, self.health, "no", {}, io.BytesIO(b""))
        if self.health is not None:
            return _Response(200, self.health)
        data = {"status": "ok"}
        if self.version is not None:
            data["verification_run_contract_version"] = self.version
        return _Response(200, {"data": data})

    def __call__(self, request, timeout):
        if request.get_method() == "GET":
            return self._health(request)
        self.calls.append(request)
        if self.raises is not None:
            raise self.raises
        if self.status >= 300:
            raise urllib.error.HTTPError(
                request.full_url,
                self.status,
                "refused",
                {},
                io.BytesIO(json.dumps(self.body).encode()),
            )
        sent = json.loads(request.data)
        body = self.body if self.body is not None else {"data": {**sent, "schema_version": 1}}
        return _Response(self.status, body)


def _post(graph, request=None, url=URL, token=TOKEN):
    return vp.post(url, request or _document()["request"], token=token, opener=graph)


class TestPost:
    def test_the_request_is_posted_as_built_with_the_service_token(self):
        graph = _Graph()
        assert _post(graph) is True
        (call,) = graph.calls
        assert call.full_url == URL + "/v1/verification-runs"
        assert call.get_method() == "POST"
        assert json.loads(call.data) == _document()["request"]
        assert call.get_header("Authorization") == f"Bearer {TOKEN}"
        assert call.get_header("Content-type") == "application/json"

    def test_a_run_the_graph_already_holds_is_not_an_error(self):
        assert _post(_Graph(status=200)) is False

    def test_a_trailing_slash_in_the_address_is_dropped(self):
        graph = _Graph()
        _post(graph, url=URL + "/")
        assert graph.calls[0].full_url == URL + "/v1/verification-runs"

    @pytest.mark.parametrize(
        "status, body, code, names",
        [
            (404, {"error": {"code": "REQUIREMENT_NOT_FOUND", "details": {"requirement_ids": ["f#scenario:a"]}}}, "REQUIREMENT_NOT_FOUND", ("f#scenario:a",)),
            (409, {"error": {"code": "VERIFICATION_RUN_CONFLICT", "details": {"differing_keys": ["results"]}}}, "VERIFICATION_RUN_CONFLICT", ("results",)),
            (422, {"error": {"code": "VERIFICATION_REVISION_MISMATCH", "details": {"requirement_ids": ["f#scenario:a", "f#scenario:b"]}}}, "VERIFICATION_REVISION_MISMATCH", ("f#scenario:a", "f#scenario:b")),
            (413, {"error": {"code": "PAYLOAD_TOO_LARGE", "details": {"count": 6000}}}, "PAYLOAD_TOO_LARGE", ()),
            (403, {"detail": {"code": "INSUFFICIENT_SCOPE", "message": "Role 'service' required"}}, "INSUFFICIENT_SCOPE", ()),
            (401, {"detail": {"code": "INVALID_TOKEN"}}, "INVALID_TOKEN", ()),
            (400, "<html>proxy</html>", "UNSPECIFIED", ()),
        ],
    )  # fmt: skip
    def test_a_refusal_names_its_code_and_what_the_graph_named(self, status, body, code, names):
        with pytest.raises(vp.Refused) as refused:
            _post(_Graph(status=status, body=body))
        assert (refused.value.status, refused.value.code, refused.value.names) == (
            status, code, names,
        )  # fmt: skip

    def test_text_from_a_refusal_is_never_passed_on_as_it_came(self):
        body = {
            "error": {
                "code": "X\x1b[31m",
                "message": "secret detail",
                "details": {"requirement_ids": ["ok#scenario:a", "two words", 7, "a" * 201, "é"]},
            }
        }
        with pytest.raises(vp.Refused) as refused:
            _post(_Graph(status=422, body=body))
        assert refused.value.code == "UNSPECIFIED"
        assert refused.value.names == ("ok#scenario:a",)
        assert "secret" not in str(refused.value)

    def test_a_long_list_of_names_is_cut(self):
        ids = [f"f#scenario:s{n}" for n in range(500)]
        body = {"error": {"code": "REQUIREMENT_NOT_FOUND", "details": {"requirement_ids": ids}}}
        with pytest.raises(vp.Refused) as refused:
            _post(_Graph(status=404, body=body))
        assert len(refused.value.names) == 20

    @pytest.mark.parametrize("status", [500, 502, 503, 301, 302, 307, 308])
    def test_an_outage_or_a_redirect_is_no_answer(self, status):
        with pytest.raises(vp.Unanswered):
            _post(_Graph(status=status, body={}))

    @pytest.mark.parametrize(
        "error", [urllib.error.URLError("down"), TimeoutError(), ConnectionResetError()]
    )
    def test_a_graph_that_cannot_be_reached_is_no_answer(self, error):
        with pytest.raises(vp.Unanswered) as silent:
            _post(_Graph(raises=error))
        assert "down" not in str(silent.value)

    @pytest.mark.parametrize(
        "status, body",
        [
            (201, b"<html>signed in</html>"),
            (200, {"data": None}),
            (201, {"data": {"run_reference": "github:other"}}),
            (204, {}),
            (201, b"x" * (vp.MAX_RESPONSE_BYTES + 5)),
        ],
    )
    def test_a_success_that_is_not_the_stored_run_is_no_answer(self, status, body):
        with pytest.raises(vp.Unanswered):
            _post(_Graph(status=status, body=body))

    @pytest.mark.parametrize(
        "url",
        [
            "http://graph.example.invalid",
            "graph.example.invalid",
            "",
            "https://user:pw@graph.example.invalid",
            "https://graph.example.invalid?x=1",
            "https://graph.example.invalid#x",
            "https://graph.example.invalid:port",
            "https://graph.example.invalid/a b",
            "file:///etc/passwd",
        ],
    )
    def test_an_address_that_is_not_plain_https_sends_nothing(self, url):
        graph = _Graph()
        with pytest.raises(vp.PushError):
            _post(graph, url=url)
        assert graph.calls == []

    @pytest.mark.parametrize("token", ["", "two words", "line\nInjected: 1", "tab\t"])
    def test_a_token_that_could_break_the_header_sends_nothing(self, token):
        graph = _Graph()
        with pytest.raises(vp.PushError):
            _post(graph, token=token)
        assert graph.calls == []

    def test_a_success_cut_short_is_no_answer(self):
        def graph(request, timeout):
            return _Truncated(201, {})

        with pytest.raises(vp.Unanswered):
            _post(graph)

    @pytest.mark.parametrize(
        "error", [http.client.RemoteDisconnected("gone"), http.client.BadStatusLine("x")]
    )
    def test_a_broken_exchange_is_no_answer(self, error):
        with pytest.raises(vp.Unanswered):
            _post(_Graph(raises=error))

    def test_a_refusal_whose_body_is_cut_short_is_still_a_refusal(self):
        class Body(io.BytesIO):
            def read(self, *args):
                raise http.client.IncompleteRead(b"{")

        def graph(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 422, "refused", {}, Body())

        with pytest.raises(vp.Refused) as refused:
            _post(graph)
        assert (refused.value.status, refused.value.code) == (422, "UNSPECIFIED")

    @pytest.mark.parametrize(
        "name",
        [
            "::warning::graph-controlled",
            "f#scenario:a::error::x",
            "##vso[task.complete]",
            "##[error]x",
            "a=b",
            "a,b",
            "a%0Ab",
        ],
    )
    def test_a_name_that_could_be_a_log_command_is_dropped(self, name):
        body = {
            "error": {
                "code": name,
                "details": {"requirement_ids": [name, "07_f#scenario:ok-1", "f#evaluation:a_b.c"]},
            }
        }
        with pytest.raises(vp.Refused) as refused:
            _post(_Graph(status=404, body=body))
        assert refused.value.code == "UNSPECIFIED"
        assert refused.value.names == ("07_f#scenario:ok-1", "f#evaluation:a_b.c")

    def test_the_default_opener_does_not_follow_a_redirect(self):
        handler = vp._NoRedirect()
        assert (
            handler.redirect_request(None, None, 307, "", {}, "https://elsewhere.invalid") is None
        )


class TestAcceptedVersion:
    def test_the_graph_is_asked_on_its_health_route_without_the_token(self):
        graph = _Graph(version=2)
        assert vp.accepted_version(URL + "/", opener=graph) == 2
        (read,) = graph.reads
        assert read.full_url == URL + "/health" and read.get_method() == "GET"
        assert read.get_header("Authorization") is None and read.data is None
        assert graph.calls == []

    def test_a_body_without_the_field_means_version_1(self):
        assert vp.accepted_version(URL, opener=_Graph(version=None)) == 1

    def test_a_later_version_is_reported_as_it_is(self):
        assert vp.accepted_version(URL, opener=_Graph(version=3)) == 3

    @pytest.mark.parametrize(
        "health",
        [
            503, 404, 302,
            urllib.error.URLError("unreachable"), TimeoutError(),
            b"<html>proxy</html>", {"status": "ok"}, {"data": "ok"}, {"data": None}, [1],
            {"data": {"verification_run_contract_version": "2"}},
            {"data": {"verification_run_contract_version": True}},
            {"data": {"verification_run_contract_version": 0}},
            {"data": {"verification_run_contract_version": 2.0}},
        ],
    )  # fmt: skip
    def test_anything_else_is_no_answer(self, health):
        with pytest.raises(vp.Unanswered):
            vp.accepted_version(URL, opener=_Graph(health=health))

    def test_an_address_that_is_not_plain_https_is_not_asked(self):
        graph = _Graph()
        with pytest.raises(vp.PushError):
            vp.accepted_version("http://graph.example.invalid", opener=graph)
        assert graph.reads == []


class TestWithoutMeasurements:
    def test_every_measurement_is_removed_and_nothing_else(self):
        request = _document()["request"]
        assert any("measurement" in result for result in request["results"])
        plain = vp.without_measurements(request)
        assert all("measurement" not in result for result in plain["results"])
        for sent, built in zip(plain["results"], request["results"], strict=True):
            assert sent == {k: v for k, v in built.items() if k != "measurement"}
        assert {k: v for k, v in plain.items() if k != "results"} == {
            k: v for k, v in request.items() if k != "results"
        }

    def test_the_built_request_is_not_changed(self):
        request = _document()["request"]
        vp.without_measurements(request)
        assert request == _document()["request"]


class TestWithoutStatement:
    def test_the_definition_and_its_version_are_removed_and_nothing_else(self):
        request = _document()["request"]
        assert request["definition"] and request["revision_digest_contract_version"]
        plain = vp.without_statement(request)
        assert "definition" not in plain and "revision_digest_contract_version" not in plain
        assert plain == {
            k: v
            for k, v in request.items()
            if k not in ("definition", "revision_digest_contract_version")
        }

    def test_the_built_request_is_not_changed(self):
        request = _document()["request"]
        vp.without_statement(request)
        assert request == _document()["request"]

    def test_the_parts_of_a_refusal_about_the_definition_are_read_as_data(self):
        body = {
            "error": {
                "code": "VERIFICATION_DEFINITION_DRIFT",
                "details": {
                    "features": [
                        {"feature_id": "07_x", "added": ["07_x#scenario:a"], "revised": [],
                         "retired": ["07_x#scenario:b", "07_x#scenario:c"]},
                        {"feature_id": "::warning::x", "added": [], "revised": [], "retired": []},
                        "not a feature",
                    ],
                    "verification_run_contract_version": 3,
                },
            }
        }  # fmt: skip
        with pytest.raises(vp.Refused) as refused:
            _post(_Graph(status=422, body=body))
        assert refused.value.names == ("07_x: 1 added, 0 revised, 2 retired",)
        assert refused.value.accepts == 3 and refused.value.digest_version is None

    @pytest.mark.parametrize("stated", [True, "3", 0, 3.0, None, [3]])
    def test_a_version_that_is_not_a_whole_number_is_not_passed_on(self, stated):
        details = {
            "verification_run_contract_version": stated,
            "revision_digest_contract_version": stated,
        }
        body = {"error": {"code": "VERIFICATION_INVALID", "details": details}}
        with pytest.raises(vp.Refused) as refused:
            _post(_Graph(status=422, body=body))
        assert refused.value.accepts is None and refused.value.digest_version is None

    def test_the_fields_a_refusal_names_are_listed(self):
        details = {"fields": ["definition", "revision_digest_contract_version", "a b\n"]}
        body = {"error": {"code": "VERIFICATION_INVALID", "details": details}}
        with pytest.raises(vp.Refused) as refused:
            _post(_Graph(status=422, body=body))
        assert refused.value.names == ("definition", "revision_digest_contract_version")


AGENT_RUN = {
    "feature_id": "07_invoice_approval",
    "kind": "feature",
    "agent": "claude-code",
    "rounds": [{"round": 1, "state": "done", "reasons": []}],
    "stop": "done",
    "self_reported": True,
}


def _with_agent_runs(path: Path) -> dict:
    document = _document()
    document["request"]["agent_runs"] = [AGENT_RUN]
    path.write_text(json.dumps(document), encoding="utf-8")
    return document


class TestAgentRuns:
    def test_the_agent_runs_are_removed_and_nothing_else(self):
        request = {**_document()["request"], "agent_runs": [AGENT_RUN]}
        assert vp.without_agent_runs(request) == _document()["request"]
        assert request["agent_runs"] == [AGENT_RUN]

    def test_the_one_field_a_refusal_names_is_listed(self):
        body = {
            "error": {"code": "VERIFICATION_INVALID", "details": {"field": "agent_runs.stop"}}
        }
        with pytest.raises(vp.Refused) as refused:
            _post(_Graph(status=422, body=body))
        assert refused.value.names == ("agent_runs.stop",)

    def test_a_bound_a_refusal_names_is_listed_with_its_numbers(self):
        details = {"budget": "agent_runs.rounds.total", "count": 5004, "limit": 5000}
        body = {"error": {"code": "PAYLOAD_TOO_LARGE", "details": details}}
        with pytest.raises(vp.Refused) as refused:
            _post(_Graph(status=413, body=body))
        assert refused.value.names == ("agent_runs.rounds.total: 5004, over the limit of 5000",)

    @pytest.mark.parametrize(
        "details",
        [
            {"budget": "a b\n::warning::", "count": 1, "limit": 1},
            {"budget": "results", "count": "many", "limit": 5000},
            {"budget": "results", "count": True, "limit": 5000},
            {"field": ["agent_runs.stop"]},
            {"field": "line one\nline two"},
        ],
    )
    def test_details_that_are_not_what_was_expected_are_not_printed(self, details):
        body = {"error": {"code": "PAYLOAD_TOO_LARGE", "details": details}}
        with pytest.raises(vp.Refused) as refused:
            _post(_Graph(status=413, body=body))
        assert refused.value.names == ()


class TestReadRun:
    def test_the_bundled_example_is_read(self, tmp_path):
        path = tmp_path / "run.json"
        path.write_bytes(EXAMPLE.read_bytes())
        assert vp.read_run(path) == _document()

    @pytest.mark.parametrize(
        "content",
        [b"not json", b"[]", b"{}", json.dumps({"request": {"run_reference": "x"}}).encode()],
    )
    def test_anything_else_is_refused(self, tmp_path, content):
        path = tmp_path / "run.json"
        path.write_bytes(content)
        with pytest.raises(vp.PushError):
            vp.read_run(path)

    def test_a_request_with_a_key_the_graph_does_not_accept_is_refused(self, tmp_path):
        document = _document()
        document["request"]["results"][0]["title"] = "A scenario title"
        path = tmp_path / "run.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        with pytest.raises(vp.PushError):
            vp.read_run(path)

    def test_a_missing_file_a_link_and_a_large_file_are_refused(self, tmp_path):
        real = tmp_path / "run.json"
        real.write_bytes(EXAMPLE.read_bytes())
        link = tmp_path / "link.json"
        link.symlink_to(real)
        large = tmp_path / "large.json"
        large.write_bytes(b" " * (vp.MAX_DOCUMENT_BYTES + 1))
        for path in (tmp_path / "none.json", link, large, tmp_path):
            with pytest.raises(vp.PushError):
                vp.read_run(path)


def _run(monkeypatch, capsys, path: Path, graph=None, url=URL, token=TOKEN, **settings):
    from cli import govkit, pdg_signin

    names = pdg_signin.SERVICE
    cleared = dict.fromkeys(
        (names.client_id, names.client_secret, pdg_signin.TOKEN_URL_ENV, pdg_signin.SCOPE_ENV)
    )
    for name, value in ((vp.URL_ENV, url), (vp.TOKEN_ENV, token), *{**cleared, **settings}.items()):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    graph = graph or _Graph()
    monkeypatch.setattr(vp, "_open", graph)
    monkeypatch.setattr("sys.argv", ["govkit", "verification-run", "push", "--run", str(path)])
    with pytest.raises(SystemExit) as stopped:
        govkit.main()
    captured = capsys.readouterr()
    return stopped.value.code, captured.out, captured.err, graph


@pytest.fixture
def run(tmp_path) -> Path:
    path = tmp_path / "run.json"
    path.write_bytes(EXAMPLE.read_bytes())
    return path


class TestCommand:
    def test_a_recorded_run_exits_0(self, run, monkeypatch, capsys):
        code, out, _, graph = _run(monkeypatch, capsys, run)
        assert code == 0 and len(graph.calls) == 1
        assert "recorded run github:1234567890-1 with 5 result(s)" in out

    def test_a_run_already_held_exits_0(self, run, monkeypatch, capsys):
        code, out, _, _ = _run(monkeypatch, capsys, run, _Graph(status=200))
        assert code == 0 and "already held" in out

    def test_a_run_with_scores_asks_what_the_graph_accepts_first(self, run, monkeypatch, capsys):
        code, out, _, graph = _run(monkeypatch, capsys, run, _Graph(version=3))
        assert code == 0 and len(graph.reads) == 1
        assert json.loads(graph.calls[0].data) == _document()["request"]
        assert "accepts no score" not in out and "stated definition" not in out

    @pytest.mark.parametrize("version", [1, None])
    def test_a_graph_that_accepts_no_score_gets_the_outcomes_only(
        self, run, monkeypatch, capsys, version
    ):
        code, out, _, graph = _run(monkeypatch, capsys, run, _Graph(version=version))
        assert code == 0
        sent = json.loads(graph.calls[0].data)
        assert sent == vp.without_measurements(vp.without_statement(_document()["request"]))
        assert "measurement" not in graph.calls[0].data.decode()
        assert "contract version 1, which accepts no score" in out
        assert "recorded run github:1234567890-1 with 5 result(s)" in out

    def test_a_run_with_no_score_and_no_stated_definition_does_not_ask(
        self, run, monkeypatch, capsys
    ):
        document = _document()
        document["request"] = vp.without_measurements(vp.without_statement(document["request"]))
        document["contract_version"] = 1
        run.write_text(json.dumps(document), encoding="utf-8")
        code, _, _, graph = _run(monkeypatch, capsys, run, _Graph(health=503))
        assert code == 0 and graph.reads == [] and len(graph.calls) == 1

    def test_the_request_decides_and_not_the_version_the_document_states(
        self, run, monkeypatch, capsys
    ):
        document = _document()
        document["contract_version"] = 1
        run.write_text(json.dumps(document), encoding="utf-8")
        code, out, _, graph = _run(monkeypatch, capsys, run, _Graph(version=1))
        assert code == 0 and len(graph.reads) == 1
        assert "measurement" not in graph.calls[0].data.decode()

    def test_a_run_built_before_scores_were_sent_is_still_posted(self, run, monkeypatch, capsys):
        document = _document()
        document["request"] = vp.without_measurements(vp.without_statement(document["request"]))
        document["contract_version"] = 1
        del document["scores_left_out"], document["summary"]["scores"]
        del document["summary"]["definition"]
        del document["revision_digest_contract_version"]
        run.write_text(json.dumps(document), encoding="utf-8")
        code, _, _, graph = _run(monkeypatch, capsys, run)
        assert code == 0 and graph.reads == [] and len(graph.calls) == 1

    def test_a_run_that_states_its_definition_asks_even_without_a_score(
        self, run, monkeypatch, capsys
    ):
        document = _document()
        document["request"] = vp.without_measurements(document["request"])
        run.write_text(json.dumps(document), encoding="utf-8")
        code, out, _, graph = _run(monkeypatch, capsys, run, _Graph(version=3))
        assert code == 0 and len(graph.reads) == 1
        assert json.loads(graph.calls[0].data) == document["request"]
        assert "stated definition" not in out

    def test_a_graph_before_version_3_gets_the_run_without_its_definition(
        self, run, monkeypatch, capsys
    ):
        code, out, _, graph = _run(monkeypatch, capsys, run, _Graph(version=2))
        assert code == 0
        sent = json.loads(graph.calls[0].data)
        # The scores stay: version 2 accepts them.
        assert sent == vp.without_statement(_document()["request"])
        assert any("measurement" in result for result in sent["results"])
        assert "contract version 2, which takes no stated definition" in out
        assert "accepts no score" not in out

    def test_a_run_built_before_the_definition_was_stated_is_refused_by_a_newer_graph(
        self, run, monkeypatch, capsys
    ):
        document = _document()
        document["request"] = vp.without_statement(document["request"])
        document["contract_version"] = 2
        del document["summary"]["definition"]
        run.write_text(json.dumps(document), encoding="utf-8")
        details = {
            "fields": ["definition", "revision_digest_contract_version"],
            "verification_run_contract_version": 3,
        }
        body = {"error": {"code": "VERIFICATION_INVALID", "details": details}}
        code, _, err, graph = _run(monkeypatch, capsys, run, _Graph(status=422, body=body))
        assert code == 1 and len(graph.calls) == 1
        assert "422 VERIFICATION_INVALID" in err and "  definition" in err
        assert "states no definition" in err and "Build it again" in err

    def test_a_refusal_for_another_field_says_nothing_of_a_missing_definition(
        self, run, monkeypatch, capsys
    ):
        document = _document()
        document["request"] = vp.without_statement(document["request"])
        del document["summary"]["definition"]
        run.write_text(json.dumps(document), encoding="utf-8")
        body = {"error": {"code": "VERIFICATION_INVALID", "details": {"fields": ["executed_at"]}}}
        code, _, err, _ = _run(monkeypatch, capsys, run, _Graph(status=422, body=body))
        assert code == 1 and "  executed_at" in err
        assert "states no definition" not in err

    def test_a_definition_the_graph_does_not_hold_names_each_feature(
        self, run, monkeypatch, capsys
    ):
        features = [
            {"feature_id": "07_invoice_approval", "added": ["07_invoice_approval#scenario:n"],
             "revised": [], "retired": []}
        ]  # fmt: skip
        body = {
            "error": {
                "code": "VERIFICATION_DEFINITION_DRIFT",
                "message": "private text",
                "details": {"features": features},
            }
        }
        code, out, err, _ = _run(monkeypatch, capsys, run, _Graph(status=422, body=body))
        assert code == 1 and out == ""
        assert "422 VERIFICATION_DEFINITION_DRIFT" in err and "private text" not in err
        assert "07_invoice_approval: 1 added, 0 revised, 0 retired" in err
        assert "govkit baseline publish" in err and "--digest-contract" not in err

    def test_another_digest_contract_version_names_the_baselines(self, run, monkeypatch, capsys):
        details = {"revision_digest_contract_version": 1}
        body = {"error": {"code": "VERIFICATION_DIGEST_CONTRACT_MISMATCH", "details": details}}
        code, _, err, _ = _run(monkeypatch, capsys, run, _Graph(status=422, body=body))
        assert code == 1
        assert "digest contract version 2" in err and "--digest-contract 1" in err

    def test_a_refusal_from_a_graph_on_another_version_says_to_push_again(
        self, run, monkeypatch, capsys
    ):
        # During a deploy the health answer and the refusal can come from two versions.
        details = {"verification_run_contract_version": 2}
        body = {"error": {"code": "REQUEST_INVALID", "details": details}}
        code, _, err, graph = _run(
            monkeypatch, capsys, run, _Graph(status=422, body=body, version=3)
        )
        assert code == 1 and len(graph.calls) == 1
        assert "reported version 3" in err and "refusal states version 2" in err
        assert "Push the same run again" in err

    def test_a_refusal_on_the_version_the_graph_reported_says_nothing_of_a_deploy(
        self, run, monkeypatch, capsys
    ):
        details = {"verification_run_contract_version": 3}
        body = {"error": {"code": "VERIFICATION_INVALID", "details": details}}
        _, _, err, _ = _run(monkeypatch, capsys, run, _Graph(status=422, body=body, version=3))
        assert "Push the same run again" not in err

    @pytest.mark.parametrize("health", [503, urllib.error.URLError("unreachable"), b"<html>"])
    def test_no_answer_about_what_the_graph_accepts_sends_nothing(
        self, run, monkeypatch, capsys, health
    ):
        code, out, err, graph = _run(monkeypatch, capsys, run, _Graph(health=health))
        assert code == 3 and graph.calls == [] and out == ""
        assert "was not sent" in err and TOKEN not in err

    def test_a_token_that_is_not_one_asks_nothing(self, run, monkeypatch, capsys):
        code, _, _, graph = _run(monkeypatch, capsys, run, token="two words")
        assert code == 2 and graph.reads == [] and graph.calls == []

    def test_only_the_request_is_sent(self, run, monkeypatch, capsys):
        _, _, _, graph = _run(monkeypatch, capsys, run)
        sent = graph.calls[0].data.decode()
        assert json.loads(sent) == _document()["request"]
        assert "left_out" not in sent and "no-result" not in sent

    def test_nothing_to_send_passes_and_sends_nothing(self, run, monkeypatch, capsys):
        document = _document()
        document["request"] = None
        document["summary"]["sent"] = 0
        run.write_text(json.dumps(document), encoding="utf-8")
        # Even with no address or token: there is nothing to configure a send for.
        code, out, _, graph = _run(monkeypatch, capsys, run, url=None, token=None)
        assert code == 0 and graph.calls == []
        assert "Nothing was sent to the graph." in out and "left out: no-result" in out

    def test_a_refusal_exits_1_and_names_what_the_graph_named(self, run, monkeypatch, capsys):
        body = {
            "error": {
                "code": "VERIFICATION_REVISION_MISMATCH",
                "message": "private text",
                "details": {"requirement_ids": ["07_invoice_approval#scenario:x"]},
            }
        }
        code, out, err, _ = _run(monkeypatch, capsys, run, _Graph(status=422, body=body))
        assert code == 1 and out == ""
        assert "422 VERIFICATION_REVISION_MISMATCH" in err
        assert "07_invoice_approval#scenario:x" in err and "private text" not in err

    @pytest.mark.parametrize("stated, shown", [(2, 2), (1, 1), (None, 1)])
    def test_a_revision_mismatch_points_at_the_baselines_digest_contract(
        self, run, monkeypatch, capsys, stated, shown
    ):
        document = _document()
        document.pop("revision_digest_contract_version", None)
        if stated is not None:
            document["revision_digest_contract_version"] = stated
        run.write_text(json.dumps(document), encoding="utf-8")
        body = {"error": {"code": "VERIFICATION_REVISION_MISMATCH", "details": {}}}
        code, _, err, _ = _run(monkeypatch, capsys, run, _Graph(status=422, body=body))
        assert code == 1
        assert f"built under version {shown}" in err and "--digest-contract" in err

    def test_another_refusal_says_nothing_about_the_digest_contract(self, run, monkeypatch, capsys):
        body = {"error": {"code": "VERIFICATION_UNKNOWN_REQUIREMENT", "details": {}}}
        code, _, err, _ = _run(monkeypatch, capsys, run, _Graph(status=422, body=body))
        assert code == 1 and "--digest-contract" not in err

    def test_no_answer_exits_3(self, run, monkeypatch, capsys):
        code, _, err, _ = _run(monkeypatch, capsys, run, _Graph(status=503, body={}))
        assert code == 3 and "sending the same run again is safe" in err

    @pytest.mark.parametrize("missing", ["url", "token"])
    def test_without_an_address_or_a_token_nothing_is_sent(self, run, monkeypatch, capsys, missing):
        code, _, err, graph = _run(monkeypatch, capsys, run, **{missing: None})
        assert code == 2 and graph.calls == []
        assert vp.URL_ENV in err and vp.TOKEN_ENV in err

    def test_a_file_that_is_not_a_run_exits_2(self, run, monkeypatch, capsys):
        run.write_text("{}", encoding="utf-8")
        code, _, _, graph = _run(monkeypatch, capsys, run)
        assert code == 2 and graph.calls == []

    def test_the_token_is_never_printed(self, run, monkeypatch, capsys):
        for graph in (_Graph(), _Graph(status=403, body={}), _Graph(status=500, body={})):
            _, out, err, _ = _run(monkeypatch, capsys, run, graph)
            assert TOKEN not in out + err

    def test_the_token_is_not_the_read_only_credential(self):
        from cli import cmd_verify_authority

        assert vp.TOKEN_ENV != cmd_verify_authority.TOKEN_ENV
        assert vp.URL_ENV == cmd_verify_authority.URL_ENV


# ---------------------------------------------------------------------------
# Signing in with client credentials (B2, #308)
# ---------------------------------------------------------------------------

ISSUER = "https://id.example.invalid/realms/acme"
TOKEN_URL = ISSUER + "/protocol/openid-connect/token"
CLIENT_ID, CLIENT_SECRET, ISSUED = "pipeline", "client-secret-value", "issued.access.token"


class _SignedIn(_Graph):
    """The graph, its sign-in metadata and an identity provider."""

    def __init__(self, token=None, metadata=None, **graph) -> None:
        super().__init__(**graph)
        self.sign_ins = []
        self.token = (
            token if token is not None else {"access_token": ISSUED, "token_type": "Bearer"}
        )
        self.metadata = metadata

    def __call__(self, request, timeout):
        url = request.full_url
        if "/.well-known/oauth-protected-resource" in url:
            if isinstance(self.metadata, int):
                raise urllib.error.HTTPError(url, self.metadata, "no", {}, io.BytesIO(b""))
            return _Response(200, {"authorization_servers": [ISSUER]})
        if url == ISSUER + "/.well-known/openid-configuration":
            return _Response(200, {"issuer": ISSUER, "token_endpoint": TOKEN_URL})
        if url == TOKEN_URL:
            self.sign_ins.append(request)
            if isinstance(self.token, Exception):
                raise self.token
            if isinstance(self.token, tuple):
                status, body = self.token
                raise urllib.error.HTTPError(
                    url, status, "no", {}, io.BytesIO(json.dumps(body).encode())
                )
            return _Response(200, self.token)
        return super().__call__(request, timeout)


def _signed(monkeypatch, capsys, path, graph=None, **settings):
    from cli import pdg_signin

    names = pdg_signin.SERVICE
    given = {names.client_id: CLIENT_ID, names.client_secret: CLIENT_SECRET, **settings}
    return _run(monkeypatch, capsys, path, graph or _SignedIn(), token=None, **given)


class TestCommandSignIn:
    def test_client_credentials_sign_in_and_the_run_is_posted_with_the_issued_token(
        self, run, monkeypatch, capsys
    ):
        code, out, _, graph = _signed(monkeypatch, capsys, run)
        assert code == 0 and "recorded run" in out
        (post,) = graph.calls
        assert post.get_header("Authorization") == f"Bearer {ISSUED}"
        assert len(graph.sign_ins) == 1

    def test_the_client_secret_goes_to_the_identity_provider_and_never_to_the_graph(
        self, run, monkeypatch, capsys
    ):
        _, _, _, graph = _signed(monkeypatch, capsys, run)
        for call in graph.calls + graph.reads:
            held = json.dumps(dict(call.header_items())) + (call.data or b"").decode()
            assert CLIENT_SECRET not in held and CLIENT_SECRET not in call.full_url

    def test_nothing_is_signed_in_to_until_the_graph_said_what_it_accepts(
        self, run, monkeypatch, capsys
    ):
        code, _, _, graph = _signed(monkeypatch, capsys, run, _SignedIn(health=503))
        assert code == 3 and graph.sign_ins == [] and graph.calls == []

    def test_nothing_to_send_signs_in_to_nothing(self, run, monkeypatch, capsys):
        document = _document()
        document["request"] = None
        document["summary"]["sent"] = 0
        run.write_text(json.dumps(document), encoding="utf-8")
        code, _, _, graph = _signed(monkeypatch, capsys, run)
        assert code == 0 and graph.sign_ins == [] and graph.calls == []

    def test_a_wrong_graph_address_exits_2_before_any_sign_in(self, run, monkeypatch, capsys):
        from cli import pdg_signin

        # A run without a score reads no /health, so nothing else checks the
        # address before the credentials would be exchanged.
        document = json.loads(run.read_text(encoding="utf-8"))
        for result in document["request"]["results"]:
            result.pop("measurement", None)
        run.write_text(json.dumps(document), encoding="utf-8")
        code, _, err, graph = _signed(
            monkeypatch,
            capsys,
            run,
            url="http://graph.example.invalid",
            **{pdg_signin.TOKEN_URL_ENV: TOKEN_URL},
        )
        assert code == 2 and vp.URL_ENV in err
        assert graph.sign_ins == [] and graph.calls == [] and graph.reads == []

    def test_a_refused_sign_in_exits_1_and_posts_nothing(self, run, monkeypatch, capsys):
        refusal = (401, {"error": "invalid_client", "error_description": "private text"})
        code, _, err, graph = _signed(monkeypatch, capsys, run, _SignedIn(token=refusal))
        assert code == 1 and graph.calls == []
        assert "401 invalid_client" in err and "was not sent" in err
        assert "private text" not in err

    def test_an_identity_provider_that_does_not_answer_exits_3_and_posts_nothing(
        self, run, monkeypatch, capsys
    ):
        code, _, err, graph = _signed(
            monkeypatch, capsys, run, _SignedIn(token=TimeoutError("timed out"))
        )
        assert code == 3 and graph.calls == []
        assert "was not sent" in err and "signing in" in err

    def test_a_graph_that_names_no_identity_provider_exits_2(self, run, monkeypatch, capsys):
        from cli import pdg_signin

        code, _, err, graph = _signed(monkeypatch, capsys, run, _SignedIn(metadata=404))
        assert code == 2 and graph.calls == [] and graph.sign_ins == []
        assert pdg_signin.TOKEN_URL_ENV in err

    def test_a_token_and_client_credentials_together_exit_2_and_ask_nothing(
        self, run, monkeypatch, capsys
    ):
        code, _, err, graph = _signed(monkeypatch, capsys, run, **{vp.TOKEN_ENV: TOKEN})
        assert code == 2 and "not both" in err
        assert graph.calls == [] and graph.reads == [] and graph.sign_ins == []

    def test_half_of_the_client_credentials_exits_2(self, run, monkeypatch, capsys):
        from cli import pdg_signin

        missing = pdg_signin.SERVICE.client_secret
        code, _, err, graph = _signed(monkeypatch, capsys, run, **{missing: None})
        assert code == 2 and missing in err and graph.reads == []

    def test_with_no_credential_the_message_names_both_ways(self, run, monkeypatch, capsys):
        from cli import pdg_signin

        code, _, err, _ = _run(monkeypatch, capsys, run, token=None)
        assert code == 2
        for name in (vp.URL_ENV, vp.TOKEN_ENV, *pdg_signin.SERVICE.__dict__.values()):
            assert name in err

    def test_no_secret_or_token_is_ever_printed(self, run, monkeypatch, capsys):
        for graph in (
            _SignedIn(),
            _SignedIn(token=(401, {"error": CLIENT_SECRET})),
            _SignedIn(token=TimeoutError()),
            _SignedIn(status=403, body={}),
            _SignedIn(status=500, body={}),
        ):
            _, out, err, _ = _signed(monkeypatch, capsys, run, graph)
            assert CLIENT_SECRET not in out + err and ISSUED not in out + err

    def test_the_service_names_are_the_ones_the_command_reads(self):
        from cli import pdg_signin

        assert pdg_signin.SERVICE.token == vp.TOKEN_ENV

class TestCommandAgentRuns:
    def test_the_agent_runs_are_sent_and_counted(self, run, monkeypatch, capsys):
        document = _with_agent_runs(run)
        code, out, _, graph = _run(monkeypatch, capsys, run, _Graph(version=3))
        assert code == 0
        assert json.loads(graph.calls[0].data) == document["request"]
        assert "with 5 result(s) and 1 self-reported agent run(s)" in out

    def test_a_run_without_agent_runs_says_nothing_of_them(self, run, monkeypatch, capsys):
        _, out, _, _ = _run(monkeypatch, capsys, run, _Graph(version=3))
        assert "agent run" not in out

    def test_a_graph_before_version_3_gets_the_run_without_them(self, run, monkeypatch, capsys):
        _with_agent_runs(run)
        code, out, _, graph = _run(monkeypatch, capsys, run, _Graph(version=2))
        assert code == 0
        sent = json.loads(graph.calls[0].data)
        assert "agent_runs" not in sent and "definition" not in sent
        assert "which takes no agent runs. The run is sent without them." in out
        assert "agent run(s)" not in out.split("recorded run")[1]

    def test_a_refusal_that_names_the_agent_runs_says_how_to_send_the_results_alone(
        self, run, monkeypatch, capsys
    ):
        _with_agent_runs(run)
        body = {
            "error": {"code": "VERIFICATION_INVALID", "details": {"field": "agent_runs.agent"}}
        }
        code, _, err, _ = _run(monkeypatch, capsys, run, _Graph(status=422, body=body))
        assert code == 1
        assert "agent_runs.agent" in err
        assert "build the run again without --run-record" in err

    def test_another_refusal_says_nothing_of_the_agent_runs(self, run, monkeypatch, capsys):
        _with_agent_runs(run)
        body = {"error": {"code": "VERIFICATION_RUN_CONFLICT", "details": {"differing_keys": ["results"]}}}  # fmt: skip
        code, _, err, _ = _run(monkeypatch, capsys, run, _Graph(status=409, body=body))
        assert code == 1 and "--run-record" not in err
