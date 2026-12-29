# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""The Development Token record: what GovKit knows about `.govkit/tokens/`.

A Development Token is the go or no-go decision that lets AI-assisted coding
start on a feature. The `govkit-feature-readiness` skill, which lives outside
this repository, writes one record for each decision to
`.govkit/tokens/<feature-key>.json`. GovKit owns the `.govkit/` namespace, so
it ships the record's schema and reports a record that does not match.

- **Read-only.** GovKit does not issue, change, delete or gate on a token.
- **The schema is the skill's contract, copied.** The fields and closed sets
  are those `to_record` writes in `aipos-plugins`
  (`plugins/aipos/skills/aipos-feature-readiness/scripts/readiness_state.py`,
  commit 439b68e). A field the skill adds later is accepted; a missing field
  or a value outside a closed set is not.
- **The record is not trusted.** A link, a file that is not regular or one
  over `MAX_BYTES` is not read. A finding names the file and where it differs
  and repeats nothing the record holds.
- **A valid record is not an approval.** Its `kind` is `execution_readiness`:
  it says coding may start, never that a behavior was approved.
"""

from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from . import paths

CHECK = "D022"
SCHEMA = "development-token"
DIRECTORY = ".govkit/tokens"
KIND = "execution_readiness"
DECISIONS = ("approved", "approved_with_edits", "blocked")
STATES = (
    "prepared",
    "approved_for_scope",
    "locally_executable",
    "authority_verified",
    "implementation_verified",
)
MAX_BYTES = 64 * 1024
MAX_RECORDS = 1000

UNREADABLE = "development-token-unreadable"
INVALID = "development-token-invalid"
#: A public contract: add, never rename.
NOT_CHECKED = "development-token-not-checked"
CATEGORIES = (UNREADABLE, INVALID, NOT_CHECKED)

_NAMED = 10  # places named in one finding before the rest are counted


@dataclass(frozen=True)
class Problem:
    file: str  # relative to the target, with forward slashes
    category: str  # one of CATEGORIES
    message: str


def _read(path: Path) -> dict | None:
    """The record's JSON object, or None when it is not read or is not one."""
    try:
        status = os.lstat(path)
        if not stat.S_ISREG(status.st_mode) or status.st_size > MAX_BYTES:
            return None
        document = json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    return document if isinstance(document, dict) else None


def _places(error) -> list[str]:
    """Where one schema error is, as paths. Field names come from the schema only."""
    at = "/".join(str(part) for part in error.absolute_path)
    if error.validator == "required" and isinstance(error.instance, dict):
        prefix = f"/{at}/" if at else "/"
        return [
            f"{prefix}{name} (missing)"
            for name in error.validator_value
            if name not in error.instance
        ]
    return [f"/{at}"]


def inspect(target: Path) -> list[Problem]:
    """Every record under `.govkit/tokens/` that cannot be read or does not match."""
    directory = Path(target) / DIRECTORY
    try:
        if directory.is_symlink() or not directory.is_dir():
            return []
        names = sorted(name for name in os.listdir(directory) if name.endswith(".json"))
    except OSError:
        return []
    schema = json.loads(
        (paths.GOVERNANCE_DIR / "schemas" / f"{SCHEMA}.schema.json").read_text(encoding="utf-8")
    )
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    problems = []
    if len(names) > MAX_RECORDS:
        problems.append(
            Problem(
                DIRECTORY,
                NOT_CHECKED,
                f"{len(names) - MAX_RECORDS} record(s) were not checked: only the first "
                f"{MAX_RECORDS}, by file name, are read.",
            )
        )
    for name in names[:MAX_RECORDS]:
        file = f"{DIRECTORY}/{name}"
        document = _read(directory / name)
        if document is None:
            problems.append(
                Problem(
                    file,
                    UNREADABLE,
                    "The record is not a regular file holding one JSON object of at most "
                    f"{MAX_BYTES} bytes, so it was not read.",
                )
            )
            continue
        places = sorted({place for e in validator.iter_errors(document) for place in _places(e)})
        if places:
            named = ", ".join(places[:_NAMED])
            more = f" and {len(places) - _NAMED} more" if len(places) > _NAMED else ""
            problems.append(
                Problem(
                    file,
                    INVALID,
                    f"The record does not match the Development Token schema at: {named}{more}.",
                )
            )
    return problems
