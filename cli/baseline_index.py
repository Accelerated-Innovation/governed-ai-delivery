# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Whether the Product Definition Graph has indexed a baseline (B5, #312).

`govkit baseline indexed` asks the graph for a repository's baselines and
looks for one tag among them. A pipeline runs it before it posts a
verification run, so a run is not sent for a baseline the graph does not
hold, holds at another commit or indexed under another revision digest
contract version. See ADR 0044 and `docs/BASELINE_PUBLISH.md`.

- **A read.** One `GET /v1/baselines` for each page, through `pdg_transport`.
  It sends the repository and nothing else, and writes nothing to the graph.
- **The write credential.** The graph opens this read to the `service` role
  for the repository the credential is bound to (engine package 39), which
  is the credential a pipeline already holds to publish and to push. The
  read-only `GOVKIT_PDG_TOKEN` is not used: it holds no such role.
- **The repository is sent in lower case,** as the graph registers it.
- **The answer is read as data.** A tag, a commit, a version and one flag are
  taken from it, each checked. Nothing else from a response is kept or printed.
- **Bounded.** At most `MAX_PAGES` pages of `PAGE` baselines are read.

The shape is copied from `discovery-engine` (`BaselineListResponse` and
`BaselineResponse` in `src/engine/api/schemas.py`, package 39). No test
reaches a real graph.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from . import baseline_publish, pdg_signin, pdg_transport

URL_ENV = baseline_publish.URL_ENV
CREDENTIAL = pdg_signin.SERVICE
TOKEN_ENV = CREDENTIAL.token
ROUTE = "/v1/baselines"
TIMEOUT_SECONDS = pdg_transport.TIMEOUT_SECONDS
#: The graph's largest page, and how many are read before giving up.
PAGE, MAX_PAGES = 100, 10
EXIT_INDEXED, EXIT_NOT_INDEXED, EXIT_NOT_STARTED, EXIT_UNANSWERED = 0, 1, 2, 3

#: The graph lists no completed baseline under the tag.
NOT_INDEXED = "not-indexed"
#: The graph holds the tag at another commit than the local tag's.
COMMIT_DIFFERS = "commit-differs"
#: The graph indexed the baseline under another revision digest contract version.
DIGEST_CONTRACT_DIFFERS = "digest-contract-differs"
#: A package of the baseline failed to index; publishing it again completes it.
PARTIAL = "partial"
#: A public contract: add, never rename.
CODES = (NOT_INDEXED, COMMIT_DIFFERS, DIGEST_CONTRACT_DIFFERS, PARTIAL)

_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


class IndexError_(ValueError):  # noqa: N801, N818 - `IndexError` is the built-in
    """The request could not start. Nothing was sent."""


#: The graph gave no usable answer. Whether the baseline is indexed is not known.
Unanswered = pdg_transport.Unanswered


class Refused(Exception):
    """The graph refused the read."""

    def __init__(self, status: int, code: str) -> None:
        super().__init__(f"{status} {code}")
        self.status, self.code = status, code


@dataclass(frozen=True)
class Indexed:
    """One completed baseline as the graph lists it."""

    tag: str
    commit: str
    digest_version: int
    partial: bool


def _open(request, timeout):
    return pdg_transport.open_without_redirects(request, timeout)


def _refusal(status: int, raw: bytes) -> Refused:
    """What an error body says, read as data. An unreadable body is still a refusal."""
    code = None
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        body = None
    if isinstance(body, dict):
        for key in ("error", "detail"):
            held = body.get(key)
            if isinstance(held, dict):
                code = code or pdg_transport.plain(held.get("code"))
    return Refused(status, code or "UNSPECIFIED")


def _entry(item: object) -> Indexed:
    """One listed baseline. Raises `Unanswered` for anything else."""
    unusable = Unanswered("the graph's answer is not the published list of baselines")
    if not isinstance(item, dict):
        raise unusable
    tag, commit = item.get("tag"), item.get("commit")
    version, partial = item.get("revision_digest_contract_version"), item.get("partial")
    if (
        not isinstance(tag, str)
        or not tag
        or not isinstance(commit, str)
        or not _COMMIT.fullmatch(commit)
        or type(version) is not int
        or version < 1
        or type(partial) is not bool
    ):
        raise unusable
    return Indexed(tag, commit, version, partial)


def find(
    base_url: str,
    repository: str,
    tag: str,
    *,
    token: str,
    timeout: float = TIMEOUT_SECONDS,
    opener: Callable[..., Any] | None = None,
) -> Indexed | None:
    """The completed baseline the graph lists under `tag`, or None when it lists none.

    Raises `IndexError_` before anything is sent, `Refused` for the graph's
    refusal and `Unanswered` when it gave no usable answer. `opener` is the
    seam the tests drive.
    """
    try:
        sent = baseline_publish.request(repository, tag)
        url = pdg_transport.address(base_url, ROUTE, name=URL_ENV)
    except (baseline_publish.PublishError, pdg_transport.AddressError) as exc:
        raise IndexError_(str(exc)) from None
    if not token or any(c.isspace() or not 32 < ord(c) < 127 for c in token):
        raise IndexError_(f"{TOKEN_ENV} is not a token")
    unusable = Unanswered("the graph's answer is not the published list of baselines")
    found: Indexed | None = None
    for page in range(MAX_PAGES):
        query = urllib.parse.urlencode(
            {"repository": sent["repository"], "offset": page * PAGE, "limit": PAGE}
        )
        call = urllib.request.Request(  # noqa: S310 - scheme checked in address()
            f"{url}?{query}",
            method="GET",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
                "User-Agent": "govkit-baseline-indexed",
            },
        )
        try:
            _, raw = pdg_transport.send(call, timeout=timeout, opener=opener or _open)
        except pdg_transport.Refused as answered:
            raise _refusal(answered.status, answered.raw) from None
        try:
            data = pdg_transport.data(raw)
        except Unanswered:
            raise unusable from None
        items = data.get("items") if isinstance(data, dict) else None
        total = data.get("total") if isinstance(data, dict) else None
        if not isinstance(items, list) or type(total) is not int or total < 0:
            raise unusable
        for entry in (_entry(item) for item in items):
            if entry.tag == tag:
                if found is not None:
                    raise unusable  # the graph lists a tag once
                found = entry
        if found is not None or not items or (page + 1) * PAGE >= total:
            return found
    raise Unanswered(
        f"the graph lists more baselines than the {MAX_PAGES * PAGE} this command reads"
    )


def findings(indexed: Indexed | None, commit: str, digest_version: int) -> tuple[str, ...]:
    """Why the baseline is not ready for a run, as codes. `commit` is the local tag's."""
    if indexed is None:
        return (NOT_INDEXED,)
    found = []
    if indexed.commit != commit:
        found.append(COMMIT_DIFFERS)
    if indexed.digest_version != digest_version:
        found.append(DIGEST_CONTRACT_DIFFERS)
    if indexed.partial:
        found.append(PARTIAL)
    return tuple(found)
