# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Command-line rendering for read-only repository removal previews."""

from __future__ import annotations

import argparse
from pathlib import Path

from . import paths
from .unapply import preview_unapply


def _display(report):
    print(f"GovKit removal preview ({report['mode']}) for {report['target']}")
    print("Preview only. No files written. This version cannot execute removal.")
    print(f"State: {report['state']}    Receipt: {report['receipt_transition']}")
    if report["component"]:
        print(f"Component: {report['component']}")
    if report["agents"]:
        print("Agents: " + ", ".join(report["agents"]))
    if report["capabilities"]:
        print("Capabilities: " + ", ".join(report["capabilities"]))
    print("  ".join(f"{name} {count}" for name, count in report["summary"].items()))
    for op in report["operations"]:
        print(f"  {op['action']:8} {op['path']} — {op['reason']}")
    for message in report["diagnostics"] + report["unverified"]:
        print(message)
    print(
        "Ready for review."
        if report["ready"]
        else "Blocked. Resolve the findings and preview again."
    )
    print(f"Preview digest: {report['digest']}")


def cmd_unapply(args: argparse.Namespace) -> None:
    plan = preview_unapply(Path(args.target), mode=args.mode)
    if args.json:
        print(plan.to_json())
    else:
        _display(plan.document)
    if not plan.document["ready"]:
        raise SystemExit(1)


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "unapply",
        help="Preview safe removal of a pack-based installation",
        description="Read-only removal preview. Keeps project templates by default. Execution is unavailable.",
        allow_abbrev=False,
    )
    parser.add_argument("--target", default=".", help=paths.TARGET_HELP)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--include-templates",
        dest="mode",
        action="store_const",
        const="include-templates",
        help="Also preview removal of verified, untouched templates",
    )
    modes.add_argument(
        "--forget-templates",
        dest="mode",
        action="store_const",
        const="forget-templates",
        help="Keep templates and preview giving up future automatic cleanup",
    )
    parser.add_argument("--json", action="store_true", help="Print the versioned JSON preview")
    parser.set_defaults(func=cmd_unapply, mode="default")
