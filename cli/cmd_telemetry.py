# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""`govkit telemetry build`: write saved evidence reports as OTLP JSON files.

It reads report files and writes two new files outside the target. It opens no
connection: a Collector the project runs reads the files and sends them on.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import paths, telemetry_export
from .artifact_publication import publish_lines, stated
from .schema_validation import DocumentError


def cmd_build(args: argparse.Namespace) -> None:
    target = Path(args.target).resolve()
    if not target.is_dir():
        _refuse(f"target directory '{target}' does not exist.")
    logs, metrics = Path(args.logs_output).absolute(), Path(args.metrics_output).absolute()
    if not args.logs_output or not args.metrics_output:
        _refuse("the logs and the metrics need two different output files.")
    try:
        # Each stated path is read the way the writer reads it, so that a path
        # through a link is called that, and is not mistaken for the other file.
        same = stated(logs) == stated(metrics)
    except DocumentError as exc:
        _refuse(f"an output cannot be used: {exc}.")
    if same:
        _refuse("the logs and the metrics need two different output files.")
    try:
        telemetry_export.check_count(len(args.report))
        export = telemetry_export.project(
            [telemetry_export.read_report(Path(path)) for path in args.report]
        )
    except (telemetry_export.ExportError, RecursionError) as exc:
        _refuse(str(exc))
    if export.logs:
        refusal = (
            "each output must be a new file outside the target; an existing file is never replaced."
        )
        # Both are looked at first, so that one is rarely written without the other.
        if any(os.path.lexists(output) for output in (logs, metrics)):
            _refuse(refusal)
        try:
            publish_lines(export.logs, target, logs)
        except (OSError, ValueError):
            _refuse(refusal)
        try:
            publish_lines(export.metrics, target, metrics)
        except (OSError, ValueError):
            # GovKit deletes no file by name: another process may have put one there since.
            _refuse(
                f"{logs.name} was written and the metrics file was not. Remove "
                f"{logs.name} before you try again. " + refusal
            )
    print(telemetry_export.render(export), file=sys.stderr)
    sys.exit(telemetry_export.exit_code(export))


def _refuse(message: str) -> None:
    """Exit 2, so a caller can tell a run that could not start from one with nothing to write."""
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(telemetry_export.EXIT_REFUSED)


def register(subparsers) -> None:
    """Register the `telemetry` subcommand."""
    parser = subparsers.add_parser(
        "telemetry",
        help="Write saved evidence reports as OpenTelemetry (OTLP JSON) files, offline",
    )
    actions = parser.add_subparsers(dest="action", required=True)
    build = actions.add_parser(
        "build",
        help=(
            "Project saved `govkit evidence --feature NAME --json` reports into one "
            "OTLP JSON Lines file of events and one of metrics. Sends nothing. Exits 0 "
            "when the files were written, 1 when no report had recorded results and 2 "
            "when the export could not start."
        ),
    )
    build.add_argument("--target", default=".", help=paths.TARGET_HELP)
    build.add_argument(
        "--report",
        required=True,
        action="append",
        metavar="FILE",
        help="A saved evidence report. Repeatable, one for each feature.",
    )
    build.add_argument(
        "--logs-output",
        required=True,
        metavar="FILE",
        help=(
            "A new file outside the target for the events, such as evidence-logs.jsonl. "
            "An existing file is never replaced."
        ),
    )
    build.add_argument(
        "--metrics-output",
        required=True,
        metavar="FILE",
        help=(
            "A new file outside the target for the metrics, such as "
            "evidence-metrics.jsonl. An existing file is never replaced."
        ),
    )
    build.set_defaults(func=cmd_build)
