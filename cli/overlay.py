#!/usr/bin/env python3
# Copyright 2026 Accelerated Innovation
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
"""Stack overlay loader.

PR 2 / Chunk D. Stacks live at cli/stacks/<id>/overlay.yaml + the docs that
overlay declares. This module is the single source of truth for resolving
stacks; `govkit apply --stack`, `govkit stack list`, and `govkit stack
apply` all consume it.
"""

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import pack_left
from .fs import copy_entry, read_text_or_none

# STACKS_DIR resolves to the bundled cli/stacks/ directory, mirroring how
# AGENTS_DIR resolves AGENTS in cli/govkit.py. The repo-checkout vs
# pip-install fallback handles both layouts.
_HERE = Path(__file__).parent
STACKS_DIR = _HERE / "stacks" if (_HERE / "stacks").exists() else _HERE.parent / "cli" / "stacks"

_OVERLAY_FILE = "overlay.yaml"


@dataclass
class Overlay:
    """A loaded stack overlay.

    `root` points at the cli/stacks/<id>/ directory so callers can resolve
    `docs[].src` relative to it.
    """
    id: str
    root: Path
    version: str
    display_name: str
    summary: str
    supported_types: list = field(default_factory=list)
    default_assumptions: list = field(default_factory=list)
    docs: list = field(default_factory=list)
    rules: list = field(default_factory=list)
    skill_context: dict = field(default_factory=dict)
    review_checklist: list = field(default_factory=list)


def _parse_overlay_yaml(overlay_path: Path) -> dict | None:
    text = read_text_or_none(overlay_path)
    if text is None:
        return None
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        return None
    if not isinstance(data, dict):
        return None
    return data


def _build_overlay(stack_dir: Path) -> Overlay | None:
    overlay_path = stack_dir / _OVERLAY_FILE
    if not overlay_path.is_file():
        return None
    data = _parse_overlay_yaml(overlay_path)
    if data is None:
        return None
    # Required fields:
    ov_id = data.get("id")
    version = data.get("version")
    display_name = data.get("display_name")
    if not (isinstance(ov_id, str) and isinstance(version, str) and isinstance(display_name, str)):
        return None
    return Overlay(
        id=ov_id,
        root=stack_dir,
        version=version,
        display_name=display_name,
        summary=data.get("summary", ""),
        supported_types=data.get("supported_types") or [],
        default_assumptions=data.get("default_assumptions") or [],
        docs=data.get("docs") or [],
        rules=data.get("rules") or [],
        skill_context=data.get("skill_context") or {},
        review_checklist=data.get("review_checklist") or [],
    )


def load_overlay(stack_id: str) -> Overlay | None:
    """Load a single overlay by id. Returns None if absent or malformed."""
    if not stack_id:
        return None
    stack_dir = STACKS_DIR / stack_id
    if not stack_dir.is_dir():
        return None
    return _build_overlay(stack_dir)


def list_overlays() -> list[Overlay]:
    """Enumerate every bundled overlay, sorted by id."""
    if not STACKS_DIR.is_dir():
        return []
    overlays: list[Overlay] = []
    for entry in sorted(STACKS_DIR.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        ov = _build_overlay(entry)
        if ov is not None:
            overlays.append(ov)
    return overlays


def apply_rule_overrides(files: list, overlay: Overlay | None, agent: str) -> list:
    """Replace type-default agent rule entries with the stack's own.

    An overlay `rules:` entry for `agent` drops the resolved files entry
    whose src equals its `replaces` and appends itself with `src_root`
    pointing into the stack bundle, so install_agent_file reads the rule
    from the overlay instead of the agent dir. Entries whose src is missing
    from the bundle are skipped entirely — the type default then stays
    installed rather than leaving the slot empty. Rule files are
    govkit-owned (no editable header), so unconditional refresh on
    apply/upgrade/stack apply is the intended semantics.
    """
    if overlay is None or not overlay.rules:
        return files
    out = list(files)
    for rule in overlay.rules:
        if not isinstance(rule, dict) or rule.get("agent") != agent:
            continue
        src, dest = rule.get("src"), rule.get("dest")
        if not (isinstance(src, str) and isinstance(dest, str)):
            continue
        if not (overlay.root / src).is_file():
            continue
        replaces = rule.get("replaces")
        if replaces:
            out = [e for e in out if e.get("src") != replaces]
        entry: dict = {"src": src, "dest": dest, "src_root": str(overlay.root)}
        if rule.get("managed_block"):
            entry["managed_block"] = True
        out.append(entry)
    return out


def apply_overlay(
    overlay: Overlay,
    target: Path,
    applied_at: str | None = None,
    force: bool = False,
) -> list[Path]:
    """Copy an overlay's docs into the target repo.

    Each doc in `overlay.docs` is read from `overlay.root / src` and written
    to `target / dest`. Stack docs carry a baseline header of
    `<overlay.id>@<overlay.version>` so doctor's D006 (stale baseline) can
    detect when an overlay has been updated since the team last applied.

    Edit-protection (A2) is honored: if a target doc is user-edited since
    `applied_at`, the copy is refused unless `force=True`.

    A destination the pack lock lists as a project file is left, also with
    `force` (ADR 0048).

    Returns the list of destination paths that were written — taken from
    `copy_entry`, which knows. This used to watch dest's mtime instead, but
    `shutil.copy2` preserves the *source's* mtime, so a real overwrite could
    leave the timestamp untouched and be reported as "not copied". The only
    reason that mostly held is the header rewrite afterwards, which bumps the
    mtime — and which returns early for anything that is not `.md`.
    """
    baseline = f"{overlay.id}@{overlay.version}"
    leave = pack_left.paths_in(target)
    copied: list[Path] = []
    for doc in overlay.docs:
        src = overlay.root / doc["src"]
        dest = target / doc["dest"]
        if not src.is_file():
            # Overlay metadata claims a file that isn't present in the
            # bundle. Skip silently so a missing file in one stack doesn't
            # break the whole apply. doctor (PR 4) will surface it.
            continue
        if copy_entry(
            src, dest,
            applied_at=applied_at,
            force=force,
            header_baseline=baseline,
            leave=leave,
        ):
            copied.append(dest)
    return copied
