# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""OpenTelemetry signals for saved evidence reports, written as OTLP JSON files.

`govkit evidence --feature NAME --json` is the canonical report. This module
projects saved reports into two OTLP JSON Lines documents: log records that are
events, one for each feature and one for each scenario or criterion result, and
gauges at feature level. A Collector the project runs reads the files and sends
them on. Nothing here opens a connection, reads a clock or starts a test.

What leaves the repository is stated here and nowhere else. An event holds
identifiers, digests, outcomes, counts, measured scores, the recorded commit,
and the text GovKit itself shows a person: the scenario or criterion title, a
result's note and the feature's summary line. It holds no test name, class
name, file path or tag. A metric holds the feature name, an outcome and the
provenance state, so a scenario never becomes a metric label.

The attribute names follow the OpenTelemetry semantic conventions read on
2026-11-30 (version 1.45.0, and the generative AI conventions in their own
repository). `test.*` and `gen_ai.evaluation.*` are in development there and
`vcs.*` is a release candidate, so they may change. Names under `govkit.` are
this module's own.

An event's time is when the results were recorded. A report with no record has
no such time and is left out, with a reason.
"""

from __future__ import annotations

import json
import os
import stat
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import evidence_report
from .schema_validation import DocumentError, validate_document

SCHEMA_URL = "https://opentelemetry.io/schemas/1.45.0"
SCOPE = "govkit.evidence"
SERVICE = "govkit"
EVENT_FEATURE = "govkit.evidence.feature"
EVENT_RESULT = "govkit.evidence.result"
EVENTS = (EVENT_FEATURE, EVENT_RESULT)
METRIC_FEATURES = "govkit.evidence.features"
METRIC_RESULTS = "govkit.evidence.results"
METRICS = (METRIC_FEATURES, METRIC_RESULTS)

# Why a report was left out. A public contract: add, never rename.
NOT_RECORDED = "not-recorded"
CODES = (NOT_RECORDED,)

EXIT_BUILT = 0
EXIT_NOTHING = 1
EXIT_REFUSED = 2

MAX_REPORTS = 500
MAX_REPORT_BYTES = 5 * 1024 * 1024
DETAIL_MAX = 1000
TITLE_MAX = 200

# OTLP severity numbers: INFO, WARN and ERROR.
_INFO, _WARN, _ERROR = (9, "INFO"), (13, "WARN"), (17, "ERROR")
_RESULT_SEVERITY = {
    "passed": _INFO,
    "skipped": _WARN,
    "missing": _WARN,
    "owed": _WARN,
    "failed": _ERROR,
    "error": _ERROR,
}
_FEATURE_SEVERITY = {"PASS": _INFO, "INCONCLUSIVE": _WARN, "FAIL": _ERROR, "ERROR": _ERROR}
# The conventions define these values only; another outcome sets no such attribute.
_CASE_STATUS = {"passed": "pass", "failed": "fail"}
_SUITE_STATUS = {"PASS": "success", "FAIL": "failure"}
_SUMMARY = ("scenarios", "criteria", "passed", "failed", "error", "skipped", "missing", "owed")

# Every attribute an event or a data point may carry. A test keeps the output inside it.
EVENT_ATTRIBUTES = frozenset(
    {
        "govkit.feature.name",
        "govkit.feature.outcome",
        "govkit.feature.content_digest",
        "govkit.provenance.state",
        "govkit.requirement.id",
        "govkit.requirement.revision_digest",
        "govkit.result.kind",
        "govkit.result.outcome",
        "govkit.result.title",
        "govkit.result.note",
        "govkit.result.binding",
        "govkit.result.test_count",
        "govkit.result.execution_class",
        "govkit.measurement.count",
        "govkit.measurement.unit",
        "govkit.measurement.metric",
        "govkit.measurement.sample_size",
        "vcs.ref.head.revision",
        "test.suite.name",
        "test.suite.run.status",
        "test.case.name",
        "test.case.result.status",
        "gen_ai.evaluation.name",
        "gen_ai.evaluation.score.value",
        "gen_ai.evaluation.score.label",
    }
    | {f"govkit.summary.{name}" for name in _SUMMARY}
)
METRIC_ATTRIBUTES = frozenset(
    {
        "govkit.feature.name",
        "govkit.feature.outcome",
        "govkit.result.outcome",
        "govkit.provenance.state",
    }
)


class ExportError(ValueError):
    """The export could not start: an input is unusable."""


@dataclass(frozen=True)
class Export:
    """Two OTLP documents, or none when every report was left out."""

    logs: dict | None
    metrics: dict | None
    features: tuple[str, ...]
    events: int
    left_out: tuple[tuple[str, str], ...]


def read_report(path: Path) -> dict:
    """The evidence report at `path`, validated. Raises `ExportError`."""
    path = Path(path)
    try:
        status = os.lstat(path)
    except OSError as exc:
        raise ExportError(_unread(path, exc)) from None
    if not stat.S_ISREG(status.st_mode):
        raise ExportError(f"the report {path.name!r} is not a regular file")
    if status.st_size > MAX_REPORT_BYTES:
        raise ExportError(f"the report {path.name!r} is larger than 5 MiB")
    try:
        document = json.loads(path.read_bytes())
    except OSError as exc:
        raise ExportError(_unread(path, exc)) from None
    except (ValueError, RecursionError):
        raise ExportError(f"the report {path.name!r} is not JSON") from None
    if not isinstance(document, dict):
        raise ExportError(f"the report {path.name!r} is not an evidence report")
    try:
        validate_document(document, evidence_report.SCHEMA)
    except DocumentError:
        raise ExportError(
            f"the report {path.name!r} is not an evidence report; "
            "write it with `govkit evidence --feature NAME --json`"
        ) from None
    return document


def _unread(path: Path, exc: OSError) -> str:
    return f"the report {path.name!r} could not be read: {type(exc).__name__}"


def project(reports: Sequence[Mapping]) -> Export:
    """Project validated evidence reports. Pure. Raises `ExportError`."""
    if not reports:
        raise ExportError("no report was given")
    if len(reports) > MAX_REPORTS:
        raise ExportError(f"more than {MAX_REPORTS} reports were given")
    names = [report["feature"]["name"] for report in reports]
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        raise ExportError(f"more than one report is for feature {repeated[0]!r}")
    records, features, results, left_out, kept = [], [], [], [], []
    for report in sorted(reports, key=lambda item: item["feature"]["name"]):
        name = report["feature"]["name"]
        time = _nanoseconds(report["provenance"]["recorded_at"])
        if time is None:
            left_out.append((name, NOT_RECORDED))
            continue
        kept.append(name)
        state = report["provenance"]["state"]
        records.append(_feature_event(report, time))
        records.extend(_result_event(report, result, time) for result in report["results"])
        features.append(
            _point(
                time,
                1,
                {
                    "govkit.feature.name": name,
                    "govkit.feature.outcome": report["outcome"],
                    "govkit.provenance.state": state,
                },
            )
        )
        results.extend(
            _point(
                time,
                report["summary"][outcome],
                {
                    "govkit.feature.name": name,
                    "govkit.result.outcome": outcome,
                    "govkit.provenance.state": state,
                },
            )
            for outcome in evidence_report.STATES
        )
    if not kept:
        return Export(None, None, (), 0, tuple(left_out))
    logs = {
        "resourceLogs": [
            {
                "resource": _resource(),
                "scopeLogs": [
                    {"scope": {"name": SCOPE}, "schemaUrl": SCHEMA_URL, "logRecords": records}
                ],
            }
        ]
    }
    metrics = {
        "resourceMetrics": [
            {
                "resource": _resource(),
                "scopeMetrics": [
                    {
                        "scope": {"name": SCOPE},
                        "schemaUrl": SCHEMA_URL,
                        "metrics": [
                            _gauge(
                                METRIC_FEATURES,
                                "Features with a recorded evidence report, by outcome.",
                                "{feature}",
                                features,
                            ),
                            _gauge(
                                METRIC_RESULTS,
                                "Scenario and criterion results of a feature, by outcome.",
                                "{result}",
                                results,
                            ),
                        ],
                    }
                ],
            }
        ]
    }
    return Export(logs, metrics, tuple(kept), len(records), tuple(left_out))


def exit_code(export: Export) -> int:
    return EXIT_BUILT if export.logs is not None else EXIT_NOTHING


def render(export: Export) -> str:
    """What was projected and what was left out. Holds names and codes only."""
    lines = [
        f"Telemetry export: {len(export.features)} feature(s), {export.events} event(s), "
        f"{len(export.left_out)} left out."
    ]
    lines.extend(f"  left out: {name} ({code})" for name, code in export.left_out)
    if export.logs is None:
        lines.append("Nothing was written. Run the tests and `govkit evidence --record` first.")
    lines.append("GovKit sent nothing. A Collector you run reads the files.")
    return "\n".join(lines)


def _nanoseconds(recorded_at: str | None) -> str | None:
    """The record's time as OTLP writes it: nanoseconds since 1970, as a decimal string."""
    if recorded_at is None:
        return None
    try:
        moment = datetime.fromisoformat(recorded_at.replace("Z", "+00:00"))
    except ValueError:
        raise ExportError("a report's recorded time is not a time") from None
    if moment.tzinfo is None:
        raise ExportError("a report's recorded time has no time zone")
    whole = moment.astimezone(timezone.utc).replace(microsecond=0)
    seconds = int(whole.timestamp())
    if seconds < 0:
        raise ExportError("a report's recorded time is before 1970")
    return str(seconds * 1_000_000_000 + moment.microsecond * 1000)


def _value(value) -> dict:
    # bool is an int in Python, so it is tested first. OTLP writes 64-bit integers as strings.
    if isinstance(value, bool):
        return {"boolValue": value}
    if isinstance(value, int):
        return {"intValue": str(value)}
    if isinstance(value, float):
        return {"doubleValue": value}
    return {"stringValue": str(value)}


def _attributes(values: Mapping) -> list[dict]:
    return [
        {"key": key, "value": _value(value)}
        for key, value in sorted(values.items())
        if value is not None
    ]


def _resource() -> dict:
    return {"attributes": _attributes({"service.name": SERVICE})}


def _record(name: str, time: str, severity: tuple[int, str], body: str, values: Mapping) -> dict:
    return {
        "timeUnixNano": time,
        "observedTimeUnixNano": time,
        "severityNumber": severity[0],
        "severityText": severity[1],
        "eventName": name,
        "body": {"stringValue": body},
        "attributes": _attributes(values),
    }


def _shared(report: Mapping) -> dict:
    name = report["feature"]["name"]
    return {
        "govkit.feature.name": name,
        "govkit.provenance.state": report["provenance"]["state"],
        "vcs.ref.head.revision": report["provenance"]["commit"],
        "test.suite.name": name,
    }


def _feature_event(report: Mapping, time: str) -> dict:
    outcome = report["outcome"]
    values = _shared(report) | {
        "govkit.feature.outcome": outcome,
        "govkit.feature.content_digest": report["feature"].get("content_digest"),
        "test.suite.run.status": _SUITE_STATUS.get(outcome),
    }
    values.update({f"govkit.summary.{key}": report["summary"][key] for key in _SUMMARY})
    body = f"{report['feature']['name']}: {outcome}. {report['detail'][:DETAIL_MAX]}"
    return _record(EVENT_FEATURE, time, _FEATURE_SEVERITY[outcome], body, values)


def _result_event(report: Mapping, result: Mapping, time: str) -> dict:
    outcome, title = result["outcome"], result["title"][:TITLE_MAX]
    values = _shared(report) | {
        "govkit.requirement.id": result["requirement_id"],
        "govkit.requirement.revision_digest": result["revision_digest"],
        "govkit.result.kind": result["kind"],
        "govkit.result.outcome": outcome,
        "govkit.result.title": title,
        "govkit.result.note": result.get("note"),
    }
    if result["kind"] == "test":
        values |= {
            "govkit.result.binding": result["binding"],
            "govkit.result.test_count": len(result["tests"]),
            "test.case.name": result["requirement_id"],
            "test.case.result.status": _CASE_STATUS.get(outcome),
        }
    else:
        values |= _evaluation(result, title)
    return _record(EVENT_RESULT, time, _RESULT_SEVERITY[outcome], f"{title}: {outcome}", values)


def _evaluation(result: Mapping, title: str) -> dict:
    measurements = result["measurements"]
    values = {
        "govkit.result.execution_class": result.get("execution_class"),
        "govkit.measurement.count": len(measurements),
        "gen_ai.evaluation.name": title,
        "gen_ai.evaluation.score.label": _CASE_STATUS.get(result["outcome"]),
    }
    # One measurement is a score. Several are not one number, so none is given.
    if len(measurements) == 1 and measurements[0]["value"] is not None:
        measured = measurements[0]
        values |= {
            "gen_ai.evaluation.score.value": float(measured["value"]),
            "govkit.measurement.unit": measured["unit"],
            "govkit.measurement.metric": measured["metric"],
            "govkit.measurement.sample_size": measured["n"],
        }
    return values


def _point(time: str, count: int, values: Mapping) -> dict:
    return {"attributes": _attributes(values), "timeUnixNano": time, "asInt": str(count)}


def _gauge(name: str, description: str, unit: str, points: list[dict]) -> dict:
    return {"name": name, "description": description, "unit": unit, "gauge": {"dataPoints": points}}
