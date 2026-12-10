# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""The current baseline of a repository: a `baseline/*` Git tag.

A baseline is the tag that marks the feature definitions a team agreed to
build. The current one is derived from Git and is never a setting someone
keeps in step by hand:

- **The nearest ancestor.** Of the `baseline/*` tags whose commit the judged
  commit descends from, the one no other of them descends from. The order is
  Git's ancestry, never the tags' names or dates.
- **Only `refs/tags/` is read.** A branch or a commit hash is not a baseline.
- **Nothing is chosen between.** Two tags on the nearest commit, or tags on
  two sides of a merge, are an error that names them. `--baseline TAG` states
  the one to use.
- **No tag is an error, not an empty answer.** A caller that asked for a
  baseline is told there is none.
- **Read-only.** GovKit creates no tag.

A project may use baseline tags with no Product Definition Graph. Nothing
here opens a connection.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import tree_identity

PREFIX = "baseline/"

NO_BASELINE = "no-baseline"
SEVERAL_BASELINES = "several-baselines"
NOT_A_TAG = "not-a-tag"
UNAVAILABLE = "unavailable"
#: A public contract: add, never rename.
CODES = (NO_BASELINE, SEVERAL_BASELINES, NOT_A_TAG, UNAVAILABLE)

_NAMED = 10


class BaselineError(Exception):
    """No baseline could be resolved. `code` is one of `CODES`."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Baseline:
    tag: str
    commit: str
    stated: bool  # True when a caller named the tag; False when it was derived


def _shallow_note(target: Path) -> str:
    try:
        shallow = tree_identity.is_shallow(target)
    except tree_identity.Unavailable:
        return ""
    if not shallow:
        return ""
    return (
        ". This clone is shallow, so a tag behind the history it holds is missing: "
        "fetch the full history and the tags"
    )


def hidden_by_shallow(target: Path, commit: str = "HEAD") -> BaselineError | None:
    """Why a derived baseline, or "no baseline", cannot be trusted here; None when it can.

    A shallow clone that holds a `baseline/*` tag which is not on the history
    it has may hold that tag behind a cut-off parent: it could be the nearest
    baseline, or a second nearest one. A shallow clone that holds no such tag
    is read as it stands: nothing local tells it from a project without a
    baseline, and that project must stay unaffected.
    """
    try:
        if not tree_identity.is_shallow(target):
            return None
        held = tree_identity.tag_names(target, PREFIX)
        off = sorted(held - tree_identity.tags_reaching(target, PREFIX, commit).keys())
    except tree_identity.Unavailable as exc:
        return BaselineError(UNAVAILABLE, f"the baseline cannot be read: {exc}")
    if not off:
        return None
    named = ", ".join(off[:_NAMED]) + (" ..." if len(off) > _NAMED else "")
    return BaselineError(
        UNAVAILABLE,
        f"this clone is shallow and holds {len(off)} {PREFIX}* tag(s) that are not on the "
        f"history it has: {named}. Fetch the full history and the tags, or state one "
        "with --baseline",
    )


def resolve(target: Path, stated: str | None = None, *, commit: str = "HEAD") -> Baseline:
    """The baseline for `commit` in the repository at `target`. Raises `BaselineError`.

    `stated` is a tag name a person gave. It overrides the derived baseline
    and need not be under `baseline/`, but it must be a tag.
    """
    if stated is not None:
        try:
            return Baseline(stated, tree_identity.tag_commit(target, stated), True)
        except tree_identity.Unavailable as exc:
            raise BaselineError(NOT_A_TAG, str(exc)) from None
    try:
        tags = tree_identity.tags_reaching(target, PREFIX, commit)
        last = tree_identity.nearest(target, list(tags.values()))
    except tree_identity.Unavailable as exc:
        raise BaselineError(UNAVAILABLE, f"the baseline cannot be read: {exc}") from None
    if not tags:
        raise BaselineError(
            NO_BASELINE,
            f"no {PREFIX}* tag is on this commit or an ancestor of it" + _shallow_note(target),
        )
    candidates = sorted(name for name, found in tags.items() if found in last)
    if len(candidates) != 1:
        named = ", ".join(candidates[:_NAMED]) + (" ..." if len(candidates) > _NAMED else "")
        raise BaselineError(
            SEVERAL_BASELINES,
            f"{len(candidates)} {PREFIX}* tags are nearest and none follows the others: "
            f"{named}. State one with --baseline.",
        )
    return Baseline(candidates[0], tags[candidates[0]], False)
