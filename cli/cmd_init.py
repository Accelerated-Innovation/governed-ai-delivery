#!/usr/bin/env python3
# Copyright 2026 Accelerated Innovation
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
"""govkit init — scaffold a new feature folder from a starter template."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import paths
from .compat import validate_level_type
from .fs import copy_entry
from .marker import warn_legacy_deprecation
from .project_settings import ProjectSettings, command_settings

# The starter each marker options.type implies. The apply-time type choice is
# recorded precisely so later commands need no re-specification; a data repo
# defaulting its init prompt to backend contradicts that contract.
_MARKER_TYPE_TO_STARTER = {
    "api": "backend",
    "cli": "cli",
    "ui-react": "ui-react",
    "ui-angular": "ui-angular",
    "ui-nextjs": "ui-nextjs",
    "data": "data",
}


def _default_starter_type(marker_type: str | None) -> str:
    """The starter implied by the marker's options.type; backend when the
    marker is absent or carries an unknown type."""
    return _MARKER_TYPE_TO_STARTER.get(marker_type or "", "backend")


def _prompt_starter_type(default: str = "backend") -> str:
    """Interactively prompt for the starter template type."""
    choices = ["backend", "cli", "ui-react", "ui-angular", "ui-nextjs", "data"]
    prompt_text = f"  Feature type? [{' / '.join(choices)}] (default: {default}): "
    answer = input(prompt_text).strip().lower()
    if answer == "":
        answer = default
    if answer not in choices:
        print(f"Error: invalid choice '{answer}'. Must be one of: {', '.join(choices)}")
        sys.exit(1)
    return answer


def _starter_dir_slug(starter_type: str) -> str:
    """Map a starter_type to its bundled directory slug.

    Most types map 1:1 (backend → starter_backend). The Vite React and Angular
    variants share the framework-agnostic starter_ui template. Next.js has a
    dedicated starter_ui_nextjs template because its server-first App Router
    architecture and API boundary are intentionally different.
    """
    if starter_type in ("ui-react", "ui-angular"):
        return "ui"
    if starter_type == "ui-nextjs":
        return "ui_nextjs"
    return starter_type


def _resolve_starter_dir(starter_type: str, level: str) -> Path:
    """Select the level-appropriate starter directory from the bundled govkit templates.

    L3 (Foundations) has no feature starter — `govkit init` is gated to L4+.
    """
    if level == "3":
        raise ValueError(
            "L3 (Governed AI Delivery — Foundations) has no feature starter. "
            "Run 'govkit apply --level 4' first to enable the spec-driven feature workflow."
        )
    bundled = paths.REPO_ROOT / "features"
    slug = _starter_dir_slug(starter_type)
    if level == "5":
        level_dir = bundled / f"starter_{slug}_l5"
        if level_dir.exists():
            return level_dir
    return bundled / f"starter_{slug}"


def _copy_pinned_starter(
    target: Path, destination: Path, settings: ProjectSettings, starter: str
) -> str:
    """Copy only the locked starter files, ignoring any untracked neighbors."""
    from .pack_store import PackOperation, _existing, write_operations
    from .project_settings import project_settings
    from .schema_validation import content_digest

    model = "genai-operations" in settings.capabilities and starter in ("backend", "cli")
    owner = "genai-operations" if model else "delivery-assurance"
    name = f"starter_{_starter_dir_slug(starter)}" + ("_l5" if model else "")
    prefix = f"/features/{name}/"
    operations = []
    try:
        for path, digest in settings.lock["files"].items():
            if settings.lock["owners"][path] != owner or prefix not in path:
                continue
            data = _existing(target, path)
            if data is None or content_digest(data) != digest:
                raise ValueError(f"Restore {name} and run govkit pack verify.")
            output = destination / path.split(prefix, 1)[1]
            operations.append(
                PackOperation(output.relative_to(target).as_posix(), "create", None, data, "team")
            )
        if not operations:
            raise ValueError(f"No pinned {name} template. Run govkit pack verify.")

        def recheck():
            if destination.exists() or project_settings(target) != settings:
                raise ValueError("The project changed. Review the destination and retry.")

        write_operations(target, operations, recheck=recheck)
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}")
        sys.exit(1)
    return name


def cmd_init(args: argparse.Namespace) -> None:
    """Create a new feature folder from the appropriate starter template."""
    target = Path(args.target).resolve()

    settings = command_settings(target, level=args.level)
    if args.level:
        warn_legacy_deprecation()

    # Determine level early so we can gate L3 before any other checks.
    level = settings.legacy_level(args.level)

    if level == "3":
        print(
            "Error: 'govkit init' requires Level 4 (Spec-Driven Add-On) or higher.\n"
            "  Level 3 (Foundations) ships agent rules and architecture contracts only;\n"
            "  it has no features/ directory model.\n"
            "  Run 'govkit apply --level 4 --target <path>' to enable the spec-driven\n"
            "  feature workflow, then re-run 'govkit init'."
        )
        sys.exit(1)

    features_dir = target / "features"
    if not features_dir.exists():
        print(f"Error: no features/ directory found in {target}. Run 'govkit apply' first.")
        sys.exit(1)

    feature_name = args.feature
    feature_dir = features_dir / feature_name
    if (
        features_dir.is_symlink()
        or feature_dir.name != feature_name
        or feature_name in (".", "..")
        or (settings.delivery and feature_name.startswith((".", "starter_")))
    ):
        print("Error: choose a single user feature directory inside features/.")
        sys.exit(1)
    if feature_dir.exists() or feature_dir.is_symlink():
        print(f"Error: feature '{feature_name}' already exists at {feature_dir}")
        sys.exit(1)

    if settings.delivery:
        starter_type = _default_starter_type(settings.facts.project_type)
        if args.starter and args.starter != starter_type:
            print(f"Error: the accepted project type requires --starter {starter_type}")
            sys.exit(1)
        name = _copy_pinned_starter(target, feature_dir, settings, starter_type)
        print(f"Created feature '{feature_name}' from {name}")
    else:
        marker_type = settings.facts.project_type
        starter_type = args.starter or _prompt_starter_type(_default_starter_type(marker_type))
        starter_dir = _resolve_starter_dir(starter_type, level)
        if not starter_dir.exists():
            print(f"Error: starter template not found at {starter_dir}")
            sys.exit(1)
        if starter_type == "data":
            validate_level_type(level, "data", context_flag="--starter")
        copy_entry(starter_dir, feature_dir)
        print(f"\nCreated feature '{feature_name}' from {starter_dir.name} (level {level})")
    print(f"  Location: {feature_dir}")
    print("\nNext steps:")
    print(f"  1. Edit {feature_dir / 'acceptance.feature'} — write your Gherkin scenarios")
    print(f"  2. Edit {feature_dir / 'nfrs.md'} — replace all TBD entries")
    next_step = 3
    if starter_type in ("ui-react", "ui-angular", "ui-nextjs"):
        print(f"  3. Edit {feature_dir / 'design.md'} — define screens, states, and brand use")
        next_step = 4
    agent = settings.agent
    model = "genai-operations" in settings.capabilities if settings.delivery else level == "5"
    for offset, skill in enumerate(_next_skills(starter_type, model)):
        print(f"  {next_step + offset}. Run {_skill_invocation(agent, skill, feature_name)}")


def _next_skills(starter_type: str, model: bool) -> tuple[str, str]:
    """The installed skills a new feature runs next, by area and level.

    UI installs have their own preflight and planning skills and no GenAI
    preflight; L5 backend and CLI installs run GenAI preflight next.
    """
    if starter_type in ("ui-react", "ui-angular", "ui-nextjs"):
        return ("govkit-ui-architecture-preflight", "govkit-ui-spec-planning")
    if model:
        return ("govkit-architecture-preflight", "govkit-genai-preflight")
    return ("govkit-architecture-preflight", "govkit-spec-planning")


def _skill_invocation(agent: str | None, skill: str, feature_name: str) -> str:
    """Render the agent's invocation syntax; an unknown agent is not guessed."""
    if agent == "codex":
        return f"${skill} {feature_name}"
    if agent in ("claude-code", "copilot"):
        return f"/{skill} {feature_name}"
    return f"the `{skill}` skill for {feature_name}"


def register(subparsers) -> None:
    """Register the `init` subcommand and its arguments."""
    p = subparsers.add_parser("init", help="Create a new feature folder from a starter template")
    p.add_argument("feature", help="Feature name (e.g. user-auth, schema-publish)")
    p.add_argument("--target", default=".",
                   help="Path to the target project root (default: current directory)")
    p.add_argument("--starter", choices=["backend", "cli", "ui-react", "ui-angular", "ui-nextjs", "data"], default=None,
                   help="Starter type (from the delivery profile, otherwise prompted)")
    p.add_argument("--level", choices=["3", "4", "5"], default=None,
                   help="Override the level for a legacy installation")
    p.set_defaults(func=cmd_init)
