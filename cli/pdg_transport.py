# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""The one transport for calls to the Product Definition Graph.

Every module that calls the graph, or the identity provider it names, sends
through here, so the rules are written once:

- **HTTPS only.** A request to any other scheme is never opened.
- **No redirect is followed.** Following one would send a credential to an
  address nobody stated.
- **No retry.** A caller decides whether asking again is safe.
- **A bounded read.** At most `MAX_RESPONSE_BYTES` of any body is held.
- **Refused or unanswered.** A 4xx is the other side's answer: `Refused`. A
  5xx, a redirect, a timeout, a broken connection or an oversized body is no
  answer: `Unanswered`.
- **Response text is data.** Nothing here prints, and no message holds a
  byte of a response. `plain()` reduces a code or an identifier to a bounded
  string of plain characters before a caller prints it.

This module knows no route, no credential and no setting's name. Callers keep
their own meaning for a refusal and their own exit statuses.

Standard-library `urllib`: most adopters have no graph.
"""

from __future__ import annotations

import http.client
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any

TIMEOUT_SECONDS = 30
MAX_RESPONSE_BYTES = 1024 * 1024
_NAME_MAX = 200


class AddressError(ValueError):
    """The address is not a plain https:// address. Nothing was sent."""


class Unanswered(Exception):
    """No usable answer. Whether the other side acted is not known.

    `status` is the HTTP status when there was one. `error` is the local
    exception when there was none; it holds no response text.
    """

    def __init__(
        self, message: str, *, status: int | None = None, error: BaseException | None = None
    ) -> None:
        super().__init__(message)
        self.status, self.error = status, error


class Refused(Exception):
    """A 4xx. `raw` is at most `MAX_RESPONSE_BYTES` of the body, unread and untrusted."""

    def __init__(self, status: int, raw: bytes = b"") -> None:
        super().__init__(f"{status}")
        self.status, self.raw = status, raw


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Following one would send the token to an address nobody stated.
        return None


def open_without_redirects(request, timeout):
    """The production opener. Tests pass their own through the `opener` seam."""
    return urllib.request.build_opener(_NoRedirect()).open(request, timeout=timeout)


def address(base_url: str | None, route: str = "", *, name: str) -> str:
    """`route` under `base_url`. Raises `AddressError` unless the address is plain https.

    `name` is the setting the address came from. The message names it and
    never echoes the value, which may hold a credential.
    """
    stated = base_url or ""
    try:
        parsed = urllib.parse.urlsplit(stated)
        parsed.port  # noqa: B018 - reading it validates the port
    except ValueError:
        raise AddressError(f"{name} is not an address") from None
    if parsed.scheme != "https" or not parsed.hostname:
        raise AddressError(f"{name} must be an https:// address")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise AddressError(f"{name} must hold no credential, query or fragment")
    if "?" in stated or "#" in stated or any(c.isspace() or ord(c) < 32 for c in stated):
        raise AddressError(f"{name} is not an address")
    return stated.rstrip("/") + route


def origin(url: str) -> tuple[str, str, int]:
    """The scheme, host and port of an https address, for comparing two of them."""
    parsed = urllib.parse.urlsplit(url)
    return (parsed.scheme, (parsed.hostname or "").lower(), parsed.port or 443)


def send(
    request: urllib.request.Request,
    *,
    timeout: float = TIMEOUT_SECONDS,
    opener: Callable[..., Any] | None = None,
) -> tuple[int, bytes]:
    """Send one request. Returns the 2xx status and the body.

    Raises `AddressError` before anything is sent, `Refused` for a 4xx and
    `Unanswered` for everything else. `opener` is the seam the tests drive.
    """
    if urllib.parse.urlsplit(request.full_url).scheme != "https":
        raise AddressError("the request is not to an https:// address")
    try:
        with (opener or open_without_redirects)(request, timeout=timeout) as response:
            status = response.status
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as answered:
        status = answered.code
        if 300 <= status < 400:
            raise Unanswered(
                f"the graph redirected the request ({status}); it was not followed",
                status=status,
            ) from None
        if not 400 <= status < 500:
            raise Unanswered(f"the graph answered {status}", status=status) from None
        try:
            raw = answered.read(MAX_RESPONSE_BYTES + 1)
        except (OSError, http.client.HTTPException, AttributeError, ValueError):
            # The status is the refusal. Only its detail was lost.
            raw = b""
        raise Refused(status, raw[:MAX_RESPONSE_BYTES]) from None
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as silent:
        # A response cut short is no answer either: the other side may have acted.
        raise Unanswered(
            f"the graph could not be reached: {type(silent).__name__}", error=silent
        ) from None
    if not 200 <= status < 300:
        raise Unanswered(f"the graph answered {status}", status=status)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise Unanswered(
            f"the graph answered {status} with a body larger than 1 MiB", status=status
        )
    return status, raw


def json_object(raw: bytes) -> dict:
    """The JSON object in `raw`. Raises `ValueError` for anything else."""
    try:
        held = json.loads(raw)
    except RecursionError:
        raise ValueError("nested too deeply") from None
    if not isinstance(held, dict):
        raise ValueError("not an object")
    return held


def data(raw: bytes) -> Any:
    """The `data` of the graph's published envelope. Raises `Unanswered` otherwise."""
    try:
        return json_object(raw)["data"]
    except (ValueError, KeyError):
        # A proxy's page is not the graph's answer.
        raise Unanswered("the graph's answer is not the published envelope") from None


# What an identifier, a key or a reason code is made of. Nothing else is printed:
# `::` would start a GitHub Actions command and `##[` an Azure Pipelines one.
_PLAIN = re.compile(r"[A-Za-z0-9_.#:/-]+")


def plain(value: object) -> str | None:
    """A bounded string of plain characters, or None. Response text is never echoed as it came."""
    if not isinstance(value, str) or len(value) > _NAME_MAX or not _PLAIN.fullmatch(value):
        return None
    return None if "::" in value or value.startswith("##") else value
