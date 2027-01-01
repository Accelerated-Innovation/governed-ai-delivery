# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Shared bundled feature starter selection for init and preset compilation."""

from pathlib import Path

from . import paths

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


def default_starter_type(marker_type: str | None) -> str:
    """The starter implied by the marker's options.type; backend when the
    marker is absent or carries an unknown type."""
    return _MARKER_TYPE_TO_STARTER.get(marker_type or "", "backend")


def starter_dir_slug(starter_type: str) -> str:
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


def resolve_starter_dir(starter_type: str, level: str) -> Path:
    """Select the level-appropriate starter directory from the bundled govkit templates.

    L3 (Foundations) has no feature starter — `govkit init` is gated to L4+.
    """
    if level == "3":
        raise ValueError(
            "L3 (Governed AI Delivery — Foundations) has no feature starter. "
            "Run 'govkit apply --level 4' first to enable the spec-driven feature workflow."
        )
    bundled = paths.REPO_ROOT / "features"
    slug = starter_dir_slug(starter_type)
    if level == "5":
        level_dir = bundled / f"starter_{slug}_l5"
        if level_dir.exists():
            return level_dir
    return bundled / f"starter_{slug}"


def preset_starter(project_type: str, model: bool) -> Path:
    return resolve_starter_dir(default_starter_type(project_type), "5" if model else "4")
