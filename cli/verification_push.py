# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Post a built verification run to the Product Definition Graph.

This is the one place GovKit writes to the graph. It sends the `request` of a
`govkit.verification-run` document, as built, and nothing else. The one
exception removes: a graph that reports verification run contract version 1
accepts no measurement, so the request goes without them.

- **The address and the token come from the environment.** An address read
  from the repository, with a credential from the environment, would let a
  change send the token wherever it liked.
- **Its own token.** The graph accepts a run only from the `service` role.
  The read-only credential of `pdg_client` is not used here, and this
  credential is not used there.
- **A refusal is an answer; silence is not.** A 4xx is the graph's verdict on
  the run. A 5xx, a timeout, a redirect or a body that is not the published
  envelope is no verdict at all.
- **Nothing from a response is trusted as text.** A reason code and the
  identifiers a refusal names are reduced to plain, bounded strings.

- **The graph says what it accepts.** Its unauthenticated `/health` reports
  the verification run contract version. That read carries no token.

Standard-library `urllib`, as in `pdg_client`: most adopters have no graph.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import stat
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import verification_run
from .schema_validation import DocumentError, validate_document

URL_ENV = "GOVKIT_PDG_URL"
TOKEN_ENV = "GOVKIT_PDG_SERVICE_TOKEN"
ROUTE = "/v1/verification-runs"
HEALTH_ROUTE = "/health"
VERSION_KEY = "verification_run_contract_version"
TIMEOUT_SECONDS = 30
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024
_NAMED = 20
_NAME_MAX = 200
EXIT_RECORDED, EXIT_REFUSED, EXIT_NOT_STARTED, EXIT_UNANSWERED = 0, 1, 2, 3


class PushError(ValueError):
    """The push could not start. Nothing was sent."""


class Unanswered(Exception):
    """The graph gave no usable answer. Whether the run was recorded is not known."""


class Refused(Exception):
    """The graph refused the run. Nothing was recorded."""

    def __init__(self, status: int, code: str, names: tuple[str, ...] = ()) -> None:
        super().__init__(f"{status} {code}")
        self.status, self.code, self.names = status, code, names


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Following one would send the token to an address nobody stated.
        return None


def _open(request, timeout):
    return urllib.request.build_opener(_NoRedirect()).open(request, timeout=timeout)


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
        parsed = urllib.parse.urlsplit(base_url or "")
        parsed.port  # noqa: B018 - reading it validates the port
    except ValueError:
        raise PushError(f"{URL_ENV} is not an address") from None
    if parsed.scheme != "https" or not parsed.hostname:
        raise PushError(f"{URL_ENV} must be an https:// address")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise PushError(f"{URL_ENV} must hold no credential, query or fragment")
    if any(c.isspace() or ord(c) < 32 for c in base_url):
        raise PushError(f"{URL_ENV} is not an address")
    return base_url.rstrip("/") + route


def check_token(token: str | None) -> None:
    """Raises `PushError` for a token that could not be a header value."""
    if not token or any(c.isspace() or not 32 < ord(c) < 127 for c in token):
        raise PushError(f"{TOKEN_ENV} is not a token")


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
        with (opener or _open)(call, timeout=timeout) as response:
            status = response.status
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as answered:
        raise Unanswered(f"the graph answered {answered.code} on its health route") from None
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as silent:
        raise Unanswered(f"the graph could not be reached: {type(silent).__name__}") from None
    if status != 200 or len(raw) > MAX_RESPONSE_BYTES:
        raise Unanswered(f"the graph answered {status} on its health route")
    try:
        data = json.loads(raw)["data"]
        if not isinstance(data, dict):
            raise TypeError
    except (ValueError, KeyError, TypeError, RecursionError):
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


# What an identifier, a key or a reason code is made of. Nothing else is printed:
# `::` would start a GitHub Actions command and `##[` an Azure Pipelines one.
_PLAIN = re.compile(r"[A-Za-z0-9_.#:/-]+")


def _plain(value: object) -> str | None:
    """A bounded string of plain characters, or None. Response text is never echoed as it came."""
    if not isinstance(value, str) or len(value) > _NAME_MAX or not _PLAIN.fullmatch(value):
        return None
    return None if "::" in value or value.startswith("##") else value


def _refusal(status: int, raw: bytes) -> Refused:
    """What an error body says, read as data. An unreadable body is still a refusal."""
    code, names = None, []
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
                    for listed in ("requirement_ids", "differing_keys"):
                        found = details.get(listed)
                        if isinstance(found, list):
                            names += [name for name in map(_plain, found) if name]
    return Refused(status, code or "UNSPECIFIED", tuple(names[:_NAMED]))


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
        with (opener or _open)(call, timeout=timeout) as response:
            status = response.status
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as answered:
        status = answered.code
        if 300 <= status < 400:
            raise Unanswered(
                f"the graph redirected the request ({status}); it was not followed"
            ) from None
        if status >= 500:
            raise Unanswered(f"the graph answered {status}") from None
        try:
            raw = answered.read(MAX_RESPONSE_BYTES + 1)
        except (OSError, http.client.HTTPException):
            # The status is the refusal. Only its detail was lost.
            raw = b""
        raise _refusal(status, raw[:MAX_RESPONSE_BYTES]) from None
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as silent:
        # A response cut short is no answer either: the run may have been recorded.
        raise Unanswered(f"the graph could not be reached: {type(silent).__name__}") from None
    if status not in (200, 201) or len(raw) > MAX_RESPONSE_BYTES:
        raise Unanswered(f"the graph answered {status} with something that is not a stored run")
    try:
        stored = json.loads(raw)["data"]["run_reference"]
    except (ValueError, KeyError, TypeError, RecursionError):
        # A proxy's page is not the graph's answer.
        raise Unanswered("the graph's answer is not the published envelope") from None
    if stored != request["run_reference"]:
        raise Unanswered("the graph's answer names another run")
    return status == 201
