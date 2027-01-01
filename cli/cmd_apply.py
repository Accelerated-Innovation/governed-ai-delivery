#!/usr/bin/env python3
# Copyright 2026 Accelerated Innovation
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
"""govkit apply — install an agent spec kit into a target project."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from . import paths, version
from .agent_layout import AGENT_LAYOUTS, canonical_agent
from .apply_preset import apply_preset
from .compat import is_ui_type, validate_level_type
from .install_common import (
    copy_governed_or_shared,
    install_agent_file,
    post_install_finalize,
    print_agent_notice,
    resolve_path_scoped_dests,
    stop_on_unreadable_pack_lock,
)
from .manifest import load_manifest, resolve_options, resolve_variant_files
from .marker import read_govkit_marker, warn_legacy_deprecation, write_govkit_marker
from .overlay import apply_rule_overrides, load_overlay
from .stack_select import apply_stack_overlay, print_detection_summary, resolve_stack_choice

if TYPE_CHECKING:
    from .detect import RepoProfile


def _cmd_apply_detect_dry_run(target: Path, args: argparse.Namespace, manifest: dict) -> None:
    """`govkit apply --detect`: print the inferred configuration and exit
    without writing anything to the target.

    Useful before a real apply so the user can confirm the inferred stack
    matches their expectations, and for CI scripts that want to log what
    govkit would do without committing to a write.
    """
    from .detect import build_profile, infer_stack

    profile = build_profile(target)
    inferred_stack, inferred_confidence = infer_stack(profile)

    # The per-type stack default differs (e.g. data -> python-dbt), so resolving
    # the stack requires a concrete type. When --type isn't given, real apply
    # prompts and pressing Enter yields the manifest default — use that same
    # default here so the reported stack matches the reported type instead of a
    # hardcoded 'api'.
    cli_type = getattr(args, "type", None)
    default_type = manifest.get("options", {}).get("type", {}).get("default", "api")
    type_value = cli_type or default_type
    type_display = cli_type or f"{default_type} (default)"
    validate_level_type(getattr(args, "level", None), type_value)

    cli_stack = getattr(args, "stack", None)
    if is_ui_type(type_value) and cli_stack:
        print(
            f"Error: --type {type_value} is a standalone UI project type "
            "and does not support --stack. Select the UI framework with "
            "--type only.",
            file=sys.stderr,
        )
        sys.exit(1)

    chosen_stack, stack_source, _, _ = resolve_stack_choice(
        cli_stack, type_value, profile, inferred_stack, inferred_confidence, target,
    )

    print(f"\n[dry-run --detect] govkit apply would target: {target}\n")
    print_detection_summary(
        profile, inferred_stack, inferred_confidence,
        chosen_stack, stack_source,
    )
    print("\nProposed configuration:")
    print(f"  agent:  {getattr(args, 'agent', None) or '(none)'}")
    print(f"  level:  {getattr(args, 'level', None) or '(prompted)'}")
    print(f"  type:   {type_display}")
    print(f"  ci:     {getattr(args, 'ci', None) or '(prompted)'}")
    if is_ui_type(type_value):
        print("  stack:  (not applicable — standalone UI type)")
    else:
        print(f"  stack:  {chosen_stack}  (source: {stack_source})")
    print("\nNo files written. Re-run without --detect to apply.")


def _create_features_dir_if_missing(target: Path) -> None:
    """Create `features/` under target if absent. Idempotent."""
    features_dir = target / "features"
    if not features_dir.exists():
        features_dir.mkdir(parents=True)
        print(f"  Created {features_dir} (empty)")


def _ensure_features_dir(target: Path, level: str) -> None:
    """L3 ships agent rules + architecture contracts only. L4/L5 also get an
    empty `features/` so `govkit init <feature>` has somewhere to scaffold."""
    if level == "3":
        return
    _create_features_dir_if_missing(target)


def _apply_variant_install(
    target: Path, args: argparse.Namespace, manifest: dict, agent_dir: Path,
    prior_applied_at: str | None, force: bool, baseline: str,
) -> tuple[dict, RepoProfile | None]:
    """Variant-based manifest path (new format used by all 3 production agents).

    Returns `(marker, profile)` so the caller can thread both into
    `post_install_finalize` and skip one marker read + one repo-tree walk.
    """
    print(f"\nApplying govkit agent '{args.agent}' to {target}\n")
    options = resolve_options(manifest, args)
    validate_level_type(options.get("level"), options.get("type"))
    level = options.get("level", "3")

    stack_meta, stack_assumption, options, profile = apply_stack_overlay(
        target, getattr(args, "stack", None), options, prior_applied_at, force,
    )

    print(f"\n  Configuration: {options}\n")
    files, shared, governed = resolve_variant_files(manifest, options)

    # Stack rule overrides: when the active overlay ships rules, they
    # replace the type defaults for the overlapping entries before install.
    stack_overlay = load_overlay((stack_meta or {}).get("id", "")) if stack_meta else None
    files = apply_rule_overrides(files, stack_overlay, args.agent)
    files = resolve_path_scoped_dests(files, target)

    print("Agent files:")
    for entry in files:
        install_agent_file(agent_dir, entry, target, prior_applied_at)

    print("\nGoverned contracts (skip if present):")
    copy_governed_or_shared(governed, target, prior_applied_at, force, baseline)
    print("\nShared governance:")
    copy_governed_or_shared(shared, target, prior_applied_at, force, baseline)

    _ensure_features_dir(target, level)

    marker = write_govkit_marker(
        target, args.agent, level, options,
        stack=stack_meta,
        assumptions=[stack_assumption] if stack_assumption else [],
    )
    return marker, profile


def _apply_legacy_install(
    target: Path, args: argparse.Namespace, manifest: dict, agent_dir: Path,
    prior_applied_at: str | None, force: bool, baseline: str,
) -> tuple[dict | None, None]:
    """Pre-variant flat-manifest path; retained for back-compat with custom agents.

    Returns `(None, None)` — legacy manifests don't write a govkit marker,
    so `post_install_finalize` will read from disk if needed (it'll find
    nothing and no-op cleanly).
    """
    print(f"\nApplying govkit agent '{args.agent}' to {target}\n")
    print("Agent files:")
    for entry in manifest["files"]:
        install_agent_file(agent_dir, entry, target, prior_applied_at)

    print("\nShared governance:")
    copy_governed_or_shared(
        manifest.get("shared", []), target, prior_applied_at, force, baseline,
    )

    _create_features_dir_if_missing(target)
    return None, None


def cmd_apply(args: argparse.Namespace) -> None:
    print_agent_notice(args.agent)
    name = getattr(args, "preset", None)
    if args.target is None and not name:
        print("Error: --target is required without --preset.", file=sys.stderr)
        sys.exit(2)
    if not name and any(
        getattr(args, key, None)
        for key in ("pdg", "pdg_authority", "agent_architecture", "expected_digest")
    ):
        print(
            "Error: PDG, agent architecture and preview digest options require --preset.",
            file=sys.stderr,
        )
        sys.exit(2)
    target = Path(args.target or ".")
    if name and target.is_symlink():
        print("Error: choose the real project directory instead of a symlink.", file=sys.stderr)
        sys.exit(1)
    target = target.resolve()
    if not target.is_dir():
        print(f"Error: target directory '{target}' does not exist.")
        sys.exit(1)

    if name and args.agent not in AGENT_LAYOUTS:
        print(f"Error: choose --agent from {', '.join(AGENT_LAYOUTS)}.", file=sys.stderr)
        sys.exit(2)
    if name:
        try:
            apply_preset(target, args)
        except (KeyboardInterrupt, EOFError):
            print("\nCancelled. No files written.", file=sys.stderr)
            sys.exit(1)
        except (ValueError, OSError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
        return

    manifest = load_manifest(args.agent)

    # Legacy writes never enter installation.begin(), so check the receipt here.
    from .installation import preview_history
    from .project_settings import has_profile_state, project_settings

    try:
        preview_history(target, args.agent, require_valid=True)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    if getattr(args, "detect", False):
        _cmd_apply_detect_dry_run(target, args, manifest)
        return

    # Preserve the ADR 0048 recovery message before attempting full replay.
    stop_on_unreadable_pack_lock(target)
    if has_profile_state(target):
        try:
            if project_settings(target).delivery:
                raise ValueError("Use govkit upgrade for an accepted delivery profile.")
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
    warn_legacy_deprecation()

    agent_dir = paths.AGENTS_DIR / args.agent

    # Edit-protection (A2): consult any prior marker for applied_at so
    # governed/shared docs the user has edited since last apply are protected.
    prior_marker = read_govkit_marker(target)
    prior_applied_at = prior_marker.get("applied_at") if prior_marker else None
    force = bool(getattr(args, "force", False))
    baseline = f"govkit@{version.GOVKIT_VERSION}"

    # Variant manifests are the post-v0.6 format used by all 3 production
    # agents; the flat path is retained for custom agents on the old layout.
    if "variants" in manifest:
        marker, profile = _apply_variant_install(
            target,
            args,
            manifest,
            agent_dir,
            prior_applied_at,
            force,
            baseline,
        )
    else:
        marker, profile = _apply_legacy_install(
            target,
            args,
            manifest,
            agent_dir,
            prior_applied_at,
            force,
            baseline,
        )

    post_install_finalize(target, args.agent, marker=marker, profile=profile)

    print(f"\nDone. '{args.agent}' spec kit applied to {target}")
    print("\nNext step: add your first feature package.")
    print("  govkit init <feature-name> --target <target>   # scaffold from a starter template")
    print("  or drop a feature folder manually into features/")


def register(subparsers) -> None:
    """Register the `apply` subcommand and its arguments."""
    p = subparsers.add_parser("apply", help="Apply an agent spec kit to a target project")
    p.add_argument("--agent", required=True, type=canonical_agent, help="Agent name (grok-build also accepts cursor, desktop app only)")
    p.add_argument("--target", help=paths.TARGET_HELP + " (defaults to . with --preset)")
    bundle = p.add_mutually_exclusive_group()
    bundle.add_argument(
        "--preset",
        choices=["spec-driven", "genai"],
        help="Install spec-driven delivery packs. GenAI includes the full workflow plus model evaluation and guardrails.",
    )
    p.add_argument(
        "--pdg",
        action="store_true",
        help="Prepare PDG baseline and verification reporting templates for either preset.",
    )
    p.add_argument(
        "--pdg-authority",
        action="store_true",
        help="Prepare the independent PDG authority gate for either preset.",
    )
    p.add_argument(
        "--agent-architecture",
        action="store_true",
        help="Also select skill-oriented-agent-architecture for an API or CLI.",
    )
    p.add_argument(
        "--expected-digest", help="Approve the exact fully specified --preset --detect preview."
    )
    bundle.add_argument(
        "--level",
        choices=["3", "4", "5"],
        default=None,
        help="Maturity level (prompted without --preset)",
    )
    p.add_argument(
        "--type",
        choices=["api", "cli", "ui-react", "ui-angular", "ui-nextjs", "data"],
        default=None,
        help="Project type (default: prompted)",
    )
    p.add_argument(
        "--ci", choices=["github", "azure"], default=None, help="CI platform (default: prompted)"
    )
    p.add_argument(
        "--stack",
        default=None,
        help="Stack overlay id (--preset detects or asks. Level defaults: python-fastapi for api/cli, "
        "python-dbt for data). Run `govkit stack list` to see available stacks.",
    )
    p.add_argument(
        "--detect",
        action="store_true",
        help="Dry-run: run repo inference, print the proposed config, and exit "
        "without writing anything to the target",
    )
    p.add_argument(
        "--force",
        action="store_true",
        help="Legacy only. Override edit-protection and overwrite user-edited governed/shared "
        "docs (those carrying a govkit:editable header)",
    )
    p.set_defaults(func=cmd_apply)
