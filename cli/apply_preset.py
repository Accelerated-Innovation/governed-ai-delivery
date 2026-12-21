# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Resolve a named bundle for apply without changing the target."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from .compat import is_ui_type
from .detect import RepoProfile, build_profile, framework_stacks
from .overlay import list_overlays
from .preset_selection import preview_preset as preview_preset

# Keep the public parser and installer on the released selection until cutover.

PRESET_LEVELS = {"spec-driven": "4"}
_UI = {"nextjs": "ui-nextjs", "react-vite": "ui-react", "angular": "ui-angular"}
_CI = {"github-actions": "github", "azure-pipelines": "azure"}
_QUESTIONS = {
    "type": "What are you building?",
    "stack": "Which technology stack will you use?",
    "ci": "Which CI provider should the templates support?",
}
_LABELS = {
    "api": "Backend API",
    "cli": "Command-line application",
    "data": "Data project",
    "ui-react": "React UI",
    "ui-angular": "Angular UI",
    "ui-nextjs": "Next.js UI",
    "github": "GitHub Actions",
    "azure": "Azure Pipelines",
}


@dataclass(frozen=True)
class Preset:
    level: str
    type: str
    stack: str | None
    ci: str
    profile: RepoProfile
    stack_detected: bool


def _ask(key: str, choices: list[str]) -> str:
    if not choices:
        raise ValueError(f"No compatible --{key} choices are installed.")
    numbers = {str(i): name for i, name in enumerate(choices, 1)}
    print(f"\n{_QUESTIONS[key]} (--{key})")
    for index, choice in numbers.items():
        label = f" ({_LABELS[choice]})" if choice in _LABELS else ""
        print(f"  {index}. {choice}{label}")
    while True:
        answer = input("Enter a number or name: ").strip().lower()
        if answer in choices:
            return answer
        if answer in numbers:
            return numbers[answer]
        print("Choose a listed option or press Ctrl+C to cancel.")


def _check_target(target: Path) -> None:
    metadata = target / ".govkit"
    if (target / ".govkit.legacy.bak").is_file() and not metadata.exists():
        raise ValueError("Review the interrupted .govkit migration before installing a preset.")
    if metadata.is_symlink() or (metadata.exists() and not metadata.is_dir()):
        raise ValueError("Review the existing .govkit path before installing a preset.")
    if (metadata / "marker.json").is_symlink():
        raise ValueError("Refusing a linked .govkit/marker.json.")
    for name in ("profile.yaml", "resolution.json", "pack-lock.json"):
        path = metadata / name
        if path.exists() or path.is_symlink():
            raise ValueError(
                f"Found {path}. Review the existing profile with govkit profile preview "
                "and govkit pack preview before changing this installation."
            )


def resolve_preset(target: Path, args: argparse.Namespace, manifest: dict) -> Preset | None:
    """Show the same proposal for --detect and install. Only explicit flags bypass review."""
    _check_target(target)
    specs = manifest["options"]
    overlays = {o.id: o.supported_types for o in list_overlays()}
    if args.stack is not None and args.stack not in overlays:
        raise ValueError(f"Unknown --stack {args.stack!r}. Run govkit stack list.")
    if args.stack and args.type and args.type not in overlays[args.stack]:
        raise ValueError(f"--type {args.type} does not support --stack {args.stack}.")

    profile = build_profile(target)
    stacks = set(framework_stacks(profile)) & overlays.keys()
    # A web framework suggests an API. An explicit CLI selection can use
    # the same overlay. A language alone never selects a framework.
    types = {_UI[f] for f in profile.detected_frameworks if f in _UI}
    types.update("data" if "data" in overlays[s] else "api" for s in stacks)
    providers = {_CI[c] for c in profile.detected_ci if c in _CI}
    interactive = not args.detect and sys.stdin is not None and sys.stdin.isatty()
    summary: dict[str, str] = {}
    detected: set[str] = set()

    def choose(key: str, choices: list[str], candidates: set[str]) -> str | None:
        value = getattr(args, key)
        matches = candidates.intersection(choices)
        if value is not None:
            source = "explicit"
        elif len(choices) == 1 and key == "type" and args.stack:
            value = choices[0]
            source = "from --stack"
        elif len(matches) == 1:
            value = next(iter(matches))
            source = "detected"
            detected.add(key)
        else:
            if matches:
                print(f"  Multiple matches for --{key} ({', '.join(sorted(matches))})")
            if not interactive:
                summary[key] = f"needs a choice ({', '.join(choices)})"
                return None
            value = _ask(key, choices)
            source = "selected"
        summary[key] = f"{value} ({source})"
        return value

    print(f"\nPreset {args.preset} for {args.agent} in {target}")
    print("Includes agent rules, planning skills, contracts, features/ and CI templates.")
    type_choices = specs["type"]["choices"]
    if args.stack:
        type_choices = [t for t in type_choices if t in overlays[args.stack]]
    project = choose("type", type_choices, types)
    stack = None
    if project is None and not args.stack:
        summary["stack"] = "depends on --type (omit for standalone UI projects)"
    elif is_ui_type(project):
        summary["stack"] = "is not used for a standalone UI"
    else:
        compatible = [s for s, supported in overlays.items() if not project or project in supported]
        stack = choose("stack", compatible, stacks)
    ci = choose("ci", specs["ci"]["choices"], providers)

    print("\nProject configuration")
    for key, description in summary.items():
        print(f"  --{key} {description}")
    if args.force:
        print("Warning: --force can overwrite edited contracts.")
    if args.detect:
        print("No files written. Supply any missing choices and rerun without --detect to install.")
        return None

    explicit = args.type and args.ci and (is_ui_type(args.type) or args.stack)
    if not explicit:
        if not interactive:
            print(
                "No files written. Use a terminal to confirm or supply --type, --ci "
                "and --stack (omit --stack for UI projects).",
                file=sys.stderr,
            )
            sys.exit(2)
        if input("Install this configuration? [y/N] ").strip().lower() not in {"y", "yes"}:
            print("Cancelled. No files written.")
            return None

    assert project and ci and (stack or is_ui_type(project))
    return Preset(
        PRESET_LEVELS[args.preset],
        project,
        stack,
        ci,
        profile,
        "stack" in detected,
    )
