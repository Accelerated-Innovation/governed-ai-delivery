"""One transport for every call to the Product Definition Graph (B2, #308).

The tests drive it through the `opener` seam. No test opens a connection.
"""

import http.client
import io
import urllib.error
import urllib.request

import pytest

from cli import pdg_transport as transport

URL = "https://graph.example.invalid"


class _Response:
    def __init__(self, status: int, body: bytes) -> None:
        self.status, self._body = status, body

    def read(self, limit=-1):
        return self._body if limit < 0 else self._body[:limit]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _answers(status=200, body=b"{}", raises=None, calls=None):
    def opener(request, timeout):
        if calls is not None:
            calls.append((request, timeout))
        if raises is not None:
            raise raises
        if status >= 300:
            raise urllib.error.HTTPError(request.full_url, status, "no", {}, io.BytesIO(body))
        return _Response(status, body)

    return opener


def _request(url=URL + "/v1/thing"):
    return urllib.request.Request(url, method="GET")  # noqa: S310 - never opened


class TestAddress:
    def test_a_route_is_joined_to_the_address(self):
        assert transport.address(URL + "/", "/health", name="X") == URL + "/health"

    @pytest.mark.parametrize(
        "stated",
        [
            "http://graph.example.invalid",
            "graph.example.invalid",
            "",
            None,
            "https://",
            "https://user:secret@graph.example.invalid",
            "https://graph.example.invalid?next=1",
            "https://graph.example.invalid#part",
            "https://graph.example.invalid:port",
            "https://graph.example.invalid/a b",
            "https://graph.example.invalid/\n",
        ],
    )
    def test_anything_but_a_plain_https_address_is_refused(self, stated):
        with pytest.raises(transport.AddressError) as refused:
            transport.address(stated, "/health", name="THE_SETTING")
        # The setting is named. The value is not echoed: it may hold a credential.
        assert "THE_SETTING" in str(refused.value)
        assert "secret" not in str(refused.value)

    def test_an_address_error_is_a_value_error(self):
        assert issubclass(transport.AddressError, ValueError)


class TestSend:
    def test_a_success_returns_the_status_and_the_body(self):
        calls = []
        answer = transport.send(_request(), timeout=7, opener=_answers(201, b"body", calls=calls))
        assert answer == (201, b"body")
        assert calls[0][1] == 7

    @pytest.mark.parametrize("status", [400, 401, 403, 404, 409, 422, 429])
    def test_a_4xx_is_a_refusal_that_keeps_its_body(self, status):
        with pytest.raises(transport.Refused) as refused:
            transport.send(_request(), opener=_answers(status, b'{"error": {}}'))
        assert refused.value.status == status
        assert refused.value.raw == b'{"error": {}}'

    def test_a_refusal_whose_body_cannot_be_read_is_still_a_refusal(self):
        class _Broken(io.BytesIO):
            def read(self, *a):
                raise http.client.IncompleteRead(b"")

        def opener(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 422, "no", {}, _Broken())

        with pytest.raises(transport.Refused) as refused:
            transport.send(_request(), opener=opener)
        assert refused.value.raw == b""

    @pytest.mark.parametrize("status", [500, 502, 503, 504])
    def test_a_5xx_is_no_answer(self, status):
        with pytest.raises(transport.Unanswered) as silent:
            transport.send(_request(), opener=_answers(status))
        assert silent.value.status == status
        assert str(silent.value) == f"the graph answered {status}"

    @pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
    def test_a_redirect_is_no_answer_and_is_not_followed(self, status):
        calls = []
        with pytest.raises(transport.Unanswered) as silent:
            transport.send(_request(), opener=_answers(status, calls=calls))
        assert len(calls) == 1
        assert "it was not followed" in str(silent.value)

    @pytest.mark.parametrize(
        "error",
        [
            urllib.error.URLError("no route"),
            TimeoutError("timed out"),
            ConnectionResetError("reset"),
            http.client.IncompleteRead(b"{"),
        ],
    )
    def test_silence_is_no_answer_and_names_only_the_kind(self, error):
        with pytest.raises(transport.Unanswered) as silent:
            transport.send(_request(), opener=_answers(raises=error))
        assert str(silent.value) == f"the graph could not be reached: {type(error).__name__}"
        assert silent.value.status is None
        # Kept for a caller that words its own message. Never response text.
        assert silent.value.error is error

    def test_a_body_cut_short_is_no_answer(self):
        class _Truncated(_Response):
            def read(self, limit=-1):
                raise http.client.IncompleteRead(b"{")

        with pytest.raises(transport.Unanswered):
            transport.send(_request(), opener=lambda request, timeout: _Truncated(200, b""))

    def test_a_body_over_the_limit_is_no_answer(self):
        big = b"x" * (transport.MAX_RESPONSE_BYTES + 1)
        with pytest.raises(transport.Unanswered) as silent:
            transport.send(_request(), opener=_answers(200, big))
        assert "larger" in str(silent.value)

    def test_a_refusal_body_is_cut_at_the_limit(self):
        big = b"x" * (transport.MAX_RESPONSE_BYTES + 10)
        with pytest.raises(transport.Refused) as refused:
            transport.send(_request(), opener=_answers(422, big))
        assert len(refused.value.raw) == transport.MAX_RESPONSE_BYTES

    def test_a_request_that_is_not_https_is_never_opened(self):
        calls = []
        with pytest.raises(transport.AddressError):
            transport.send(
                _request("http://graph.example.invalid/v1/thing"), opener=_answers(calls=calls)
            )
        assert calls == []

    def test_the_default_opener_does_not_follow_a_redirect(self):
        handler = transport._NoRedirect()
        assert handler.redirect_request(None, None, 302, "Found", {}, URL + "/elsewhere") is None

    def test_a_redirect_the_default_opener_refused_arrives_as_its_status(self):
        # urllib raises the 3xx as an HTTPError once the handler declines it.
        with pytest.raises(transport.Unanswered) as silent:
            transport.send(_request(), opener=_answers(302))
        assert silent.value.status == 302


class TestData:
    def test_the_published_envelope_gives_its_data(self):
        assert transport.data(b'{"data": {"a": 1}, "error": null}') == {"a": 1}

    @pytest.mark.parametrize(
        "raw",
        [b"<html>Bad gateway</html>", b"[]", b'{"error": null}', b"", b'"data"', b"\xff"],
    )
    def test_anything_else_is_no_answer(self, raw):
        with pytest.raises(transport.Unanswered) as silent:
            transport.data(raw)
        assert "published envelope" in str(silent.value)

    def test_deep_nesting_is_no_answer(self):
        with pytest.raises(transport.Unanswered):
            transport.data(b"[" * 100_000)


class TestPlain:
    @pytest.mark.parametrize("value", ["REVISION_MISMATCH", "invalid_client", "a.b#c:d/e-f"])
    def test_an_identifier_is_kept(self, value):
        assert transport.plain(value) == value

    @pytest.mark.parametrize(
        "value",
        [
            "::error::stop",
            "##vso[task.complete]",
            "two words",
            "line\nbreak",
            "x" * 201,
            "",
            7,
            None,
            ["a"],
        ],
    )
    def test_anything_else_is_dropped(self, value):
        assert transport.plain(value) is None
