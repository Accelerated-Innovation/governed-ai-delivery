# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Explicit create-only report artifacts outside protected checkouts."""

import os
from pathlib import Path

from .pipeline_files import bound_pipeline_files
from .schema_validation import DocumentError, canonical_json


def publish_assessment(document, target, output):
    """Create one private artifact outside the assessed repository, without overwriting."""
    publish_lines((document,), target, output)


def stated(output) -> Path:
    """The absolute path a person named, with each `..` read as text.

    `../run.json` is the usual way to name a file beside the target. A `..` is
    accepted only where reading it as text and following it on disk name the
    same directory. Where they differ the path passes through a link, and
    nothing is written to either place.
    """
    output = Path(output).absolute()
    if ".." not in output.parts:
        return output
    plain = Path(os.path.normpath(output))
    try:
        same = plain.parent.resolve(strict=True) == output.parent.resolve(strict=True)
        # A component that `..` cancels is gone from the plain path, so the
        # no-follow walk never sees it. Refuse a link there as well.
        kept: list[str] = []
        for part in output.parts:
            if part != "..":
                kept.append(part)
            elif len(kept) > 1 and Path(*kept).is_symlink():
                same = False
            elif len(kept) > 1 and not Path(*kept).is_dir():
                raise DocumentError(
                    "Assessment output passes through a path that is not a directory"
                )
            elif len(kept) > 1:
                kept.pop()
    except FileNotFoundError:
        raise DocumentError("Assessment output directory does not exist") from None
    except (OSError, RuntimeError) as exc:
        # Before Python 3.13 a link that leads back to itself is a RuntimeError.
        raise DocumentError(
            f"Assessment output directory cannot be read: {type(exc).__name__}"
        ) from None
    if not same:
        raise DocumentError("Assessment output must not reach its directory through a link")
    return plain


def publish_lines(documents, target, output):
    """The same, with one JSON document on each line (JSON Lines)."""
    target, output = Path(target).resolve(), stated(output)
    if output.resolve().is_relative_to(target):
        raise DocumentError("Assessment output must be outside the assessed repository")
    data = "".join(canonical_json(document) + "\n" for document in documents).encode()
    with bound_pipeline_files(output.parent) as files:
        parent = files.parent(output.name)
        staged = parent.stage(data)
        files.verify()
        # A hard link publishes atomically and refuses existing destinations, including symlinks.
        os.link(
            staged,
            output.name,
            src_dir_fd=parent.descriptor,
            dst_dir_fd=parent.descriptor,
            follow_symlinks=False,
        )
        try:
            files.verify()
        except (OSError, ValueError):
            if (
                os.stat(output.name, dir_fd=parent.descriptor, follow_symlinks=False).st_ino
                == os.stat(staged, dir_fd=parent.descriptor).st_ino
            ):
                parent.unlink(output.name)
            raise
