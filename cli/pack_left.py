#!/usr/bin/env python3
# Copyright 2026 Accelerated Innovation
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
"""The project files a pack lock lists, for the level commands to leave.

`govkit apply`, `govkit upgrade` and `govkit stack apply` do not write a
destination the pack lock lists in `project_files` (ADR 0048). The lock is
read as data: it need not verify, because the question is only which paths a
pack was asked to write. A lock that cannot be read stops the command and is
never read as empty.

This module imports nothing internal.
"""

from __future__ import annotations

import json
import stat
from pathlib import Path, PurePosixPath

LOCK = ".govkit/pack-lock.json"
MAX_BYTES = 4 * 1024 * 1024


class LockUnreadable(Exception):
    """The pack lock is there and its project files cannot be read."""


def _refuse(reason: str) -> LockUnreadable:
    return LockUnreadable(
        f"{LOCK} cannot be read ({reason}), so the project files a pack wrote are not known. "
        "Restore the lock, for example from version control, then run this command again."
    )


def destinations(target: Path) -> frozenset[str]:
    """Project-relative paths the lock lists as project files; empty with no lock."""
    path = target / LOCK
    try:
        status = path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        # No lock. `.govkit` may be the flat legacy marker file, which the
        # level commands still read and move into the folder.
        return frozenset()
    except OSError as exc:
        raise _refuse("it could not be examined") from exc
    if not stat.S_ISREG(status.st_mode):
        raise _refuse("it is not a regular file")
    if status.st_size > MAX_BYTES:
        raise _refuse("it is too large")
    try:
        document = json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise _refuse("it is not a JSON document") from exc
    if not isinstance(document, dict):
        raise _refuse("it is not a JSON object")
    listed = document.get("project_files", {})
    if not isinstance(listed, dict):
        raise _refuse("its project files are not a mapping")
    found = set()
    for name in listed:
        parts = PurePosixPath(name).parts if isinstance(name, str) else ()
        if (
            not parts
            or name.startswith("/")
            or "\\" in name
            or ".." in parts
            or PurePosixPath(name).as_posix() != name
        ):
            raise _refuse("it lists a project file that is not a path inside the project")
        found.add(PurePosixPath(name).as_posix())
    return frozenset(found)


def paths_in(target: Path) -> frozenset[Path]:
    """The same destinations as paths under `target`."""
    return frozenset(target / name for name in destinations(target))
