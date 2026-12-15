# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""An artifact reference that stands for the feature being judged (ADR 0045).

The accepted conformance configuration names artifact files by literal path.
One reference form is not literal: a path segment that is exactly
`{feature}` stands for each feature the run judges, so one accepted policy
serves every feature.

Pure: no filesystem access. The names of the judged features are the
caller's, from `--feature` or from the captured change. They are never read
from the configuration or from a file in the inspected tree.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from .schema_validation import DocumentError
from .workflows import _scope

#: The one placeholder. Any other use of braces is an ordinary part of a name.
PLACEHOLDER = "{feature}"

#: The finding code of an artifact whose reference could not be resolved.
NOT_SELECTED = "feature-not-selected"

# A segment that cannot be a feature name, to validate the rest of the path.
_STAND_IN = "feature"


def uses(reference: str) -> bool:
    """Whether the reference stands for the judged feature."""
    return PLACEHOLDER in reference


def validate(reference: str) -> str:
    """The reference as a literal contained path, placeholder kept.

    The placeholder must be one whole path segment and appear once.
    """
    if not uses(reference):
        return _scope(reference)
    parts = PurePosixPath(reference).parts
    if reference.count(PLACEHOLDER) != 1 or PLACEHOLDER not in parts:
        raise DocumentError(
            f"The {PLACEHOLDER} placeholder must be one whole path segment, used once"
        )
    _scope(reference.replace(PLACEHOLDER, _STAND_IN))
    return PurePosixPath(reference).as_posix()


@dataclass(frozen=True)
class Expanded:
    """References ready to read, and whether one could not be resolved."""

    references: tuple[str, ...]
    unresolved: bool


def _segment(name: object) -> bool:
    """A feature name that is one plain path segment."""
    if not isinstance(name, str) or not name or name in (".", ".."):
        return False
    try:
        return _scope(name) == name and "/" not in name
    except DocumentError:
        return False


def expand(references, features) -> Expanded:
    """Each reference, with the placeholder replaced by every judged feature.

    A reference with the placeholder is unresolved when no feature is judged
    or a name is not one plain path segment. It is then left out and reported,
    never read as absent.
    """
    names = sorted(set(features))
    usable = bool(names) and all(_segment(name) for name in names)
    found: list[str] = []
    unresolved = False
    for reference in references:
        if not uses(reference):
            resolved = [reference]
        elif usable:
            resolved = [reference.replace(PLACEHOLDER, name) for name in names]
        else:
            unresolved, resolved = True, []
        # Nothing is merged: a literal configuration reads what it read before.
        found.extend(resolved)
    return Expanded(tuple(found), unresolved)
