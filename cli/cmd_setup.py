# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Install a project-local setup skill without selecting policy or packs."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import paths
from .agent_layout import AGENT_LAYOUTS, canonical_agent
from .install_common import AGENT_HELP, print_agent_notice
from .pack_store import skill_conflicts
from .setup_skill import NAME, setup_skill


def cmd_setup(args: argparse.Namespace) -> None:
    print_agent_notice(args.agent)
    try:
        result, path = setup_skill(Path(args.target), args.agent, preview=args.preview)
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    print(f"govkit-setup: {result} at {path}")
    for notice in skill_conflicts(Path(args.target), args.agent, (NAME,)):
        print(f"Review: {notice}")
    if args.preview:
        print("Pack-based setup records installation history in .govkit/installation.json.")
        print("Preview only. No files written.")
        return
    print(f"Open the project in {args.agent} and send this prompt.")
    print(
        "Use the govkit-setup skill to configure this project. "
        "Explain your recommendations and show me the changes before applying them."
    )


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "setup",
        help="Install the guided setup skill for one agent in this project",
        description="Install only the optional govkit-setup skill. For a direct "
                    "spec-driven installation, use govkit apply --preset spec-driven --agent AGENT. "
                    "Preview removal of the whole project installation with govkit unapply.",
    )
    parser.add_argument(
        "--agent", required=True, type=canonical_agent, choices=sorted(AGENT_LAYOUTS), help=AGENT_HELP
    )
    parser.add_argument("--target", default=".", help=paths.TARGET_HELP)
    parser.add_argument(
        "--preview", action="store_true", help="Show the destination without writing"
    )
    parser.set_defaults(func=cmd_setup)
