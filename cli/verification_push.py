# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Post a built verification run to the Product Definition Graph.

This is one of the two places GovKit writes to the graph; `baseline_publish`
is the other. It sends the `request` of a
`govkit.verification-run` document, as built, and nothing else. The two
exceptions remove: a graph that reports verification run contract version 1
accepts no measurement, and one before version 3 takes no stated definition,
so the request goes without what that graph does not take. `build` already
compared the definition with the baseline tag, so nothing is skipped locally.

- **The address and the token come from the environment.** An address read
  from the repository, with a credential from the environment, would let a
  change send the token wherever it liked.
- **Its own token.** The graph accepts a run only from the `service` role.
  The read-only credential of `pdg_client` is not used here, and this
  credential is not used there.
- **Given or signed in.** The token is given in the environment, or a client
  identifier and secret there are exchanged for a fresh one by `pdg_signin`,
  after the graph said what it accepts and just before the post.
- **A refusal is an answer; silence is not.** A 4xx is the graph's verdict on
  the run. A 5xx, a timeout, a redirect or a body that is not the published
  envelope is no verdict at all.
- **Nothing from a response is trusted as text.** A reason code and the
  identifiers a refusal names are reduced to plain, bounded strings.

- **The graph says what it accepts.** Its unauthenticated `/health` reports
  the verification run contract version. That read carries no token.

The request goes through `pdg_transport`, which holds the rules every call to
the graph shares: https only, no redirect, no retry, a bounded read.
"""

from __future__ import annotations

import json
import os
import stat
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import pdg_signin, pdg_transport, verification_run
from .schema_validation import DocumentError, validate_document

URL_ENV = "GOVKIT_PDG_URL"
CREDENTIAL = pdg_signin.SERVICE
TOKEN_ENV = CREDENTIAL.token
ROUTE = "/v1/verification-runs"
HEALTH_ROUTE = "/health"
VERSION_KEY = "verification_run_contract_version"
DIGEST_VERSION_KEY = "revision_digest_contract_version"
# What a request states about its definition. Sent together or not at all.
STATEMENT = ("definition", DIGEST_VERSION_KEY)
AGENT_RUNS = "agent_runs"
TIMEOUT_SECONDS = pdg_transport.TIMEOUT_SECONDS
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024
MAX_RESPONSE_BYTES = pdg_transport.MAX_RESPONSE_BYTES
_NAMED = 20
EXIT_RECORDED, EXIT_REFUSED, EXIT_NOT_STARTED, EXIT_UNANSWERED = 0, 1, 2, 3


class PushError(ValueError):
    """The push could not start. Nothing was sent."""


#: The graph gave no usable answer. Whether the run was recorded is not known.
Unanswered = pdg_transport.Unanswered


class Refused(Exception):
    """The graph refused the run. Nothing was recorded."""

    def __init__(
        self,
        status: int,
        code: str,
        names: tuple[str, ...] = (),
        *,
        accepts: int | None = None,
        digest_version: int | None = None,
    ) -> None:
        super().__init__(f"{status} {code}")
        self.status, self.code, self.names = status, code, names
        # The verification run contract version the answering graph states it accepts,
        # and the revision digest contract version it states for the baseline.
        self.accepts, self.digest_version = accepts, digest_version


_NoRedirect = pdg_transport._NoRedirect


def _open(request, timeout):
    return pdg_transport.open_without_redirects(request, timeout)


def read_run(path: Path) -> dict:
    """The verification-run document at `path`, validated. Raises `PushError`."""
    path = Path(path)
    try:
        status = os.lstat(path)
        if not stat.S_ISREG(status.st_mode):
            raise PushError("the run is not a regular file")
        if status.st_size > MAX_DOCUMENT_BYTES:
            raise PushError("the run is larger than 5 MiB")
        document = json.loads(path.read_bytes())
    except OSError as exc:
        raise PushError(f"the run could not be read: {type(exc).__name__}") from None
    except (ValueError, RecursionError):
        raise PushError("the run is not JSON") from None
    if not isinstance(document, dict):
        raise PushError("the run is not a verification-run document")
    try:
        validate_document(document, verification_run.SCHEMA)
    except DocumentError as exc:
        raise PushError(f"the run is not a verification-run document: {exc}") from None
    return document


def endpoint(base_url: str, route: str = ROUTE) -> str:
    """The route under the graph's address. Raises `PushError` unless it is plain https."""
    try:
        return pdg_transport.address(base_url, route, name=URL_ENV)
    except pdg_transport.AddressError as exc:
        raise PushError(str(exc)) from None


def check_token(token: str | None) -> None:
    """Raises `PushError` for a token that could not be a header value."""
    if not token or any(c.isspace() or not 32 < ord(c) < 127 for c in token):
        raise PushError(f"{TOKEN_ENV} is not a token")


def service_token(
    base_url: str,
    environment,
    *,
    timeout: float = TIMEOUT_SECONDS,
    opener: Callable[..., Any] | None = None,
) -> str:
    """The token for the post: the one given, or a fresh one from a sign-in.

    Raises `pdg_signin.SettingError`, `pdg_signin.SignInRefused` and `Unanswered`.
    """
    return pdg_signin.token(
        base_url, CREDENTIAL, environment, timeout=timeout, opener=opener or _open
    )


def accepted_version(
    base_url: str,
    *,
    timeout: float = TIMEOUT_SECONDS,
    opener: Callable[..., Any] | None = None,
) -> int:
    """The verification run contract version the graph reports on `/health`.

    A body without the field means version 1, as the graph publishes. The read
    carries no token. Raises `PushError` before anything is sent and
    `Unanswered` for anything that is not the published body: nothing has been
    posted at that point.
    """
    call = urllib.request.Request(  # noqa: S310 - scheme checked in endpoint()
        endpoint(base_url, HEALTH_ROUTE),
        method="GET",
        headers={"Accept": "application/json", "User-Agent": "govkit-verification-run"},
    )
    try:
        status, raw = pdg_transport.send(call, timeout=timeout, opener=opener or _open)
    except pdg_transport.Refused as answered:
        raise Unanswered(
            f"the graph answered {answered.status} on its health route", status=answered.status
        ) from None
    except Unanswered as silent:
        if silent.status is None:
            raise
        raise Unanswered(
            f"the graph answered {silent.status} on its health route", status=silent.status
        ) from None
    if status != 200:
        raise Unanswered(f"the graph answered {status} on its health route", status=status)
    try:
        data = pdg_transport.data(raw)
        if not isinstance(data, dict):
            raise TypeError
    except (Unanswered, TypeError):
        raise Unanswered("the graph's health answer is not the published envelope") from None
    version = data.get(VERSION_KEY, 1)
    if type(version) is not int or version < 1:
        raise Unanswered("the graph's health answer states no usable contract version")
    return version


def without_measurements(request: dict) -> dict:
    """The same request with no measurement on any result. The input is not changed."""
    results = [
        {key: value for key, value in result.items() if key != "measurement"}
        for result in request["results"]
    ]
    return {**request, "results": results}


def without_statement(request: dict) -> dict:
    """The same request without its stated definition. The input is not changed."""
    return {key: value for key, value in request.items() if key not in STATEMENT}


def without_agent_runs(request: dict) -> dict:
    """The same request without its self-reported agent runs. The input is not changed."""
    return {key: value for key, value in request.items() if key != AGENT_RUNS}


def states_definition(request: dict) -> bool:
    return any(key in request for key in STATEMENT)


_plain = pdg_transport.plain


def _whole(value) -> int | None:
    """A version a response states, when it is a whole number of at least 1."""
    return value if type(value) is int and value >= 1 else None


def _drifted(found) -> list[str]:
    """Each feature a drift refusal names, with counts. Never an identifier it lists."""
    lines = []
    for feature in found if isinstance(found, list) else ():
        name = _plain(feature.get("feature_id")) if isinstance(feature, dict) else None
        if name:
            counts = (
                f"{len(held) if isinstance(held := feature.get(key), list) else 0} {key}"
                for key in ("added", "revised", "retired")
            )
            lines.append(f"{name}: {', '.join(counts)}")
    return lines


def _over(details: dict) -> list[str]:
    """The bound a refusal says was passed, with its two numbers."""
    budget, count, limit = (details.get(key) for key in ("budget", "count", "limit"))
    name = _plain(budget)
    if name and type(count) is int and type(limit) is int:
        return [f"{name}: {count}, over the limit of {limit}"]
    return []


def _refusal(status: int, raw: bytes) -> Refused:
    """What an error body says, read as data. An unreadable body is still a refusal."""
    code, names, accepts, digest_version = None, [], None, None
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        body = None
    if isinstance(body, dict):
        # Engine errors are `{"error": {...}}`; the role check answers `{"detail": {...}}`.
        for key in ("error", "detail"):
            held = body.get(key)
            if isinstance(held, dict):
                code = code or _plain(held.get("code"))
                details = held.get("details")
                if isinstance(details, dict):
                    for listed in ("requirement_ids", "differing_keys", "fields"):
                        found = details.get(listed)
                        if isinstance(found, list):
                            names += [name for name in map(_plain, found) if name]
                    # A bad value in an agent run names one dotted key.
                    names += [name] if (name := _plain(details.get("field"))) else []
                    names += _over(details)
                    names += _drifted(details.get("features"))
                    accepts = accepts or _whole(details.get(VERSION_KEY))
                    digest_version = digest_version or _whole(details.get(DIGEST_VERSION_KEY))
    return Refused(
        status,
        code or "UNSPECIFIED",
        tuple(names[:_NAMED]),
        accepts=accepts,
        digest_version=digest_version,
    )


def post(
    base_url: str,
    request: dict,
    *,
    token: str,
    timeout: float = TIMEOUT_SECONDS,
    opener: Callable[..., Any] | None = None,
) -> bool:
    """Post one run. True when the graph created it, False when it already held it.

    Raises `PushError` before anything is sent, `Refused` for the graph's
    refusal and `Unanswered` when it gave no usable answer. `opener` is the
    seam the tests drive.
    """
    url = endpoint(base_url)
    check_token(token)
    call = urllib.request.Request(  # noqa: S310 - scheme checked in endpoint()
        url,
        data=json.dumps(request).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "govkit-verification-run",
        },
    )
    try:
        status, raw = pdg_transport.send(call, timeout=timeout, opener=opener or _open)
    except pdg_transport.Refused as answered:
        raise _refusal(answered.status, answered.raw) from None
    if status not in (200, 201):
        raise Unanswered(
            f"the graph answered {status} with something that is not a stored run", status=status
        )
    try:
        stored = pdg_transport.data(raw)["run_reference"]
    except (KeyError, TypeError):
        # A proxy's page is not the graph's answer.
        raise Unanswered("the graph's answer is not the published envelope") from None
    if stored != request["run_reference"]:
        raise Unanswered("the graph's answer names another run")
    return status == 201
