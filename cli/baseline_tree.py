# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Read a working tree and its baseline tag, and compare their feature definitions.

This is the reading side of `govkit baseline check`. `baseline_tag.py` finds
the tag, `baseline_drift.py` compares bytes, and this module hands the second
the bytes the first points at.

- **Offline and read-only.** Files and Git only. Nothing is written, no tag
  is created and no connection is opened.
- **The tree is not trusted.** A feature directory or a definition file that
  is a link, is not a regular file or is larger than 1 MiB is not read. The
  feature is reported as unreadable, which is not equal to its baseline.
- **The working tree is compared,** not the last commit, so an edit is seen
  before it is committed.
- **Features come from both sides.** A feature only in the tree is added. A
  feature only at the tag is removed. Starter and hidden directories are not
  features, as everywhere else.
"""

from __future__ import annotations

import os
import stat
from collections.abc import Sequence
from pathlib import Path

from . import baseline_drift, baseline_tag, evidence_report, scenario_identity, tree_identity
from .features import is_starter_feature, list_user_features

MAX_BYTES = evidence_report.MAX_DEFINITION_BYTES
_FEATURES = "features"
_FILES = (evidence_report.DEFINITION, evidence_report.CRITERIA)


class CheckError(Exception):
    """The check could not start: no baseline, an unknown feature, or Git gave no answer."""


class _Unreadable(Exception):
    pass


def _tree_file(path: Path) -> bytes | None:
    """The bytes of a regular file of at most `MAX_BYTES`, or None when there is none.

    The path could be replaced between a look at it and a read by name. So it
    is opened once without following a link where the platform allows, the
    open file is what gets checked, and the read stops one byte past the
    limit so a file that grows meanwhile is still refused.
    """
    try:
        if stat.S_ISLNK(os.lstat(path).st_mode):
            raise _Unreadable
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        descriptor = os.open(path, flags | getattr(os, "O_BINARY", 0))
    except FileNotFoundError:
        return None
    except OSError:
        raise _Unreadable from None
    try:
        try:
            opened = os.fdopen(descriptor, "rb")
        except BaseException:
            os.close(descriptor)  # No file object owns it yet.
            raise
        with opened as handle:
            status = os.fstat(handle.fileno())
            if not stat.S_ISREG(status.st_mode) or status.st_size > MAX_BYTES:
                raise _Unreadable
            # Not every platform refuses a link at open, so the path is looked
            # at again: it must still be the file that was opened.
            named = os.lstat(path)
            if stat.S_ISLNK(named.st_mode) or not os.path.samestat(status, named):
                raise _Unreadable
            data = handle.read(MAX_BYTES + 1)
    except OSError:
        raise _Unreadable from None
    if len(data) > MAX_BYTES:  # It grew after its size was read.
        raise _Unreadable
    return data


def tree_files(target: Path, feature: str) -> baseline_drift.Files:
    """One feature's definition files as the working tree holds them."""
    directory = target / _FEATURES / feature
    try:
        if directory.is_symlink() or (target / _FEATURES).is_symlink():
            raise _Unreadable
        if not directory.is_dir():
            return baseline_drift.Files(None, None)
        return baseline_drift.Files(*(_tree_file(directory / name) for name in _FILES))
    except (_Unreadable, OSError):
        return baseline_drift.Files(None, None, unreadable=True)


def tag_files(target: Path, commit: str, feature: str) -> baseline_drift.Files:
    """One feature's definition files as the baseline commit holds them."""
    try:
        return baseline_drift.Files(
            *(
                tree_identity.file_at(target, commit, f"{_FEATURES}/{feature}/{name}", MAX_BYTES)
                for name in _FILES
            )
        )
    except tree_identity.Unavailable:
        return baseline_drift.Files(None, None, unreadable=True)


def _is_feature(name: str) -> bool:
    return not is_starter_feature(name) and not name.startswith(".")


def features_at(target: Path, commit: str) -> list[str]:
    """The features a commit holds, without starters and hidden directories.

    Raises `tree_identity.Unavailable`.
    """
    return [
        name
        for name in tree_identity.directories_at(target, commit, _FEATURES)
        if _is_feature(name)
    ]


def check(
    target: Path,
    stated: str | None = None,
    features: Sequence[str] = (),
    digest_version: int = scenario_identity.CONTRACT_VERSION,
) -> tuple[baseline_tag.Baseline, baseline_drift.Assessment]:
    """Compare the features under `target` with their baseline. Raises `CheckError`.

    `stated` is a baseline tag a person named; without it the nearest
    `baseline/*` ancestor is used. `features` narrows the check to those
    names; each must exist in the tree or at the baseline.
    """
    target = Path(target).resolve()
    try:
        baseline = baseline_tag.resolve(target, stated)
        at_tag = features_at(target, baseline.commit)
    except baseline_tag.BaselineError as exc:
        raise CheckError(str(exc)) from None
    except tree_identity.Unavailable as exc:
        raise CheckError(f"the baseline cannot be read: {exc}") from None
    try:
        in_tree = {path.name for path in list_user_features(target / _FEATURES)}
    except OSError as exc:
        raise CheckError(
            f"the {_FEATURES} directory cannot be read: {type(exc).__name__}"
        ) from None
    known = sorted(in_tree | set(at_tag))
    unknown = sorted(set(features) - set(known))
    if unknown:
        raise CheckError(
            f"--feature matched no feature in the tree or at the baseline: "
            f"{', '.join(repr(name) for name in unknown)}. "
            f"Available: {', '.join(known) or 'none'}."
        )
    selected = sorted(set(features)) if features else known
    assessment = baseline_drift.assess(
        {
            name: (tree_files(target, name), tag_files(target, baseline.commit, name))
            for name in selected
        },
        digest_version,
    )
    return baseline, assessment
