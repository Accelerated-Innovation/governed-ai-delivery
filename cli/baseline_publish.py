# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Ask the Product Definition Graph to index a baseline tag.

This is the second place GovKit writes to the graph, beside
`verification_push`. It sends the repository and the tag and nothing else: the
graph reads the tag and the files from the Git host itself.

- **Explicit.** Nothing else in GovKit calls this, and `baseline check` opens
  no connection.
- **GovKit creates no tag and pushes none.** The tag must already be on the
  Git host the graph reads.
- **The address and the credential come from the environment,** the same
  settings `verification-run push` uses, through `pdg_signin`.
- **A refusal is an answer; silence is not.** A 4xx is the graph's verdict. A
  5xx, a timeout, a redirect or a body that is not the published report is no
  verdict at all. Indexing is idempotent, so asking again is safe.
- **Nothing from a response is trusted as text.** A count is a number, a commit
  is a hash, a reason is one of a closed set and a package name is reduced to a
  plain, bounded string.

The request goes through `pdg_transport`: https only, no redirect, no retry, a
bounded read.
"""

from __future__ import annotations

import json
import re
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from . import pdg_signin, pdg_transport

URL_ENV = "GOVKIT_PDG_URL"
CREDENTIAL = pdg_signin.SERVICE
TOKEN_ENV = CREDENTIAL.token
ROUTE = "/v1/requirements/ingest"
TIMEOUT_SECONDS = pdg_transport.TIMEOUT_SECONDS
#: How many failed packages are kept by name. All are counted.
NAMED = 20
EXIT_INDEXED, EXIT_REFUSED, EXIT_NOT_STARTED, EXIT_UNANSWERED = 0, 1, 2, 3

# Copied from `discovery-engine` (`RequirementsIngestRequest`, `IngestReportResponse`
# and `PackageFailureResponse` in `src/engine/api/schemas.py`). Do not loosen them.
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}")
TAG_MAX = 255
COUNTS = (
    "packages",
    "scenarios",
    "nfrs",
    "criteria",
    "unchanged",
    "dangling",
    "resolved",
    "derived_ids",
    "revised",
    "retired",
)
REASONS = frozenset(
    {"parse_error", "slug_collision", "invalid_identifier", "title_too_long", "fetch_failed"}
)
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")

#: The graph indexed the tag at another commit than the local tag's.
COMMIT_DIFFERS = "commit-differs"
#: The graph's report names a package it did not index.
PACKAGE_FAILED = "package-failed"
#: A public contract: add, never rename.
CODES = (COMMIT_DIFFERS, PACKAGE_FAILED)


class PublishError(ValueError):
    """The request could not start. Nothing was sent."""


#: The graph gave no usable answer. Whether the baseline was indexed is not known.
Unanswered = pdg_transport.Unanswered


class Refused(Exception):
    """The graph refused the request. Nothing was indexed."""

    def __init__(self, status: int, code: str, latest_tag: str | None = None) -> None:
        super().__init__(f"{status} {code}")
        self.status, self.code = status, code
        #: The latest baseline the graph holds, when the refusal names it (engine package 38).
        self.latest_tag = latest_tag


@dataclass(frozen=True)
class Report:
    """What the graph said one indexing did, read as data."""

    repository: str
    tag: str
    commit: str
    counts: Mapping[str, int]
    #: (package, reason) for the first `NAMED` packages the graph did not index.
    failed: tuple[tuple[str, str], ...]
    #: How many packages the graph did not index.
    failures: int
    #: The revision digest contract version the baseline was indexed under, when
    #: the graph states it (engine package 39).
    digest_version: int | None = None

    @property
    def unchanged(self) -> bool:
        """Every package was already indexed at this commit."""
        return self.counts["packages"] > 0 and self.counts["unchanged"] == self.counts["packages"]


def _open(request, timeout):
    return pdg_transport.open_without_redirects(request, timeout)


def endpoint(base_url: str | None) -> str:
    """The indexing route under the graph's address. Raises `PublishError` unless plain https."""
    try:
        return pdg_transport.address(base_url, ROUTE, name=URL_ENV)
    except pdg_transport.AddressError as exc:
        raise PublishError(str(exc)) from None


def request(repository: str, tag: str) -> dict:
    """The body the graph accepts: the repository in lower case, and the tag.

    Raises `PublishError`.
    """
    if not isinstance(repository, str) or not REPOSITORY.fullmatch(repository):
        raise PublishError("the repository must be `owner/name`")
    if (
        not isinstance(tag, str)
        or not 0 < len(tag) <= TAG_MAX
        or any(c.isspace() or not 32 < ord(c) < 127 for c in tag)
    ):
        raise PublishError("the tag is not a name the graph accepts")
    # The graph registers a repository in lower case and matches it exactly, while
    # a Git host compares the name without case.
    return {"repository": repository.lower(), "tag": tag}


def service_token(
    base_url: str,
    environment: Mapping[str, str],
    *,
    timeout: float = TIMEOUT_SECONDS,
    opener: Callable[..., Any] | None = None,
) -> str:
    """The token for the request: the one given, or a fresh one from a sign-in.

    Raises `pdg_signin.SettingError`, `pdg_signin.SignInRefused` and `Unanswered`.
    """
    return pdg_signin.token(
        base_url, CREDENTIAL, environment, timeout=timeout, opener=opener or _open
    )


def _refusal(status: int, raw: bytes) -> Refused:
    """What an error body says, read as data. An unreadable body is still a refusal."""
    code = latest = None
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        body = None
    if isinstance(body, dict):
        # Engine errors are `{"error": {...}}`; the role check answers `{"detail": {...}}`.
        for key in ("error", "detail"):
            held = body.get(key)
            if isinstance(held, dict):
                code = code or pdg_transport.plain(held.get("code"))
                details = held.get("details")
                if isinstance(details, dict):
                    latest = latest or _tag(details.get("latest_tag"))
    return Refused(status, code or "UNSPECIFIED", latest)


def _tag(value: object) -> str | None:
    """A tag name from a response, or None unless it is one plain word the graph accepts."""
    if (
        isinstance(value, str)
        and 0 < len(value) <= TAG_MAX
        and not any(c.isspace() or not 32 < ord(c) < 127 for c in value)
    ):
        return value
    return None


def _reason(value: object) -> str:
    """One of the graph's published reasons, or `unspecified`."""
    return value if isinstance(value, str) and value in REASONS else "unspecified"


def _report(data: object, sent: dict) -> Report:
    """The published report in `data`. Raises `Unanswered` for anything else."""
    unusable = Unanswered("the graph's answer is not the published report")
    if not isinstance(data, dict):
        raise unusable
    counts = {}
    for name in COUNTS:
        value = data.get(name)
        if type(value) is not int or value < 0:
            raise unusable
        counts[name] = value
    commit, listed = data.get("commit"), data.get("failed")
    if (
        not isinstance(commit, str)
        or not _COMMIT.fullmatch(commit)
        or not isinstance(listed, list)
        or not all(isinstance(entry, dict) for entry in listed)
        or counts["unchanged"] > counts["packages"]
    ):
        raise unusable
    if data.get("repository") != sent["repository"] or data.get("tag") != sent["tag"]:
        raise Unanswered("the graph's answer is about another baseline")
    version = data.get("revision_digest_contract_version")
    # Outside the versions this command knows is not a success (ADR 0044).
    if version is not None and (type(version) is not int or version not in (1, 2)):
        raise unusable
    failed = tuple(
        (
            pdg_transport.plain(entry.get("package")) or "(unnamed)",
            _reason(entry.get("reason")),
        )
        for entry in listed[:NAMED]
    )
    return Report(sent["repository"], sent["tag"], commit, counts, failed, len(listed), version)


def publish(
    base_url: str,
    repository: str,
    tag: str,
    *,
    token: str,
    timeout: float = TIMEOUT_SECONDS,
    opener: Callable[..., Any] | None = None,
) -> Report:
    """Ask the graph to index `tag` of `repository`, and return its report.

    Raises `PublishError` before anything is sent, `Refused` for the graph's
    refusal and `Unanswered` when it gave no usable answer. `opener` is the
    seam the tests drive.
    """
    url = endpoint(base_url)
    body = request(repository, tag)
    if not token or any(c.isspace() or not 32 < ord(c) < 127 for c in token):
        raise PublishError(f"{TOKEN_ENV} is not a token")
    call = urllib.request.Request(  # noqa: S310 - scheme checked in endpoint()
        url,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "govkit-baseline-publish",
        },
    )
    try:
        _, raw = pdg_transport.send(call, timeout=timeout, opener=opener or _open)
    except pdg_transport.Refused as answered:
        raise _refusal(answered.status, answered.raw) from None
    try:
        data = pdg_transport.data(raw)
    except Unanswered:
        raise Unanswered("the graph's answer is not the published report") from None
    return _report(data, body)


def findings(report: Report, commit: str) -> tuple[str, ...]:
    """Why an answered request is not a success, as codes. `commit` is the local tag's."""
    found = []
    if report.commit != commit:
        found.append(COMMIT_DIFFERS)
    if report.failures:
        found.append(PACKAGE_FAILED)
    return tuple(found)


def render(report: Report) -> str:
    """The report as text: the commit, the counts and each failed package."""
    counts, commit = report.counts, report.commit[:12]
    if report.unchanged and not report.failures:
        first = f"The graph already held baseline {report.tag} at commit {commit}. Nothing changed."
    else:
        first = f"The graph indexed baseline {report.tag} at commit {commit}."
    lines = [
        first,
        f"  {counts['packages']} package(s), {counts['unchanged']} already indexed at this commit",
        f"  {counts['scenarios']} scenario(s), {counts['nfrs']} NFR section(s), "
        f"{counts['criteria']} criterion(s)",
        f"  {counts['revised']} scenario(s) revised and {counts['retired']} retired "
        "since the baseline before",
        f"  {counts['dangling']} reference(s) the graph does not hold, "
        f"{counts['resolved']} resolved on this run",
        f"  {counts['derived_ids']} scenario identifier(s) derived from a title",
    ]
    if report.digest_version is not None:
        lines.append(f"Indexed under revision digest contract version {report.digest_version}.")
    if report.failures:
        lines.append(f"{report.failures} package(s) were not indexed:")
        lines += [f"  {package}: {reason}" for package, reason in report.failed]
        if report.failures > len(report.failed):
            lines.append(f"  and {report.failures - len(report.failed)} more")
    return "\n".join(lines)
