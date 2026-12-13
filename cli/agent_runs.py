# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""The self-reported run record, read for a verification run.

An agent working in rounds may keep a run record: the rounds it took on a
feature, the state and reason codes GovKit printed each time, and why it
stopped. The agent writes it, at a path a person gave. `govkit verification-run
build --run-record` is the one place GovKit reads one, and only to send its
codes and counts to the Product Definition Graph beside the build's results.

A record is self-reported and is never evidence. Nothing here checks that a
record is true, and nothing in GovKit passes or fails because of one. GovKit
writes no record and has no default path for one.

`load` reads one record: bounded, never through a link, and validated against
the schema the pack that defines the record ships. An unusable record is an
error and is never read as empty. `project` is pure: it turns records into the
`agent_runs` entries the graph accepts, one for each feature a record names,
and lists what it left out with a reason code.

The pattern, the states, the kinds and the four bounds are copied from
`discovery-engine` (`src/engine/domain/agent_runs.py`). The graph checks a stop
or reason code by pattern only, so a new code needs no change here.
"""

from __future__ import annotations

import errno
import json
import os
import re
import stat
from collections.abc import Collection, Mapping, Sequence
from datetime import datetime
from pathlib import Path

from jsonschema import Draft202012Validator

from . import paths
from .schema_validation import DocumentError, parse_document

PACK = "loop-engineering"
SCHEMA_FILE = "run-record.schema.json"
MAX_RECORD_BYTES = 1024 * 1024
_NAMED = 5  # places in a record named in one refusal

CODE = re.compile(r"[a-z][a-z0-9-]{0,63}")
KINDS = ("feature", "pull-request")
STATES = ("done", "continue", "escalate", "could-not-start")
AGENT_RUN_BUDGET = 50
ROUND_BUDGET = 1000  # rounds in one agent run
REASON_BUDGET = 18  # reason codes on one round
TOTAL_ROUND_BUDGET = 5000  # rounds across every agent run of one verification run
RECORD_BUDGET = 50  # GovKit's own: run records read in one build
_FEATURES = 50  # the record schema's bound on the features one record names
# What can be left out in one build, so the document's schema can state a bound.
LEFT_OUT_BUDGET = RECORD_BUDGET * _FEATURES

FEATURE_NOT_SENT = "feature-not-sent"
NOT_STOPPED = "not-stopped"
AGENT_NOT_ACCEPTED = "agent-not-accepted"
ROUND_REPEATED = "round-repeated"
# A public contract: add, never rename.
CODES = (FEATURE_NOT_SENT, NOT_STOPPED, AGENT_NOT_ACCEPTED, ROUND_REPEATED)

_TIMES = ("started_at", "updated_at")
_TIME = re.compile(r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(\.\d+)?([Zz]|[+-]\d{2}:\d{2})")


class RecordError(ValueError):
    """A run record cannot be used. The message repeats no value from the record."""


def _schema() -> dict:
    path = paths.EXTENSION_PACKS_DIR / PACK / "schemas" / SCHEMA_FILE
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RecordError("the run record schema cannot be read from this installation") from exc


def check_count(given: int) -> None:
    """Refuse more records than one build reads. Call it before reading any."""
    if given > RECORD_BUDGET:
        raise RecordError(
            f"{given} run records were given; at most {RECORD_BUDGET} are read in one build"
        )


def load(path: Path) -> dict:
    """Read and validate one run record. Raises `RecordError`; never returns an empty one."""
    path = Path(path)
    if path.is_symlink():
        raise RecordError("the run record is a link and is not read")
    # The file is opened once, without following a link or waiting on a pipe
    # where the platform allows, and the open handle is what gets checked: a
    # path that was a plain file a moment ago may be another by now.
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        descriptor = os.open(path, flags | getattr(os, "O_BINARY", 0))
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise RecordError("the run record is a link and is not read") from None
        if exc.errno in (errno.EISDIR, errno.EACCES) and path.is_dir():
            raise RecordError("the run record cannot be read: it is not a file") from None
        raise RecordError(f"the run record cannot be read: {exc.strerror or 'error'}") from None
    try:
        with os.fdopen(descriptor, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise RecordError("the run record cannot be read: it is not a file")
            content = stream.read(MAX_RECORD_BYTES + 1)
    except OSError as exc:
        raise RecordError(f"the run record cannot be read: {exc.strerror or 'error'}") from None
    if len(content) > MAX_RECORD_BYTES:
        raise RecordError(f"the run record exceeds the {MAX_RECORD_BYTES}-byte limit")
    try:
        record = parse_document(content)
    except (DocumentError, RecursionError):
        raise RecordError("the run record is not a readable document") from None
    places = sorted(
        {
            "/" + "/".join(str(part) for part in error.absolute_path)
            for error in Draft202012Validator(_schema()).iter_errors(record)
        }
    )
    if places:
        more = f" and {len(places) - _NAMED} more" if len(places) > _NAMED else ""
        raise RecordError(
            "the run record does not match the run record schema at: "
            + ", ".join(places[:_NAMED])
            + more
        )
    for key in _TIMES:
        if key in record and not _is_time(record[key]):
            raise RecordError(f"the run record's {key} is not a date and time")
    return record


def _is_time(value: str) -> bool:
    if not _TIME.fullmatch(value):
        return False
    try:
        datetime.fromisoformat(value.upper().replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def project(
    records: Sequence[Mapping], sent_features: Collection[str]
) -> tuple[list[dict], list[dict]]:
    """The agent runs to send for these records, and what was left out. Raises `RecordError`.

    Pure. `records` are validated run records in the order the caller gave
    them, and `sent_features` names the features the verification run sends a
    result for. A record that names several features becomes one agent run for
    each, holding the rounds that answered that feature.

    An agent run the graph would refuse is left out with a reason, so a
    self-reported record never costs the build its results. More records than
    `RECORD_BUDGET`, or more agent runs or rounds to send than the graph
    accepts in one run, stop the build: which to drop is the caller's choice.
    """
    check_count(len(records))
    sent: list[dict] = []
    left_out: list[dict] = []
    for record in records:
        kind = record["loop"]
        for feature in record["features"]:
            rounds = [
                {"round": entry["round"], "state": answer["state"], "reasons": answer["reasons"]}
                for entry in record["rounds"]
                for answer in entry["answers"]
                if answer["feature"] == feature
            ]
            numbers = [entry["round"] for entry in rounds]
            if feature not in sent_features:
                reason = FEATURE_NOT_SENT
            elif not record["stopped"]:
                reason = NOT_STOPPED
            elif not CODE.fullmatch(record["agent"]):
                reason = AGENT_NOT_ACCEPTED
            elif len(set(numbers)) != len(numbers):
                reason = ROUND_REPEATED
            else:
                reason = None
            if reason is not None:
                left_out.append({"feature": feature, "kind": kind, "reason": reason})
                continue
            run = {"feature_id": feature, "kind": kind, "agent": record["agent"]}
            if "started_at" in record:
                run["started_at"] = record["started_at"]
            if "updated_at" in record:
                # The record has stopped, so its last update is when the work ended.
                run["ended_at"] = record["updated_at"]
            run["rounds"] = [{**entry, "reasons": list(entry["reasons"])} for entry in rounds]
            run["stop"] = record["stop"]
            run["self_reported"] = True
            sent.append(run)
    if len(sent) > AGENT_RUN_BUDGET:
        raise RecordError(
            f"the run records hold {len(sent)} agent runs to send; the graph accepts at most "
            f"{AGENT_RUN_BUDGET} in one run"
        )
    total = sum(len(run["rounds"]) for run in sent)
    if total > TOTAL_ROUND_BUDGET:
        raise RecordError(
            f"the run records hold {total} rounds to send; the graph accepts at most "
            f"{TOTAL_ROUND_BUDGET} in one run"
        )
    return sent, left_out
