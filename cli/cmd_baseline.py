# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""`govkit baseline`: the baseline tag of a repository.

`check` compares each feature's definition in the working tree with the same
feature at the baseline tag. It reads files and Git, writes nothing and opens
no connection. A project needs no Product Definition Graph to use it.

`publish` asks the Product Definition Graph to index the baseline tag. It is
the only action here that opens a connection, and only a project that has a
graph uses it. It creates no tag and pushes none.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import (
    baseline_drift,
    baseline_publish,
    baseline_tag,
    baseline_tree,
    paths,
    pdg_signin,
    scenario_identity,
)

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


def cmd_publish(args: argparse.Namespace) -> None:
    target = Path(args.target).resolve()
    if not target.is_dir():
        _refuse(f"target directory '{target}' does not exist.")
    try:
        baseline = baseline_tag.resolve(target, args.baseline)
        baseline_publish.request(args.repository, baseline.tag)
    except (baseline_tag.BaselineError, baseline_publish.PublishError) as exc:
        _refuse(str(exc))
    base_url = os.environ.get(baseline_publish.URL_ENV)
    names = baseline_publish.CREDENTIAL
    if not base_url or not any(os.environ.get(name) for name in vars(names).values()):
        _refuse(
            f"set {baseline_publish.URL_ENV} to the graph's address, and "
            f"{names.client_id} and {names.client_secret} to sign in or "
            f"{names.token} to a service token. None is read from the repository "
            "or an option."
        )
    tag = baseline.tag
    try:
        # Settled before anything is asked: a wrong setting sends nothing.
        pdg_signin.uses_sign_in(names, os.environ)
        baseline_publish.endpoint(base_url)
        token = baseline_publish.service_token(base_url, os.environ)
    except (pdg_signin.SettingError, baseline_publish.PublishError) as exc:
        _refuse(str(exc))
    except pdg_signin.SignInRefused as refused:
        print(
            f"The identity provider refused the sign-in ({refused.status} {refused.code}). "
            f"Baseline {tag} was not sent.",
            file=sys.stderr,
        )
        sys.exit(baseline_publish.EXIT_REFUSED)
    except baseline_publish.Unanswered as silent:
        print(
            f"No usable answer while signing in: {silent}. Baseline {tag} was not sent.",
            file=sys.stderr,
        )
        sys.exit(baseline_publish.EXIT_UNANSWERED)
    try:
        report = baseline_publish.publish(base_url, args.repository, tag, token=token)
    except baseline_publish.PublishError as exc:
        _refuse(str(exc))
    except baseline_publish.Refused as refused:
        print(
            f"The graph refused baseline {tag} ({refused.status} {refused.code}). "
            "Nothing was indexed.",
            file=sys.stderr,
        )
        hint = _REFUSAL_HINTS.get(refused.code)
        if hint:
            print(f"  {hint}", file=sys.stderr)
        sys.exit(baseline_publish.EXIT_REFUSED)
    except baseline_publish.Unanswered as silent:
        print(
            f"No usable answer for baseline {tag}: {silent}. Whether it was indexed is "
            "not known; publishing the same baseline again is safe.",
            file=sys.stderr,
        )
        sys.exit(baseline_publish.EXIT_UNANSWERED)
    print(baseline_publish.render(report))
    found = baseline_publish.findings(report, baseline.commit)
    if baseline_publish.COMMIT_DIFFERS in found:
        print(
            f"{baseline_publish.COMMIT_DIFFERS}: the graph indexed {tag} at commit "
            f"{report.commit[:12]}, and the local tag is at commit {baseline.commit[:12]}. "
            "Fetch the tag, or tag a new baseline.",
            file=sys.stderr,
        )
    if baseline_publish.PACKAGE_FAILED in found:
        print(
            f"{baseline_publish.PACKAGE_FAILED}: the graph did not index "
            f"{report.failures} package(s) of {tag}.",
            file=sys.stderr,
        )
    sys.exit(baseline_publish.EXIT_REFUSED if found else baseline_publish.EXIT_INDEXED)


# What a person does next for a refusal the graph publishes. Keyed by its code.
_REFUSAL_HINTS = {
    "REQUIREMENTS_REPOSITORY_UNKNOWN": (
        "The repository is not registered with the graph. GovKit sends the name in lower "
        "case; check --repository against the names the graph is configured with."
    ),
    "BASELINE_TAG_NOT_FOUND": (
        "The graph reads the tag from the Git host: push the tag, and check that the "
        "repository is the one the graph is configured for."
    ),
    "BASELINE_TAG_MOVED": (
        "The graph holds this tag at another commit. A baseline tag is not moved: "
        "tag a new baseline."
    ),
    "INGEST_IN_PROGRESS": "The graph is indexing this repository now. Publish again later.",
    "INSUFFICIENT_SCOPE": "The graph indexes a baseline only for the service role.",
}


def _refuse(message: str) -> None:
    """Exit 2, so a caller can tell a check that could not start from drift."""
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(EXIT_NOT_STARTED)


def register(subparsers) -> None:
    """Register the `baseline` subcommand."""
    parser = subparsers.add_parser(
        "baseline",
        help=(
            "Compare feature definitions with the repository's baseline tag, offline, "
            "or ask the Product Definition Graph to index the tag"
        ),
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
    publish = actions.add_parser(
        "publish",
        help=(
            "Ask the Product Definition Graph to index the baseline tag. Sends the "
            "repository and the tag and nothing else; the graph reads the tag from the "
            "Git host, so it must be pushed. Creates no tag. Publishing an indexed "
            "baseline again changes nothing. The address and the credential come from "
            "the environment. Exits 0 when the graph indexed the tag at the local tag's "
            "commit, 1 when it refused, indexed another commit or left a package out, "
            "2 when the request could not start and 3 when the graph gave no usable answer."
        ),
    )
    publish.add_argument("--target", default=".", help=paths.TARGET_HELP)
    publish.add_argument(
        "--repository",
        required=True,
        metavar="OWNER/NAME",
        help="The repository as the graph knows it, `owner/name`.",
    )
    publish.add_argument(
        "--baseline",
        default=None,
        metavar="TAG",
        help=(
            "The baseline tag to publish, in place of the nearest "
            f"{baseline_tag.PREFIX}* ancestor. It must be a tag."
        ),
    )
    publish.set_defaults(func=cmd_publish)
