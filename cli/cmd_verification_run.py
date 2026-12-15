# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""`govkit verification-run`: build a run for the Product Definition Graph, then post it.

`build` reads the target and its baseline tag, and writes one document. It
opens no connection. `push` is the separate, explicit step that sends that
document's `request`, with an address and a token from the environment.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import (
    agent_runs,
    baseline_tag,
    paths,
    pdg_signin,
    scenario_identity,
    verification_push,
    verification_run,
)
from .artifact_publication import publish_assessment

# The graph's code for a result whose digest is not the one it indexed.
DIGEST_CONTRACT_MISMATCH = "VERIFICATION_DIGEST_CONTRACT_MISMATCH"
DEFINITION_DRIFT = "VERIFICATION_DEFINITION_DRIFT"
VERIFICATION_INVALID = "VERIFICATION_INVALID"
REVISION_MISMATCH = "VERIFICATION_REVISION_MISMATCH"


def cmd_build(args: argparse.Namespace) -> None:
    target = Path(args.target).resolve()
    if not target.is_dir():
        _refuse(f"target directory '{target}' does not exist.")
    try:
        stated = args.baseline
        if stated is None:
            # Derived from Git, never guessed: the nearest baseline tag by ancestry,
            # and an error when there is none or more than one (ADR 0037).
            stated = baseline_tag.resolve(target).tag
        facts = verification_run.check_facts(
            run_reference=args.run_reference,
            repository=args.repository,
            baseline_tag=stated,
            build_reference=args.build_ref,
            artifact_reference=args.artifact,
            digest_version=args.digest_contract,
        )
        # None when the option was not given: the document then holds no agent runs at all.
        records = None
        if args.run_record:
            # Counted before any is read, so the bound is on what is read.
            agent_runs.check_count(len(args.run_record))
            records = [agent_runs.load(Path(path)) for path in args.run_record]
        document = verification_run.build(target, facts, run_records=records)
    except (
        verification_run.RunError,
        baseline_tag.BaselineError,
        ValueError,
        RecursionError,
    ) as exc:
        _refuse(str(exc))
    if args.output is not None:
        try:
            if not args.output:
                raise ValueError("empty output")
            publish_assessment(document, target, Path(args.output))
        except (OSError, ValueError):
            _refuse(
                "the output must be a new file outside the target; "
                "an existing file is never replaced."
            )
    else:
        print(json.dumps(document, indent=2))
    print(verification_run.render(document), file=sys.stderr)
    sys.exit(verification_run.exit_code(document))


def cmd_push(args: argparse.Namespace) -> None:
    try:
        document = verification_push.read_run(Path(args.run))
    except verification_push.PushError as exc:
        _refuse(str(exc))
    request = document["request"]
    # A document from before the version was stated was built under version 1.
    digest_version = document.get("revision_digest_contract_version", 1)
    if request is None:
        # Not a failure of the build: the default branch is often ahead of the baseline.
        print(verification_run.render(document))
        print("Nothing was sent to the graph.")
        sys.exit(verification_push.EXIT_RECORDED)
    base_url = os.environ.get(verification_push.URL_ENV)
    names = verification_push.CREDENTIAL
    if not base_url or not any(os.environ.get(name) for name in vars(names).values()):
        _refuse(
            f"set {verification_push.URL_ENV} to the graph's address, and "
            f"{names.client_id} and {names.client_secret} to sign in or "
            f"{names.token} to a service token. None is read from the repository "
            "or an option."
        )
    try:
        # Settled before anything is asked: a wrong setting sends nothing.
        pdg_signin.uses_sign_in(names, os.environ)
        verification_push.endpoint(base_url)
    except (pdg_signin.SettingError, verification_push.PushError) as exc:
        _refuse(str(exc))
    reference, count = request["run_reference"], len(request["results"])
    built, accepted = request, None
    try:
        scored = any("measurement" in result for result in request["results"])
        if scored or verification_push.states_definition(request):
            # Asked only for a request that carries a score or states its definition,
            # whatever version the document states. The read holds no token.
            accepted = verification_push.accepted_version(base_url)
            if accepted < verification_run.DEFINITION_VERSION and (
                verification_push.states_definition(request)
            ):
                request = verification_push.without_statement(request)
                print(
                    f"The graph reports verification run contract version {accepted}, "
                    "which takes no stated definition. The run is sent without it; build "
                    "compared the definition with the baseline tag."
                )
            if accepted < verification_run.DEFINITION_VERSION and (
                verification_push.AGENT_RUNS in request
            ):
                request = verification_push.without_agent_runs(request)
                print(
                    f"The graph reports verification run contract version {accepted}, "
                    "which takes no agent runs. The run is sent without them."
                )
            if scored and accepted < verification_run.MEASUREMENT_VERSION:
                request = verification_push.without_measurements(request)
                print(
                    f"The graph reports verification run contract version {accepted}, "
                    "which accepts no score. The outcomes are sent without the scores."
                )
    except verification_push.PushError as exc:
        _refuse(str(exc))
    except verification_push.Unanswered as silent:
        print(
            f"No usable answer about what the graph accepts: {silent}. "
            f"Run {reference} was not sent.",
            file=sys.stderr,
        )
        sys.exit(verification_push.EXIT_UNANSWERED)
    try:
        # After the graph said what it accepts, so a graph that does not answer
        # costs no sign-in. A token given directly is returned as it is.
        token = verification_push.service_token(base_url, os.environ)
    except pdg_signin.SettingError as exc:
        _refuse(str(exc))
    except pdg_signin.SignInRefused as refused:
        print(
            f"The identity provider refused the sign-in ({refused.status} {refused.code}). "
            f"Run {reference} was not sent.",
            file=sys.stderr,
        )
        sys.exit(verification_push.EXIT_REFUSED)
    except verification_push.Unanswered as silent:
        print(
            f"No usable answer while signing in: {silent}. Run {reference} was not sent.",
            file=sys.stderr,
        )
        sys.exit(verification_push.EXIT_UNANSWERED)
    try:
        created = verification_push.post(base_url, request, token=token)
    except verification_push.PushError as exc:
        _refuse(str(exc))
    except verification_push.Refused as refused:
        print(
            f"The graph refused run {reference} ({refused.status} {refused.code}). "
            "Nothing was recorded.",
            file=sys.stderr,
        )
        for name in refused.names:
            print(f"  {name}", file=sys.stderr)
        if refused.code == REVISION_MISMATCH:
            print(
                "  A baseline keeps the revision digest contract version it was indexed "
                f"under. This run was built under version {digest_version}; if the "
                "baseline has another, build again with --digest-contract.",
                file=sys.stderr,
            )
        for line in _refusal_notes(refused, built, accepted, digest_version):
            print(f"  {line}", file=sys.stderr)
        sys.exit(verification_push.EXIT_REFUSED)
    except verification_push.Unanswered as silent:
        print(
            f"No usable answer for run {reference}: {silent}. Whether it was recorded "
            "is not known; sending the same run again is safe.",
            file=sys.stderr,
        )
        sys.exit(verification_push.EXIT_UNANSWERED)
    carried = len(request.get(verification_push.AGENT_RUNS) or ())
    if created:
        also = f" and {carried} self-reported agent run(s)" if carried else ""
        print(f"The graph recorded run {reference} with {count} result(s){also}.")
    else:
        print(f"The graph already held run {reference}, unchanged. Nothing was written.")
    sys.exit(verification_push.EXIT_RECORDED)


def _refusal_notes(refused, built: dict, accepted: int | None, digest_version: int) -> list[str]:
    """What a person can do about a refusal that concerns the stated definition."""
    notes = []
    if refused.code == DIGEST_CONTRACT_MISMATCH:
        held = refused.digest_version
        notes.append(
            f"This run was built under revision digest contract version {digest_version}"
            + (
                f" and the graph indexed the baseline under version {held}. Build again "
                f"with --digest-contract {held}."
                if held
                else ". Build again with the version the baseline was indexed under, "
                "using --digest-contract."
            )
        )
    if refused.code == DEFINITION_DRIFT:
        notes.append(
            "The definition this run states is not the one the graph indexed for the "
            "baseline. If the tag was indexed before it last moved, or never, a person "
            "runs govkit baseline publish; a definition that changed needs a new baseline."
        )
    if (
        refused.code == VERIFICATION_INVALID
        and "definition" in refused.names
        and not verification_push.states_definition(built)
    ):
        # Only when the graph named the field: another refusal is about something else.
        notes.append(
            "This run states no definition, which this graph requires. Build it again "
            "with this version of GovKit."
        )
    if any(name.startswith(verification_push.AGENT_RUNS) for name in refused.names):
        notes.append(
            "The refusal names the agent runs, which come from a run record. To send the "
            "results alone, build the run again without --run-record."
        )
    if accepted is not None and refused.accepts is not None and refused.accepts != accepted:
        notes.append(
            f"The graph reported version {accepted} before the post and its refusal states "
            f"version {refused.accepts}: it may be between two releases. Push the same run "
            "again."
        )
    return notes


def _refuse(message: str) -> None:
    """Exit 2, so a caller can tell a run that could not start from one with nothing to send."""
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(verification_run.EXIT_REFUSED)


def register(subparsers) -> None:
    """Register the `verification-run` subcommand."""
    parser = subparsers.add_parser(
        "verification-run",
        help="Build a verification run for the Product Definition Graph, offline",
    )
    actions = parser.add_subparsers(dest="action", required=True)
    build = actions.add_parser(
        "build",
        help=(
            "Project the recorded results of every feature into one verification run. "
            "A feature whose scenarios or criteria differ from the baseline tag sends "
            "nothing. Sends nothing itself. Exits 0 when a request was built, 1 when "
            "nothing can be sent, 2 when the run could not start and 3 when a feature's "
            "definition changed since the baseline, whatever else was built."
        ),
    )
    build.add_argument("--target", default=".", help=paths.TARGET_HELP)
    build.add_argument(
        "--baseline",
        default=None,
        metavar="TAG",
        help=(
            "The baseline tag the graph has indexed, in place of the nearest "
            f"{baseline_tag.PREFIX}* tag that is an ancestor of the current commit. A "
            "result is sent only when the tag holds its scenario or criterion at the "
            "same revision."
        ),
    )
    build.add_argument(
        "--digest-contract",
        type=int,
        choices=scenario_identity.CONTRACT_VERSIONS,
        default=scenario_identity.CONTRACT_VERSION,
        metavar="VERSION",
        help=(
            "The revision digest contract version the graph indexed the baseline under: "
            "1 or 2 (default 2). A baseline keeps the version it was indexed with, and "
            "GovKit cannot read it here. The graph refuses a run built under the wrong "
            "one only where that changes a digest; see docs/VERIFICATION_RUN.md."
        ),
    )
    build.add_argument(
        "--repository", required=True, metavar="OWNER/NAME", help="The indexed repository."
    )
    build.add_argument(
        "--run-reference",
        required=True,
        metavar="SYSTEM:RUN-ID",
        help="The run's own name in the graph, such as github:1234567890-1.",
    )
    build.add_argument(
        "--build-ref", required=True, metavar="REF", help="The CI run's identifier or address."
    )
    build.add_argument(
        "--artifact",
        required=True,
        metavar="URL",
        help="An https:// address of the report for this run. It is stored, never fetched.",
    )
    build.add_argument(
        "--run-record",
        action="append",
        default=None,
        metavar="FILE",
        help=(
            "A self-reported run record an agent wrote about its rounds of work, at the "
            "path a person gave it. For each feature it names that this run sends a "
            "result for, the run carries the record's codes and counts. May be given "
            "more than once, up to 50 times. GovKit does not check a record, and it is not evidence; an "
            "unusable one stops the build. There is no default path."
        ),
    )
    build.add_argument(
        "--output",
        default=None,
        metavar="FILE",
        help=(
            "Write the document to a new file outside the target, in place of "
            "standard output. An existing file is never replaced."
        ),
    )
    build.set_defaults(func=cmd_build)
    push = actions.add_parser(
        "push",
        help=(
            "Post the request of a built run to the graph. The address comes from the "
            "environment, with either a service token or a client identifier and secret "
            "that are exchanged for a fresh one. A run that carries scores first asks the "
            "graph's /health what it accepts, and goes without them to a graph that "
            "accepts none. Exits 0 when the run is recorded, already "
            "recorded or there is nothing to send, 1 when the graph refused it or the "
            "sign-in was refused, 3 when there was no usable answer and 2 when the push "
            "could not start."
        ),
    )
    push.add_argument(
        "--run",
        required=True,
        metavar="FILE",
        help="The document `verification-run build --output` wrote.",
    )
    push.set_defaults(func=cmd_push)
