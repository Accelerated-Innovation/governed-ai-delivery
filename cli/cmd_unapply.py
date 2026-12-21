# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Review repository removal. Only an explicitly approved execution may write."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import paths
from .schema_validation import canonical_json
from .unapply import preview_unapply
from .unapply_execute import execute_unapply, result


def _display(report):
    print(f"GovKit removal preview ({report['mode']}) for {report['target']}")
    print("Preview only. No files written.")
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


def _execute(args, plan):
    digest = args.expected_digest
    if not args.execute:
        return result(plan, "invalid", "--expected-digest requires --execute.")
    interactive = not args.json and sys.stdin.isatty() and sys.stdout.isatty()
    if not interactive and digest is None:
        return result(
            plan,
            "invalid",
            "Supply --expected-digest from a reviewed preview for unattended or JSON execution.",
        )
    if not plan.document["ready"]:
        return result(plan, "blocked", *plan.document["diagnostics"])
    if interactive:
        _display(plan.document)
        if digest is not None and digest != plan.document["digest"]:
            return result(plan, "stale", "Digest mismatch. Review the new preview.")
        digest = plan.document["digest"]
        try:
            answer = input("Apply these repository changes? [y/N] ")
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer.strip().lower() not in ("yes", "y"):
            return result(plan, "declined", "Cancelled. No files written.")
    return execute_unapply(Path(args.target), mode=args.mode, expected_digest=digest)


def cmd_unapply(args: argparse.Namespace) -> None:
    plan = preview_unapply(Path(args.target), mode=args.mode)
    if not args.execute and args.expected_digest is None:
        if args.json:
            print(plan.to_json())
        else:
            _display(plan.document)
        if not plan.document["ready"]:
            raise SystemExit(1)
        return

    outcome = _execute(args, plan)
    if args.json:
        print(canonical_json(outcome))
    else:
        print(f"GovKit removal {outcome['status']} for {outcome['target']}")
        if outcome["committed"]:
            print(
                f"Applied {len(outcome['applied'])} changes. Receipt: {outcome['receipt_transition']}"
            )
        for message in outcome["diagnostics"]:
            print(message)
        if outcome["recovery"]:
            print(f"Private recovery journal: {outcome['recovery']['journal']}")
            for path in outcome["recovery"]["paths"]:
                print(f"  Reconcile {path}")
    if outcome["status"] == "invalid":
        raise SystemExit(2)
    if outcome["status"] not in ("completed", "no-op", "declined"):
        raise SystemExit(1)


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "unapply",
        help="Preview or remove GovKit from one project, keeping templates by default",
        description=(
            "Preview the whole pack-based installation or standalone setup skill.\n"
            "Restore verified agent edits and keep project templates by default.\n"
            "Legacy and migrated installations require separate migration guidance."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples\n"
            "  govkit unapply --target apps/api          Preview one component\n"
            "  govkit unapply --execute                  Review and confirm in a terminal\n"
            "  govkit unapply --include-templates        Preview cleanup now or later\n"
            "  govkit unapply --forget-templates         Preview giving up future cleanup\n\n"
            "For automation, review --json and repeat the same target and mode with\n"
            "--execute --expected-digest DIGEST. An earlier approval expires on drift.\n"
            "Resolve CI dependencies first. This command leaves the Python CLI installed."
        ),
        allow_abbrev=False,
    )
    parser.add_argument("--target", default=".", help=paths.TARGET_HELP)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--include-templates",
        dest="mode",
        action="store_const",
        const="include-templates",
        help="Remove eligible untouched templates now or after default removal",
    )
    modes.add_argument(
        "--forget-templates",
        dest="mode",
        action="store_const",
        const="forget-templates",
        help="Keep templates and give up future automatic cleanup",
    )
    parser.add_argument(
        "--execute", action="store_true", help="Execute the fresh plan after approval"
    )
    parser.add_argument(
        "--expected-digest",
        help="Approve this exact preview with --execute. Required for JSON or unattended execution.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the versioned preview or result without prompting",
    )
    parser.set_defaults(func=cmd_unapply, mode="default")
