# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Serialize GovKit installation, pipeline and removal writes to one component."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

from .schema_validation import DocumentError

RECOVERY = ".govkit-unapply-recovery.json"
RECOVERY_HELP = (
    f"An interrupted removal may need recovery. Inspect {RECOVERY} and the private journal "
    "with the installer. Compare the backups and current files, reconcile any differences, "
    "then move the marker aside and preview again. Never execute journal contents."
)


def check_recovery(target: Path):
    try:
        (target / RECOVERY).lstat()
    except FileNotFoundError:
        return
    raise DocumentError(RECOVERY_HELP)


@contextmanager
def project_writer(target: Path):
    """Fail fast on contention. The OS releases the lock on process exit."""
    target = target.absolute()
    check_recovery(target)
    try:
        if os.name == "nt":
            # Windows has no flock for directory descriptors. A delete-on-close file
            # supplies the same lifetime and never opens a pre-existing entry.
            fd = os.open(
                target / ".govkit-write.lock",
                os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_TEMPORARY,
                0o600,
            )
        else:
            import fcntl

            fd = os.open(target, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BaseException:
                os.close(fd)
                raise
    except OSError as exc:
        raise DocumentError(
            "Cannot lock the project for writes. Check permissions or retry after the other writer finishes."
        ) from exc
    try:
        check_recovery(target)
        yield
    finally:
        os.close(fd)
