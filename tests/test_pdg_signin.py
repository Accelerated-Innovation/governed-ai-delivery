"""A fresh token from client credentials, for calls to the Product Definition Graph (B2, #308).

The tests drive the sign-in through the `opener` seam with a stand-in for the
graph and its identity provider. No test opens a connection, and nothing here
shows that a real identity provider accepts the exchange.
"""

import base64
import io
import json
import urllib.error
import urllib.parse

import pytest

from cli import pdg_signin as signin
from cli import pdg_transport

GRAPH = "https://graph.example.invalid"
ISSUER = "https://id.example.invalid/realms/acme"
TOKEN_URL = ISSUER + "/protocol/openid-connect/token"
CLIENT, SECRET, ISSUED = "pipeline", "s3cr3t/+ value", "issued.access.token"
NAMES = signin.SERVICE


class _Response:
    def __init__(self, status, body) -> None:
        self.status = status
        self._body = body if isinstance(body, bytes) else json.dumps(body).encode()

    def read(self, limit=-1):
        return self._body if limit < 0 else self._body[:limit]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _World:
    """The graph's metadata route and an identity provider, answering as told."""

    def __init__(self, **changes) -> None:
        self.calls = []
        self.metadata = {"resource": GRAPH + "/mcp", "authorization_servers": [ISSUER]}
        self.discovery = {"issuer": ISSUER, "token_endpoint": TOKEN_URL}
        self.token = {"access_token": ISSUED, "token_type": "Bearer", "expires_in": 300}
        self.oidc_status = 200
        self.__dict__.update(changes)

    def _answer(self, request, held):
        if isinstance(held, Exception):
            raise held
        if isinstance(held, int):
            raise urllib.error.HTTPError(request.full_url, held, "no", {}, io.BytesIO(b"{}"))
        if isinstance(held, tuple):
            status, body = held
            raise urllib.error.HTTPError(
                request.full_url, status, "no", {}, io.BytesIO(json.dumps(body).encode())
            )
        return _Response(200, held)

    def __call__(self, request, timeout):
        self.calls.append(request)
        url = request.full_url
        if url == GRAPH + signin.METADATA_ROUTE:
            return self._answer(request, self.metadata)
        if url == ISSUER + "/.well-known/openid-configuration":
            if self.oidc_status != 200:
                return self._answer(request, self.oidc_status)
            return self._answer(request, self.discovery)
        if url == "https://id.example.invalid/.well-known/oauth-authorization-server/realms/acme":
            return self._answer(request, self.discovery)
        if request.get_method() == "POST":
            return self._answer(request, self.token)
        raise AssertionError(f"unexpected call to {url}")

    @property
    def posts(self):
        return [call for call in self.calls if call.get_method() == "POST"]


def _environment(**changes):
    environment = {NAMES.client_id: CLIENT, NAMES.client_secret: SECRET}
    environment.update(changes)
    return {name: value for name, value in environment.items() if value is not None}


def _token(world=None, **changes):
    world = world or _World()
    return signin.token(GRAPH, NAMES, _environment(**changes), opener=world), world


class TestWhatIsConfigured:
    def test_a_token_given_directly_is_used_as_it_is(self):
        world = _World()
        environment = {NAMES.token: "given-token"}
        assert signin.token(GRAPH, NAMES, environment, opener=world) == "given-token"
        assert world.calls == []

    def test_client_credentials_are_exchanged(self):
        token, world = _token()
        assert token == ISSUED
        assert len(world.posts) == 1

    def test_nothing_configured_is_a_setting_error_that_names_both_ways(self):
        with pytest.raises(signin.SettingError) as wrong:
            signin.token(GRAPH, NAMES, {}, opener=_World())
        for name in (NAMES.token, NAMES.client_id, NAMES.client_secret):
            assert name in str(wrong.value)

    def test_an_empty_value_is_not_set(self):
        # A provider passes an unset secret as an empty string.
        environment = {NAMES.token: "", NAMES.client_id: CLIENT, NAMES.client_secret: SECRET}
        assert signin.token(GRAPH, NAMES, environment, opener=_World()) == ISSUED

    def test_a_token_and_client_credentials_together_are_refused(self):
        world = _World()
        with pytest.raises(signin.SettingError) as wrong:
            signin.token(GRAPH, NAMES, _environment(**{NAMES.token: "given"}), opener=world)
        assert "not both" in str(wrong.value)
        assert world.calls == []

    @pytest.mark.parametrize("missing", ["client_id", "client_secret"])
    def test_half_of_the_client_credentials_is_refused(self, missing):
        world = _World()
        with pytest.raises(signin.SettingError) as wrong:
            signin.token(
                GRAPH, NAMES, _environment(**{getattr(NAMES, missing): None}), opener=world
            )
        assert getattr(NAMES, missing) in str(wrong.value)
        assert world.calls == []

    @pytest.mark.parametrize("value", ["two words", "line\nbreak", "café", "\x7f"])
    def test_a_given_token_that_could_not_be_a_header_is_refused(self, value):
        with pytest.raises(signin.SettingError) as wrong:
            signin.token(GRAPH, NAMES, {NAMES.token: value}, opener=_World())
        assert NAMES.token in str(wrong.value) and value not in str(wrong.value)

    @pytest.mark.parametrize("name", ["client_id", "client_secret"])
    def test_a_credential_holding_a_control_character_is_refused(self, name):
        world = _World()
        with pytest.raises(signin.SettingError):
            signin.token(
                GRAPH, NAMES, _environment(**{getattr(NAMES, name): "a\r\nb"}), opener=world
            )
        assert world.calls == []

    def test_the_read_and_write_credentials_are_separate_settings(self):
        """The service names never fall back to the read-only token."""
        environment = {"GOVKIT_PDG_TOKEN": "read-only"}
        with pytest.raises(signin.SettingError):
            signin.token(GRAPH, NAMES, environment, opener=_World())


class TestDiscovery:
    def test_the_token_address_is_found_from_the_graphs_metadata(self):
        _, world = _token()
        urls = [call.full_url for call in world.calls]
        assert urls == [
            GRAPH + "/.well-known/oauth-protected-resource/mcp",
            ISSUER + "/.well-known/openid-configuration",
            TOKEN_URL,
        ]

    def test_the_reads_that_find_it_carry_no_credential(self):
        _, world = _token()
        for call in world.calls[:2]:
            assert call.get_method() == "GET" and call.data is None
            assert call.get_header("Authorization") is None
            assert SECRET not in call.full_url and CLIENT not in call.full_url

    def test_an_issuer_without_openid_discovery_is_asked_for_oauth_metadata(self):
        token, world = _token(_World(oidc_status=404))
        assert token == ISSUED
        assert world.calls[2].full_url == (
            "https://id.example.invalid/.well-known/oauth-authorization-server/realms/acme"
        )

    def test_an_issuer_the_graph_wrote_with_a_trailing_slash_is_the_same_issuer(self):
        """A URL type adds the slash to an issuer that has no path. The issuer
        itself publishes its name without one."""
        bare = "https://id.example.invalid"

        def world(request, timeout):
            url = request.full_url
            if url == GRAPH + signin.METADATA_ROUTE:
                return _Response(200, {"authorization_servers": [bare + "/"]})
            if url == bare + "/.well-known/openid-configuration":
                return _Response(200, {"issuer": bare, "token_endpoint": bare + "/token"})
            assert url == bare + "/token", url
            return _Response(200, {"access_token": ISSUED, "token_type": "Bearer"})

        assert signin.token(GRAPH, NAMES, _environment(), opener=world) == ISSUED

    def test_a_graph_that_publishes_no_metadata_is_a_setting_error(self):
        """The graph runs without an identity provider. Nothing is signed in to."""
        world = _World(metadata=404)
        with pytest.raises(signin.SettingError) as wrong:
            _token(world)
        assert signin.TOKEN_URL_ENV in str(wrong.value)
        assert world.posts == []

    @pytest.mark.parametrize("metadata", [503, 302, TimeoutError(), urllib.error.URLError("x")])
    def test_a_graph_that_does_not_answer_is_no_answer(self, metadata):
        world = _World(metadata=metadata)
        with pytest.raises(pdg_transport.Unanswered):
            _token(world)
        assert world.posts == []

    @pytest.mark.parametrize(
        "metadata",
        [
            b"<html>proxy</html>",
            [],
            {},
            {"authorization_servers": []},
            {"authorization_servers": ISSUER},
            {"authorization_servers": [7]},
            {"authorization_servers": ["http://id.example.invalid/realms/acme"]},
            {"authorization_servers": ["https://user:pw@id.example.invalid"]},
            {"authorization_servers": [ISSUER + "?x=1"]},
        ],
    )
    def test_metadata_that_names_no_usable_issuer_is_no_answer(self, metadata):
        world = _World(metadata=metadata)
        with pytest.raises(pdg_transport.Unanswered):
            _token(world)
        assert world.posts == []

    def test_metadata_that_names_several_issuers_asks_for_the_address(self):
        """Choosing among them would decide where the secret goes."""
        world = _World(metadata={"authorization_servers": [ISSUER, "https://other.invalid"]})
        with pytest.raises(signin.SettingError) as wrong:
            _token(world)
        assert signin.TOKEN_URL_ENV in str(wrong.value)
        assert world.posts == []

    @pytest.mark.parametrize(
        "discovery",
        [
            b"not json",
            {},
            {"issuer": ISSUER},
            {"issuer": "https://id.example.invalid/realms/other", "token_endpoint": TOKEN_URL},
            {"issuer": ISSUER, "token_endpoint": 7},
            {"issuer": ISSUER, "token_endpoint": TOKEN_URL.replace("https", "http")},
            {"issuer": ISSUER, "token_endpoint": TOKEN_URL + "?a=b"},
            # Another origin: the secret goes only where the issuer is.
            {"issuer": ISSUER, "token_endpoint": "https://elsewhere.invalid/token"},
            {"issuer": ISSUER, "token_endpoint": "https://id.example.invalid:8443/token"},
        ],
    )
    def test_issuer_metadata_that_cannot_be_trusted_sends_no_secret(self, discovery):
        world = _World(discovery=discovery)
        with pytest.raises(pdg_transport.Unanswered):
            _token(world)
        assert world.posts == []

    @pytest.mark.parametrize("answer", [503, 302, TimeoutError()])
    def test_an_issuer_that_does_not_answer_is_no_answer(self, answer):
        world = _World(discovery=answer)
        with pytest.raises(pdg_transport.Unanswered):
            _token(world)
        assert world.posts == []

    def test_an_issuer_that_publishes_neither_document_asks_for_the_address(self):
        world = _World(oidc_status=404, discovery=404)
        with pytest.raises(signin.SettingError) as wrong:
            _token(world)
        assert signin.TOKEN_URL_ENV in str(wrong.value)


class TestTheStatedAddress:
    def test_a_stated_token_address_is_used_and_nothing_is_discovered(self):
        stated = "https://login.example.invalid/oauth2/token"
        token, world = _token(**{signin.TOKEN_URL_ENV: stated})
        assert token == ISSUED
        assert [call.full_url for call in world.calls] == [stated]

    def test_a_stated_token_address_keeps_its_trailing_slash(self):
        # A redirect is never followed, so `/token/` must not be asked as `/token`.
        stated = "https://login.example.invalid/oauth2/token/"
        _, world = _token(**{signin.TOKEN_URL_ENV: stated})
        assert [call.full_url for call in world.calls] == [stated]

    @pytest.mark.parametrize(
        "stated",
        ["http://login.example.invalid/token", "login.example.invalid", "https://a.invalid/t?x=1"],
    )
    def test_a_stated_address_that_is_not_plain_https_is_refused(self, stated):
        world = _World()
        with pytest.raises(signin.SettingError) as wrong:
            _token(world, **{signin.TOKEN_URL_ENV: stated})
        assert signin.TOKEN_URL_ENV in str(wrong.value)
        assert world.calls == []


class TestTheExchange:
    def _post(self, world=None, **changes):
        _, world = _token(world, **changes)
        (post,) = world.posts
        return post, urllib.parse.parse_qs(post.data.decode())

    def test_it_is_a_client_credentials_grant_with_basic_authentication(self):
        post, form = self._post()
        assert post.full_url == TOKEN_URL
        assert form == {"grant_type": ["client_credentials"]}
        assert post.get_header("Content-type") == "application/x-www-form-urlencoded"
        assert post.get_header("Accept") == "application/json"
        scheme, _, held = post.get_header("Authorization").partition(" ")
        assert scheme == "Basic"
        # RFC 6749 section 2.3.1: each part is form-encoded before it is joined.
        name, _, secret = base64.b64decode(held).decode().partition(":")
        assert urllib.parse.unquote_plus(name) == CLIENT
        assert urllib.parse.unquote_plus(secret) == SECRET
        assert " " not in secret and "/" not in secret

    def test_the_secret_is_never_in_the_address(self):
        post, _ = self._post()
        assert SECRET not in post.full_url and urllib.parse.quote(SECRET) not in post.full_url

    def test_an_issuer_that_takes_only_post_gets_the_credentials_in_the_body(self):
        discovery = {
            "issuer": ISSUER,
            "token_endpoint": TOKEN_URL,
            "token_endpoint_auth_methods_supported": ["private_key_jwt", "client_secret_post"],
        }
        post, form = self._post(_World(discovery=discovery))
        assert post.get_header("Authorization") is None
        assert form == {
            "grant_type": ["client_credentials"],
            "client_id": [CLIENT],
            "client_secret": [SECRET],
        }

    def test_an_issuer_that_lists_both_gets_basic(self):
        discovery = {
            "issuer": ISSUER,
            "token_endpoint": TOKEN_URL,
            "token_endpoint_auth_methods_supported": ["client_secret_post", "client_secret_basic"],
        }
        post, form = self._post(_World(discovery=discovery))
        assert post.get_header("Authorization").startswith("Basic ")
        assert "client_secret" not in form

    def test_an_issuer_that_takes_neither_is_a_setting_error(self):
        discovery = {
            "issuer": ISSUER,
            "token_endpoint": TOKEN_URL,
            "token_endpoint_auth_methods_supported": ["private_key_jwt"],
        }
        world = _World(discovery=discovery)
        with pytest.raises(signin.SettingError):
            _token(world)
        assert world.posts == []

    def test_a_stated_scope_is_asked_for(self):
        _, form = self._post(**{signin.SCOPE_ENV: "api://graph/.default"})
        assert form["scope"] == ["api://graph/.default"]

    def test_no_scope_is_sent_unless_stated(self):
        _, form = self._post(**{signin.SCOPE_ENV: ""})
        assert "scope" not in form

    def test_a_scope_holding_a_control_character_is_refused(self):
        world = _World()
        with pytest.raises(signin.SettingError) as wrong:
            _token(world, **{signin.SCOPE_ENV: "a\nb"})
        assert signin.SCOPE_ENV in str(wrong.value)
        assert world.calls == []

    @pytest.mark.parametrize("token_type", ["Bearer", "bearer", "BEARER"])
    def test_a_bearer_token_is_returned(self, token_type):
        world = _World(token={"access_token": ISSUED, "token_type": token_type})
        assert _token(world)[0] == ISSUED

    @pytest.mark.parametrize(
        "answer",
        [
            b"<html>signed in</html>",
            [],
            {},
            {"access_token": ISSUED},
            {"access_token": ISSUED, "token_type": "DPoP"},
            {"access_token": "", "token_type": "Bearer"},
            {"access_token": 7, "token_type": "Bearer"},
            {"access_token": "two words", "token_type": "Bearer"},
            {"access_token": "line\nbreak", "token_type": "Bearer"},
        ],
    )
    def test_an_answer_that_is_not_a_bearer_token_is_no_answer(self, answer):
        with pytest.raises(pdg_transport.Unanswered) as silent:
            _token(_World(token=answer))
        assert ISSUED not in str(silent.value)

    @pytest.mark.parametrize("answer", [500, 503, 302, TimeoutError(), ConnectionResetError()])
    def test_an_identity_provider_that_does_not_answer_is_no_answer(self, answer):
        with pytest.raises(pdg_transport.Unanswered) as silent:
            _token(_World(token=answer))
        assert "identity provider" in str(silent.value)

    def test_a_refused_sign_in_names_the_status_and_the_error_code(self):
        body = {"error": "invalid_client", "error_description": "private text about the client"}
        with pytest.raises(signin.SignInRefused) as refused:
            _token(_World(token=(401, body)))
        assert (refused.value.status, refused.value.code) == (401, "invalid_client")
        assert "private text" not in str(refused.value)

    @pytest.mark.parametrize("code", sorted(signin.ERROR_CODES))
    def test_each_standard_error_code_is_named(self, code):
        with pytest.raises(signin.SignInRefused) as refused:
            _token(_World(token=(400, {"error": code})))
        assert refused.value.code == code

    def test_the_standard_error_codes_are_those_of_rfc_6749(self):
        assert signin.ERROR_CODES == {
            "invalid_request",
            "invalid_client",
            "invalid_grant",
            "unauthorized_client",
            "unsupported_grant_type",
            "invalid_scope",
        }

    @pytest.mark.parametrize(
        "body",
        [
            {},
            {"error": "::error::stop"},
            {"error": "two words"},
            {"error": 7},
            [],
            "text",
            # Plain, and still not echoed: a provider could put anything here.
            {"error": "plain-but-not-a-standard-code"},
            {"error": CLIENT},
        ],
    )
    def test_a_refusal_that_names_no_standard_code_is_unspecified(self, body):
        with pytest.raises(signin.SignInRefused) as refused:
            _token(_World(token=(400, body)))
        assert refused.value.code == "UNSPECIFIED"

    def test_nothing_raised_holds_the_secret_or_a_token(self):
        for world in (
            _World(token=(401, {"error": SECRET})),
            _World(token={"access_token": ISSUED, "token_type": "mac"}),
            _World(token=503),
            _World(discovery={"issuer": ISSUER, "token_endpoint": "https://x.invalid/" + SECRET}),
        ):
            with pytest.raises(Exception) as raised:  # noqa: B017, PT011
                _token(world)
            assert SECRET not in str(raised.value) and ISSUED not in str(raised.value)

    def test_a_token_is_asked_for_once_and_nothing_is_retried(self):
        world = _World(token=503)
        with pytest.raises(pdg_transport.Unanswered):
            _token(world)
        assert len(world.posts) == 1
