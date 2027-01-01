#!/usr/bin/env python3
# Copyright 2026 Accelerated Innovation
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
"""govkit list — show available agents and their variant options."""

from __future__ import annotations

import argparse

from . import paths
from .manifest import read_manifest


def cmd_list(_args: argparse.Namespace) -> None:
    print("\nAvailable agents:\n")
    for agent_dir in sorted(paths.AGENTS_DIR.iterdir()):
        if not agent_dir.is_dir():
            continue
        manifest_path = agent_dir / "manifest.json"
        if manifest_path.exists():
            try:
                manifest = read_manifest(agent_dir.name)
            except (ValueError, OSError) as e:
                print(f"  Warning: failed to read {manifest_path}: {e}")
                continue
            name = manifest.get("agent", agent_dir.name)
            desc = manifest.get("description", "")
            options = manifest.get("options", {})
            if "preset_source" in manifest:
                print(f"  {name:<20} {desc} (preset-only)")
            elif options:
                opts_summary = " | ".join(
                    f"{k}: {', '.join(v['choices'])}" for k, v in options.items()
                )
                print(f"  {name:<20} {desc}")
                print(f"  {'':20} options: {opts_summary}")
            else:
                print(f"  {name:<20} {desc}")
    print()


def register(subparsers) -> None:
    """Register the `list` subcommand."""
    p = subparsers.add_parser("list", help="List available agents and their options")
    p.set_defaults(func=cmd_list)
