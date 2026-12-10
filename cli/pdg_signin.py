# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""A token for one call to the Product Definition Graph.

A graph behind an identity provider accepts tokens that live an hour at most,
so a token stored with a pipeline is dead by the next build. This module gives
a caller a token in one of two ways:

- **Given.** A token in the environment is used as it is. Nothing is asked.
- **Signed in.** A client identifier and secret in the environment are
  exchanged for a fresh token (OAuth 2.0 client credentials, RFC 6749
  section 4.4). The token is held in memory for the run and written nowhere.

Standards only. Nothing here names or depends on one identity provider.

- **Where to sign in is published, not configured.** The graph's
  protected-resource metadata (RFC 9728) names its issuer. The issuer's own
  metadata (OpenID Connect Discovery, then RFC 8414) names its token address.
  Neither read carries a credential. `GOVKIT_PDG_TOKEN_URL` states the
  address instead, for an issuer that publishes neither.
- **The secret goes only to the issuer.** A discovered token address must be
  https and on the issuer's own origin, and the issuer's metadata must name
  that issuer. Otherwise nothing is sent.
- **Every setting comes from the environment,** never from an option or a
  file in the repository. An address read from the repository would let a
  change send the secret wherever it liked.
- **One exchange, no retry.** Asking again is the caller's choice.
- **Response text is data.** A refusal carries its status and one of the
  standard error codes, or `UNSPECIFIED`. No body, token or secret is in any
  message.
- **Each credential has its own settings.** A caller passes the names. The
  write credential never falls back to the read one.

Every request goes through `pdg_transport`.
"""

from __future__ import annotations

import base64
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from . import pdg_transport

TOKEN_URL_ENV = "GOVKIT_PDG_TOKEN_URL"
SCOPE_ENV = "GOVKIT_PDG_SCOPE"
#: RFC 9728 section 3.1: the well-known prefix before the resource's path. The
#: graph's resource is its `/mcp` route.
METADATA_ROUTE = "/.well-known/oauth-protected-resource/mcp"
_OPENID = "/.well-known/openid-configuration"
_OAUTH = "/.well-known/oauth-authorization-server"
_BASIC, _POST = "client_secret_basic", "client_secret_post"
_AGENT = "govkit-sign-in"
#: RFC 6749 section 5.2. Only these are printed: the field is the identity
#: provider's text, and a provider could put anything there.
ERROR_CODES = frozenset(
    {
        "invalid_request",
        "invalid_client",
        "invalid_grant",
        "unauthorized_client",
        "unsupported_grant_type",
        "invalid_scope",
    }
)


@dataclass(frozen=True)
class Names:
    """The settings one credential is read from."""

    token: str
    client_id: str
    client_secret: str


#: The write credential: the `service` role, which posts verification runs.
SERVICE = Names(
    token="GOVKIT_PDG_SERVICE_TOKEN",
    client_id="GOVKIT_PDG_SERVICE_CLIENT_ID",
    client_secret="GOVKIT_PDG_SERVICE_CLIENT_SECRET",
)


class SettingError(ValueError):
    """A setting is missing or wrong. No credential was sent."""


class SignInRefused(Exception):
    """The identity provider refused the client. No token was issued."""

    def __init__(self, status: int, code: str) -> None:
        super().__init__(f"{status} {code}")
        self.status, self.code = status, code


def _held(environment: Mapping[str, str], name: str) -> str | None:
    """A setting's value, or None. A provider passes an unset secret as an empty string."""
    return environment.get(name) or None


def _header_safe(value: str) -> bool:
    return all(32 < ord(c) < 127 for c in value)


def _no_control(value: str) -> bool:
    return all(ord(c) >= 32 and ord(c) != 127 for c in value)


def uses_sign_in(names: Names, environment: Mapping[str, str]) -> bool:
    """Whether `token()` would sign in. Raises `SettingError` as `token()` would."""
    given = _held(environment, names.token)
    client, secret = _held(environment, names.client_id), _held(environment, names.client_secret)
    if given and (client or secret):
        raise SettingError(
            f"set {names.token}, or {names.client_id} and {names.client_secret}, not both"
        )
    if given:
        if not _header_safe(given):
            raise SettingError(f"{names.token} is not a token")
        return False
    if not client and not secret:
        raise SettingError(
            f"set {names.client_id} and {names.client_secret} to sign in, "
            f"or {names.token} to a token. None is read from the repository or an option."
        )
    for name, value in ((names.client_id, client), (names.client_secret, secret)):
        if not value:
            raise SettingError(f"{name} is not set")
        if not _no_control(value):
            raise SettingError(f"{name} holds a control character")
    scope = _held(environment, SCOPE_ENV)
    if scope and not _no_control(scope):
        raise SettingError(f"{SCOPE_ENV} holds a control character")
    return True


def token(
    base_url: str,
    names: Names,
    environment: Mapping[str, str],
    *,
    timeout: float = pdg_transport.TIMEOUT_SECONDS,
    opener: Callable[..., Any] | None = None,
) -> str:
    """The token for one call: the one given, or a fresh one from a sign-in.

    Raises `SettingError` before any credential is sent, `SignInRefused` when
    the identity provider refuses the client, and `pdg_transport.Unanswered`
    when the graph or the identity provider gives no usable answer.
    """
    if not uses_sign_in(names, environment):
        return environment[names.token]
    stated = _held(environment, TOKEN_URL_ENV)
    if stated:
        try:
            pdg_transport.address(stated, name=TOKEN_URL_ENV)
        except pdg_transport.AddressError as exc:
            raise SettingError(str(exc)) from None
        # As stated: a redirect is never followed, so a trailing slash is kept.
        where, method = stated, _BASIC
    else:
        where, method = _discover(base_url, timeout, opener)
    return _exchange(
        where,
        method,
        environment[names.client_id],
        environment[names.client_secret],
        _held(environment, SCOPE_ENV),
        timeout,
        opener,
    )


def _read(url: str, timeout: float, opener: Callable[..., Any] | None) -> dict:
    """One metadata document: a JSON object, read with no credential."""
    call = urllib.request.Request(  # noqa: S310 - scheme checked by the caller and in send()
        url, method="GET", headers={"Accept": "application/json", "User-Agent": _AGENT}
    )
    _, raw = pdg_transport.send(call, timeout=timeout, opener=opener)
    try:
        return pdg_transport.json_object(raw)
    except ValueError:
        raise pdg_transport.Unanswered("the sign-in metadata is not a JSON object") from None


def _discover(base_url: str, timeout: float, opener: Callable[..., Any] | None) -> tuple[str, str]:
    """The token address and how the client authenticates there, from published metadata."""
    try:
        published = pdg_transport.address(base_url, METADATA_ROUTE, name="GOVKIT_PDG_URL")
    except pdg_transport.AddressError as exc:
        raise SettingError(str(exc)) from None
    try:
        resource = _read(published, timeout, opener)
    except pdg_transport.Refused as absent:
        raise SettingError(
            f"the graph publishes no sign-in metadata ({absent.status}), so it names no "
            f"identity provider. Set {TOKEN_URL_ENV} to the token address, or give a token."
        ) from None
    issuers = resource.get("authorization_servers")
    if not isinstance(issuers, list) or not issuers:
        raise pdg_transport.Unanswered("the graph's sign-in metadata names no issuer")
    if len(issuers) > 1:
        # Choosing among them would decide where the secret goes.
        raise SettingError(
            f"the graph's sign-in metadata names {len(issuers)} issuers. "
            f"Set {TOKEN_URL_ENV} to the token address of the one to use."
        )
    issuer = issuers[0]
    try:
        if not isinstance(issuer, str):
            raise pdg_transport.AddressError
        pdg_transport.address(issuer, name="the issuer")
    except pdg_transport.AddressError:
        raise pdg_transport.Unanswered(
            "the graph's sign-in metadata names an issuer that is not a plain https:// address"
        ) from None

    parsed = urllib.parse.urlsplit(issuer)
    path = parsed.path.rstrip("/")
    documents = (
        issuer.rstrip("/") + _OPENID,
        f"{parsed.scheme}://{parsed.netloc}{_OAUTH}{path}",
    )
    metadata = None
    for document in documents:
        try:
            metadata = _read(document, timeout, opener)
            break
        except pdg_transport.Refused:
            continue
        except pdg_transport.Unanswered as silent:
            raise _provider(silent) from None
    if metadata is None:
        raise SettingError(
            "the issuer the graph names publishes no metadata. "
            f"Set {TOKEN_URL_ENV} to its token address."
        )
    named = metadata.get("issuer")
    # A URL type adds a trailing slash to an issuer with no path. Nothing else may differ.
    if not isinstance(named, str) or named.rstrip("/") != issuer.rstrip("/"):
        raise pdg_transport.Unanswered("the issuer's metadata names another issuer")
    where = metadata.get("token_endpoint")
    try:
        if not isinstance(where, str):
            raise pdg_transport.AddressError
        pdg_transport.address(where, name="the token address")
    except pdg_transport.AddressError:
        raise pdg_transport.Unanswered(
            "the issuer's metadata names no plain https:// token address"
        ) from None
    if pdg_transport.origin(where) != pdg_transport.origin(issuer):
        raise pdg_transport.Unanswered(
            "the issuer's metadata names a token address on another origin; the secret was not sent"
        )
    # RFC 8414 section 2: when the list is absent, the default is basic.
    methods = metadata.get("token_endpoint_auth_methods_supported", [_BASIC])
    if not isinstance(methods, list):
        raise pdg_transport.Unanswered("the issuer's metadata is not usable")
    if _BASIC in methods:
        return where, _BASIC
    if _POST in methods:
        return where, _POST
    raise SettingError(
        "the issuer accepts no client secret at its token address, so client "
        "credentials cannot sign in there."
    )


def _provider(silent: pdg_transport.Unanswered) -> pdg_transport.Unanswered:
    """The same silence, worded for the identity provider and not the graph."""
    return pdg_transport.Unanswered(
        str(silent).replace("the graph", "the identity provider"),
        status=silent.status,
        error=silent.error,
    )


def _exchange(
    where: str,
    method: str,
    client: str,
    secret: str,
    scope: str | None,
    timeout: float,
    opener: Callable[..., Any] | None,
) -> str:
    form = {"grant_type": "client_credentials"}
    if scope:
        form["scope"] = scope
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
        "User-Agent": _AGENT,
    }
    if method == _POST:
        form.update(client_id=client, client_secret=secret)
    else:
        # RFC 6749 section 2.3.1: each part is form-encoded, then the pair is base64.
        pair = f"{urllib.parse.quote_plus(client)}:{urllib.parse.quote_plus(secret)}"
        headers["Authorization"] = "Basic " + base64.b64encode(pair.encode("utf-8")).decode("ascii")
    call = urllib.request.Request(  # noqa: S310 - scheme checked in address() and send()
        where, data=urllib.parse.urlencode(form).encode("utf-8"), method="POST", headers=headers
    )
    try:
        _, raw = pdg_transport.send(call, timeout=timeout, opener=opener)
    except pdg_transport.Refused as refused:
        try:
            code = pdg_transport.json_object(refused.raw).get("error")
        except ValueError:
            code = None
        known = isinstance(code, str) and code in ERROR_CODES
        raise SignInRefused(refused.status, code if known else "UNSPECIFIED") from None
    except pdg_transport.Unanswered as silent:
        raise _provider(silent) from None
    try:
        answer = pdg_transport.json_object(raw)
    except ValueError:
        raise pdg_transport.Unanswered(
            "the identity provider's answer is not a token response"
        ) from None
    issued, kind = answer.get("access_token"), answer.get("token_type")
    if (
        not isinstance(issued, str)
        or not issued
        or not _header_safe(issued)
        or not isinstance(kind, str)
        or kind.lower() != "bearer"
    ):
        raise pdg_transport.Unanswered("the identity provider's answer holds no bearer token")
    return issued
