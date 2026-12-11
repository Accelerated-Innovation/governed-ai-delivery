# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""govkit conform — local/JSON views of explicit check and evidence states."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import baseline_tag, feature_verdict, paths
from .change_conformance import feature_verdict_document, inspect_change
from .check_models import Identity
from .conformance import inspect_repository, render_report
from .schema_validation import canonical_json, read_document
from .workflow_store import load_workflow_plan
from .workflows import parse_request


def cmd_conform(args: argparse.Namespace) -> None:
    target = Path(args.target).absolute()
    # With --feature, 1 means "continue", so a run that could not start is 2.
    refused = 2 if args.feature is not None else 1
    try:
        arguments = read_document(Path(args.pack_arguments)) if args.pack_arguments else {}
        if not isinstance(arguments, dict):
            raise ValueError("Pack arguments must map check IDs to arrays of strings")
        identity = Identity(target.name, revision=args.revision, observed_at=args.observed_at)
        if args.baseline is not None and args.feature is None:
            raise ValueError("--baseline requires --feature")
        if args.request:
            if not args.base and args.feature is not None:
                # With no stated base, the change is everything since the baseline.
                try:
                    found = baseline_tag.resolve(target, args.baseline)
                    doubt = None if args.baseline else baseline_tag.hidden_by_shallow(target)
                    if doubt is not None:
                        # A cut-off parent may hide a nearer tag: nothing runs from this one.
                        raise doubt
                    args.base = found.commit
                except baseline_tag.BaselineError as exc:
                    if args.baseline is not None:
                        raise ValueError(f"The stated baseline cannot be used: {exc}") from None
                    if exc.code == baseline_tag.NO_BASELINE:
                        # A shallow clone that holds a tag it cannot place says so.
                        exc = baseline_tag.hidden_by_shallow(target) or exc
                    if exc.code != baseline_tag.NO_BASELINE:
                        # A tag that exists and cannot be chosen is said, not hidden
                        # behind the request for a base.
                        raise ValueError(
                            f"No --base was given and the baseline cannot be chosen: {exc}"
                        ) from None
            if not args.base or not args.policy_target:
                raise ValueError(
                    "Change conformance requires --base and a separate trusted --policy-target"
                )
            report = inspect_change(
                target,
                parse_request(read_document(Path(args.request))),
                base=args.base,
                policy_target=Path(args.policy_target),
                observed_at=args.observed_at,
                previous=load_workflow_plan(Path(args.plan)) if args.plan else None,
                execute_checks=tuple(args.execute_check + args.execute_pack_check),
                pack_arguments=arguments,
                feature=args.feature,
                baseline=args.baseline,
            )
            if args.revision and args.revision != report.checks.identity.revision:
                raise ValueError("Explicit revision does not match observed Git HEAD")
            summary = (
                f"Workflow: {report.plan.document['workflow']}; {len(report.change['changes'])} changed paths from {report.change['base']}\n"
                + render_report(report.checks)
            )
            if args.feature is not None:
                answer = feature_verdict_document(report)
                print(
                    canonical_json(answer)
                    if args.json
                    else summary + "\n\n" + feature_verdict.render(answer)
                )
                sys.exit(answer["exit_code"])
        else:
            if args.feature is not None:
                raise ValueError("--feature requires --request, --base and --policy-target")
            if args.base or args.policy_target or args.plan or args.execute_check:
                raise ValueError("Change options require --request")
            report = inspect_repository(
                target,
                identity=identity,
                execute_pack_checks=tuple(args.execute_pack_check),
                pack_arguments=arguments,
            )
            summary = render_report(report)
        print(report.to_json() if args.json else summary)
        if report.exit_code:
            sys.exit(report.exit_code)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(refused)


def register(subparsers) -> None:
    parser = subparsers.add_parser("conform", help="Inspect check results and required evidence")
    parser.add_argument("--target", default=".", help=paths.TARGET_HELP)
    parser.add_argument("--json", action="store_true", help="Print versioned raw check results")
    parser.add_argument(
        "--execute-pack-check",
        action="append",
        default=[],
        metavar="CHECK_ID",
        help="Explicitly execute a selected pinned control; repeat for multiple controls",
    )
    parser.add_argument(
        "--pack-arguments", help="JSON/YAML file mapping pack check IDs to argument arrays"
    )
    parser.add_argument(
        "--revision",
        help="Revision annotation for repository reports; must match Git HEAD with --request",
    )
    parser.add_argument(
        "--observed-at", help="Explicit ISO timestamp annotation; omitted stays unknown"
    )
    parser.add_argument(
        "--request", help="Accepted normalized local request; enables actual-change conformance"
    )
    parser.add_argument(
        "--base", help="Explicit Git base commit/ref selected by the trusted caller"
    )
    parser.add_argument(
        "--policy-target",
        help="Separate trusted checkout containing accepted profile, config and pinned resources",
    )
    parser.add_argument(
        "--plan", help="Optional prior workflow plan to check for stale requirements"
    )
    parser.add_argument(
        "--feature",
        metavar="NAME",
        help="With --request: also judge this feature's scenarios and criteria, and answer "
        "done (exit 0), continue (1) or escalate (3); 2 means the run could not start",
    )
    parser.add_argument(
        "--baseline",
        metavar="TAG",
        help="With --feature: the baseline tag the feature's definition is compared with, "
        f"in place of the nearest {baseline_tag.PREFIX}* tag behind the current commit. A "
        "definition that differs from its baseline answers escalate. With no stated tag and "
        "no such tag in the repository, nothing is compared",
    )
    parser.add_argument(
        "--execute-check",
        action="append",
        default=[],
        metavar="CHECK_ID",
        help="Explicitly run a selected trusted command or pinned control for the change",
    )
    parser.set_defaults(func=cmd_conform)
