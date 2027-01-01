# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Review and apply a versioned preset using the same CLI for direct and guided setup."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .compat import is_ui_type
from .detect import build_profile, framework_stacks
from .installation import RECEIPT, preview_history, read_receipt
from .overlay import list_overlays
from .pack_loading import bundled_catalog
from .preset_bundle import preset_bundle
from .preset_install import apply_setup, preview_setup
from .preset_selection import preview_preset
from .project_settings import has_pack_state, project_settings
from .schema_validation import canonical_json, content_digest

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


def _show_plan(plan):
    selection = plan.selection
    doc = selection.profile.document
    print(f"\n{selection.revision} · {doc['policy']['source']['reference']}")
    print(selection.starter_policy)
    print("Packs: " + ", ".join(f"{p.id}@{p.version}" for p in plan.packs.resolution.packs))
    print("Required: " + ", ".join(sorted(selection.required_checks)))
    for item in doc["policy"].get("required_checks", []):
        print("Project requires: " + item["id"])
    print("Advisory: " + ", ".join(sorted(selection.advisory_checks)))
    for notice in plan.packs.notices:
        print("Review: " + notice)
    for directory in plan.directories:
        print(f"  create {directory}/")
    internal = 0
    for op in plan.operations:
        if op.action in ("current", "preserve"):
            continue
        if op.path.startswith(".govkit/packs/") and op.action == "create":
            internal += 1
        else:
            print(f"  {op.action} {op.path}")
    if internal:
        print(f"  create {internal} pinned resources in .govkit/packs/")
    if not plan.pending:
        print("No file changes needed for the selected resources.")
    print(f"  record installation history if changed in {RECEIPT}")


def apply_preset(target: Path, args: argparse.Namespace) -> None:
    """Resolve once, review the actual operations and recheck before committing."""
    preview_history(target, args.agent)  # Check prior ownership before planning any changes.
    settings = project_settings(target)
    current = settings.profile
    if settings.marker is not None:
        if settings.delivery:
            raise ValueError(
                "Review the migration receipt and retained legacy checks before changing this profile."
            )
        matching = {"4": "spec-driven", "5": "genai"}.get(settings.marker.get("level"))
        option = f" --preset {matching}" if matching else ""
        raise ValueError(
            f"Legacy installation retained. Run govkit migrate preview{option} --target . from the project."
        )
    if current and not settings.delivery:
        raise ValueError(
            "Review this custom profile with govkit profile preview and govkit pack preview."
        )
    root = target / ".govkit"

    def bootstrap_only(path):
        if path.is_symlink():
            return False
        if path.name == "packs":
            return not has_pack_state(root)
        if path.name == "calibration.json":
            return path.is_file()
        if path.name == "tokens":
            return path.is_dir()
        if path == target / RECEIPT and path.is_file():
            receipt = read_receipt(path.read_bytes())
            return receipt["profile_digest"] is None and receipt["lock_digest"] is None
        return False

    if not current and root.exists() and any(not bootstrap_only(path) for path in root.iterdir()):
        raise ValueError("Reconcile incomplete .govkit metadata before applying a preset.")
    accepted = current.document if current else {}
    integrations = accepted.get("integrations", {})
    repository = accepted.get("repository", {})
    previous = {
        "type": repository.get("project_type"),
        "stack": repository.get("stack"),
        "ci": integrations.get("ci"),
    }
    reporting = args.pdg or integrations.get("pdg", {}).get("publishing", False)
    authority = args.pdg_authority or accepted.get("authority", {}).get("source") == "pdg"
    print(
        f"PDG reporting (--pdg): {'on' if reporting else 'off'}. Authority (--pdg-authority): {'on' if authority else 'off'}."
    )
    if args.agent_architecture and is_ui_type(args.type):
        raise ValueError("Agent architecture requires an API or CLI project")
    if args.preset == "genai" and args.type == "data":
        raise ValueError("Unsupported project type data for genai")
    specs = preset_bundle(args.agent).options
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
    signals = sorted(set(profile.detected_frameworks + profile.detected_ci))
    interactive = not args.detect and sys.stdin is not None and sys.stdin.isatty()
    summary: dict[str, str] = {}
    conflicts = []

    def choose(key: str, choices: list[str], candidates: set[str]) -> str | None:
        value = getattr(args, key)
        matches = candidates.intersection(choices)
        if value is not None:
            source = "explicit"
            if matches and value not in matches and not current:
                conflicts.append(f"--{key} overrides detected {', '.join(sorted(matches))}")
        elif previous[key]:
            value = previous[key]
            source = "accepted profile"
        elif len(choices) == 1 and key == "type" and args.stack:
            value = choices[0]
            source = "from --stack"
        elif len(matches) == 1:
            value = next(iter(matches))
            source = "detected"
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
    if signals:
        print("Detected frameworks and CI: " + ", ".join(signals))
    print("Includes agent rules, planning skills, contracts, features/ and CI templates.")
    type_choices = specs["type"]["choices"]
    if args.preset == "genai":
        type_choices = [t for t in type_choices if t != "data"]
    if args.stack:
        type_choices = [t for t in type_choices if t in overlays[args.stack]]
    if not type_choices:
        raise ValueError(f"No compatible project type for {args.preset} and --stack {args.stack}")
    project = choose("type", type_choices, types)
    stack = None
    if project is None and not args.stack:
        summary["stack"] = "depends on --type (omit for standalone UI projects)"
    elif is_ui_type(project):
        if args.stack:
            raise ValueError("Omit --stack for standalone UI projects")
        summary["stack"] = "is not used for a standalone UI"
    else:
        compatible = [s for s, supported in overlays.items() if not project or project in supported]
        stack = choose("stack", compatible, stacks)
    ci = choose("ci", specs["ci"]["choices"], providers)

    print("\nProject configuration")
    for key, description in summary.items():
        print(f"  --{key} {description}")
    for conflict in conflicts:
        print("Review: " + conflict)
    if args.force:
        print("--force is ignored for presets. Existing edits stay protected.")
    if not (project and ci and (stack or is_ui_type(project))):
        print("No files written. Supply --type, --ci and --stack (omit --stack for UI projects).")
        if args.detect:
            return
        sys.exit(2)
    explicit = bool(args.type and args.ci and (is_ui_type(args.type) or args.stack))
    selection = preview_preset(
        args.preset,
        repository=repository.get("id", target.name),
        agent=args.agent,
        project_type=project,
        stack=stack,
        ci=ci,
        catalog=bundled_catalog(),
        current=current,
        explicit=explicit,
        conflicts=tuple(conflicts),
        pdg=args.pdg,
        pdg_authority=args.pdg_authority,
        agent_architecture=args.agent_architecture,
        prior_required_checks=tuple(settings.lock["required_checks"]) if current else (),
    )
    changed = current is not None and current.digest != selection.profile.digest
    if changed:
        added = selection.capabilities - settings.capabilities
        if added:
            print("Add capabilities: " + ", ".join(sorted(added)))
        print("Keep the accepted policy, existing capabilities and required checks.")
    plan = preview_setup(target, selection, change_digest=current.digest if changed else None)
    _show_plan(plan)
    digest = content_digest(
        canonical_json([str(target), summary, signals, conflicts, plan.to_json()]).encode()
    )
    print(f"Preview digest: {digest}")
    if any(op.action == "protected" for op in plan.operations):
        raise ValueError("Reconcile protected files before setup. No files written.")
    if args.detect:
        print("No files written. Review the proposal before installing.")
        return
    if args.expected_digest:
        if not explicit or args.expected_digest != digest:
            raise ValueError(
                "Supply all applicable choices and the exact reviewed --detect digest. No files written."
            )
    elif plan.requires_review and (plan.pending or not current):
        if not interactive:
            print(
                "No files written. Confirm in a terminal or review --detect with --type, --ci and applicable --stack, then pass --expected-digest. For custom policy use govkit profile preview.",
                file=sys.stderr,
            )
            sys.exit(2)
        if input("Install this configuration? [y/N] ").strip().lower() not in {"y", "yes"}:
            print("Cancelled. No files written.")
            return
        if build_profile(target) != profile:
            raise ValueError("Project detection changed. Preview again. No files written.")
    apply_setup(plan)
    print(
        "Verified installed pack resources. Review GOVKIT_SETUP_REVIEW.md and run govkit calibrate --target . in the project."
    )
    if reporting or authority:
        print(
            "Connect the selected PDG jobs in CI with GOVKIT_GRAPH_REPOSITORY and GOVKIT_PDG_URL."
        )
    if reporting:
        print(
            "Configure a publishing identity, test command and result paths before tagging an accepted baseline."
        )
    if authority:
        print(
            "Require the protected authority gate and provide a read-only GOVKIT_PDG_TOKEN in trusted CI."
        )
    print(
        "Run govkit validate separately. Review and connect CI templates before requiring checks."
    )
