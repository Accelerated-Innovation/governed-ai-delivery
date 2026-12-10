# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""`govkit baseline`: the baseline tag of a repository.

`check` compares each feature's definition in the working tree with the same
feature at the baseline tag. It reads files and Git, writes nothing and opens
no connection. A project needs no Product Definition Graph to use it.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import baseline_drift, baseline_tag, baseline_tree, paths, scenario_identity

EXIT_EQUAL, EXIT_DRIFT, EXIT_NOT_STARTED = 0, 1, 2


def cmd_check(args: argparse.Namespace) -> None:
    target = Path(args.target).resolve()
    if not target.is_dir():
        _refuse(f"target directory '{target}' does not exist.")
    try:
        baseline, assessment = baseline_tree.check(
            target, args.baseline, args.feature or (), args.digest_contract
        )
    except baseline_tree.CheckError as exc:
        _refuse(str(exc))
    print(baseline_drift.render(assessment, baseline.tag, baseline.commit))
    sys.exit(EXIT_EQUAL if assessment.equal else EXIT_DRIFT)


def _refuse(message: str) -> None:
    """Exit 2, so a caller can tell a check that could not start from drift."""
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(EXIT_NOT_STARTED)


def register(subparsers) -> None:
    """Register the `baseline` subcommand."""
    parser = subparsers.add_parser(
        "baseline",
        help="Compare feature definitions with the repository's baseline tag, offline",
    )
    actions = parser.add_subparsers(dest="action", required=True)
    check = actions.add_parser(
        "check",
        help=(
            "Compare each feature's acceptance.feature and eval_criteria.yaml in the "
            "working tree with the same files at the baseline tag, and list the "
            "scenarios and criteria added, revised or removed, by identifier. The "
            f"baseline is the nearest {baseline_tag.PREFIX}* tag that is an ancestor of "
            "the current commit. Reads files and Git only. Exits 0 when every feature "
            "equals its baseline, 1 when any differs and 2 when the check could not start."
        ),
    )
    check.add_argument("--target", default=".", help=paths.TARGET_HELP)
    check.add_argument(
        "--baseline",
        default=None,
        metavar="TAG",
        help=(
            "The baseline tag to compare with, in place of the nearest "
            f"{baseline_tag.PREFIX}* ancestor. It must be a tag."
        ),
    )
    check.add_argument(
        "--feature",
        action="append",
        metavar="NAME",
        help="Check only this feature. Repeat for several. Default: every feature.",
    )
    check.add_argument(
        "--digest-contract",
        type=int,
        choices=scenario_identity.CONTRACT_VERSIONS,
        default=scenario_identity.CONTRACT_VERSION,
        metavar="VERSION",
        help=(
            "The revision digest contract version to compare under: "
            f"{' or '.join(str(v) for v in scenario_identity.CONTRACT_VERSIONS)}. "
            f"Default {scenario_identity.CONTRACT_VERSION}."
        ),
    )
    check.set_defaults(func=cmd_check)
