#!/usr/bin/env python3
# Copyright 2026 Accelerated Innovation
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
"""Shared install helpers used by both `govkit apply` and `govkit upgrade`.

The governed/shared copy loop, the L5-only governed-doc exclusion, and the
post-install finalization (derived files + rule re-templating + checklist) are
common to apply and upgrade. They live here so both command modules import
them inward without duplicating logic or reaching back into cli/govkit.py.
"""

from __future__ import annotations

import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from . import pack_left, paths
from .agent_layout import AGENTS
from .fs import copy_entry, read_text_or_none
from .headers import GOVKIT_BLOCK_BEGIN, block_body_is_edited, upsert_govkit_block
from .marker import _compare_version, read_govkit_marker

if TYPE_CHECKING:
    from .detect import RepoProfile


# A6: govkit used to install its agent instructions at these top-level paths.
# They now live in the auto-loaded rules namespace, so on upgrade an existing
# install carries an orphaned copy. This maps each new governance dest back to
# the legacy path it superseded, so upgrade can retire the orphan.
_LEGACY_INSTRUCTION_DEST = {
    ".claude/rules/govkit/governance.md": "CLAUDE.md",
    ".claude/rules/govkit/governance-src.md": "src/CLAUDE.md",
    ".github/instructions/govkit/governance.instructions.md": ".github/copilot-instructions.md",
}


AGENT_HELP = "Agent name. For Grok Build desktop, cursor is an alias for grok-build."


def print_agent_notice(agent: str) -> None:
    """Report surface limitations even during a dry run. Custom manifests have no notice."""
    spec = AGENTS.get(agent)
    if spec and spec.notice:
        print(spec.notice)


def _unmodified_since(path: Path, applied_at: str | None) -> bool:
    """True when `path` has not been modified since the marker's `applied_at`.

    govkit wrote the legacy instruction file at apply time, so a file still at
    (or before) that timestamp is govkit's own untouched copy — regardless of
    which govkit version's text it carries. Returns False when `applied_at` is
    missing/unparseable, so an unknown history never authorizes a delete.

    A timezone-naive `applied_at` (no offset on disk — markers aren't schema-
    validated) is likewise treated as unknown history: it cannot be compared
    to the timezone-aware UTC mtime without raising TypeError, so it returns
    False rather than crash the caller. The comparison is also wrapped as a
    final safety net.
    """
    if not applied_at:
        return False
    try:
        applied_dt = datetime.fromisoformat(applied_at)
    except (ValueError, TypeError):
        return False
    if applied_dt.tzinfo is None:
        return False
    mtime_dt = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    try:
        return mtime_dt <= applied_dt
    except TypeError:
        return False


def _warn_if_block_edits_are_discarded(
    dest: Path, existing: str, applied_at: str | None,
) -> None:
    """Announce that a rewrite is about to discard edits inside the block.

    Replacing the block is correct and documented — its own note says the
    content is overwritten on `govkit upgrade`, and that is what makes the
    surrounding file safe to own. Doing it in silence is the defect (#81).

    Deliberately **not** modelled on governed-doc protection, which refuses
    without `--force`. That file is the team's and worth withholding a write
    over; this block is govkit's and withholding would break the contract
    the note states. So this warns on every path — plain `apply`, plain
    `upgrade` and both `--force` variants — because all four discard the
    edit, which is what measuring the four actually showed. #81 reported it
    as a `--force` gap only, having hit the version-match no-op that makes a
    plain upgrade look like it preserved the edit.

    A block with no recorded hash predates that record, so it falls back to
    mtime against the marker's `applied_at`, the same fallback governed docs
    use for pre-hash headers. Without the fallback every install that exists
    today would stay silent until its first rewrite.
    """
    edited = block_body_is_edited(existing)
    if edited is None:
        # Undecidable from content. Only the timestamp is left, and it only
        # means anything once there is a prior install to compare against.
        edited = applied_at is not None and not _unmodified_since(dest, applied_at)
    if not edited:
        return
    print(
        f"  warning: replaced your edits inside the govkit block at {dest} "
        "— that block is managed by govkit; put your own instructions "
        "outside it so they survive",
        file=sys.stderr,
    )


def write_managed_agent_block(dest: Path, body: str, applied_at: str | None = None) -> None:
    """Install govkit's governance into `dest` as a managed block.

    For an agent (codex) whose only mechanism is a shared AGENTS.md, govkit
    cannot move its governance elsewhere, so it fences it between markers and
    preserves the team's own content in the same file. When the file already
    exists without a block, it is replaced wholesale only if it is provably
    govkit's own pre-block copy (byte-identical to the governance body, or
    untouched since the marker's `applied_at`); otherwise it is treated as the
    team's and the block is appended below their content.
    """
    existing = read_text_or_none(dest)
    replace_unblocked = False
    if existing is not None and GOVKIT_BLOCK_BEGIN not in existing:
        replace_unblocked = existing == body or _unmodified_since(dest, applied_at)
    if existing is not None and GOVKIT_BLOCK_BEGIN in existing:
        _warn_if_block_edits_are_discarded(dest, existing, applied_at)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        upsert_govkit_block(existing, body, replace_unblocked=replace_unblocked),
        encoding="utf-8",
    )
    print(f"  wrote   {dest}  (govkit governance block)")


def install_agent_file(
    agent_dir: Path, entry: dict, target: Path, applied_at: str | None = None,
) -> None:
    """Install one agent-file manifest entry: a managed block when the entry
    opts in (`managed_block`), otherwise a plain overwrite copy.

    `src_root` (in-memory only — stack rule overrides set it, manifests
    never do) points the src at a different bundle root, e.g. the active
    stack overlay's directory.
    """
    src_root = Path(entry["src_root"]) if entry.get("src_root") else agent_dir
    src = src_root / entry["src"]
    dest = target / entry["dest"]
    # A destination the pack lock lists as a project file is the project's,
    # whichever category the level install gives it (ADR 0048).
    leave = pack_left.paths_in(target)
    if dest in leave:
        print(f"  left    {dest}  (a project file of the pack lock)")
        return
    if entry.get("managed_block"):
        write_managed_agent_block(dest, src.read_text(encoding="utf-8"), applied_at)
    else:
        copy_entry(src, dest, leave=leave)


def resolve_path_scoped_dests(files: list[dict], target: Path) -> list[dict]:
    """Re-root `path_scoped` entries onto the repo's actual source root.

    Codex places an `AGENTS.md` inside each architecture layer folder,
    because it resolves AGENTS.md from the edited file upward. The manifest
    can only declare a root-relative destination (`services/AGENTS.md`), so
    a repo laid out as `src/<package>/services/` would get an empty
    root-level folder holding guidance codex never applies.

    When several sibling packages each look like a service there is no
    single root, so each path-scoped entry is written once **per service** —
    `src/orders/api/AGENTS.md` and `src/billing/api/AGENTS.md` rather than
    one copy at the repo root. Codex resolves AGENTS.md upward from the file
    being edited, so a root copy would be reached only by code directly
    under a root-level `api/`, which a multi-service repo does not have: the
    rules governed nothing. The empty root folders it created also made
    every later reading of the repo see a flat single-service layout, which
    is what erased `architecture.services` from skill_context on upgrade.

    When no source root and no services can be determined — a greenfield
    repo, or layers already at the target root — destinations are left
    exactly as the manifest declares them, so no existing install changes.

    Nothing is ever removed. Re-rooting only changes where the *next* write
    goes; a file the team authored at either location keeps its content,
    because `write_managed_agent_block` appends govkit's block below it.
    Rules left at a location govkit no longer writes are reported by doctor
    (D018) rather than deleted.

    claude-code and copilot need no equivalent: `rule_templating` gives
    their rules `**/<layer>/**` globs, which match at any depth — and so
    match inside every service already.
    """
    from .detect import detect_services, detect_source_root

    source_root = detect_source_root(target)
    if source_root:
        return [
            {**e, "dest": f"{source_root}/{e['dest']}"} if e.get("path_scoped") else e
            for e in files
        ]

    services = detect_services(target)
    if not services:
        return files

    fanned: list[dict] = []
    for entry in files:
        if not entry.get("path_scoped"):
            fanned.append(entry)
            continue
        fanned.extend(
            {**entry, "dest": f"{root}/{entry['dest']}"} for _name, root in services
        )
    return fanned


def reconcile_legacy_instruction_files(
    target: Path, agent_dir: Path, files: list, applied_at: str | None = None,
) -> list:
    """Retire a pre-namespace govkit instruction file before writing governance.

    For each governance entry, if the legacy top-level file it superseded is
    present, it is treated as govkit's own untouched orphan — and removed — when
    EITHER:
      - it is byte-identical to govkit's current governance body, or
      - it has not been modified since the marker's `applied_at` (so it is
        govkit's file from an earlier version, untouched by the team).
    Otherwise it is treated as the team's file: kept, and the governance entry
    is dropped so upgrade does not install duplicate governance alongside it. A
    warning tells the team how to adopt the managed layout.

    Returns the files list to actually write. Upgrade-only: on a fresh apply a
    top-level CLAUDE.md is the team's, and governance is expected to coexist.
    """
    keep = []
    for entry in files:
        legacy_rel = _LEGACY_INSTRUCTION_DEST.get(entry["dest"])
        if legacy_rel is None:
            keep.append(entry)
            continue
        legacy = target / legacy_rel
        if not legacy.exists():
            keep.append(entry)
            continue
        govkit_body = (agent_dir / entry["src"]).read_text(encoding="utf-8")
        legacy_body = read_text_or_none(legacy)
        is_govkit_orphan = legacy_body == govkit_body or _unmodified_since(legacy, applied_at)
        if is_govkit_orphan:
            try:
                legacy.unlink()
            except OSError as exc:
                # Deletion can fail (permissions, a Windows sharing violation, a
                # read-only mount). Don't crash the upgrade — and don't install
                # the namespaced governance while the legacy copy is still on
                # disk, or the agent would load governance twice.
                print(
                    f"  warning: could not remove legacy {legacy_rel} ({exc}); "
                    f"skipping {entry['dest']} to avoid loading governance twice. "
                    f"Remove {legacy_rel} manually and re-run upgrade to adopt the "
                    "managed governance.",
                    file=sys.stderr,
                )
                continue
            print(f"  migrated {legacy_rel} -> {entry['dest']}  (removed govkit-authored orphan)")
            keep.append(entry)
        else:
            print(
                f"  warning: {legacy_rel} exists and is not govkit's governance; "
                f"leaving it and skipping {entry['dest']} to avoid duplicate governance. "
                f"If it is no longer needed, delete {legacy_rel} and re-run upgrade to "
                "adopt the managed governance.",
                file=sys.stderr,
            )
    return keep


# 0.14.0 moved govkit's own agent files into a namespace govkit owns, so a
# team's same-named rules and skills survive alongside them:
#   .claude/rules/X.md          -> .claude/rules/govkit/X.md
#   .github/instructions/X      -> .github/instructions/govkit/X
#   .claude|.agents/skills/Y/   -> .../skills/govkit-Y/
# Upgrading a pre-0.14 install writes the new paths but leaves govkit's old
# copy behind, and the agent auto-loads both — duplicated and, once the two
# drift, contradictory governance. Both moves are mechanical, so the superseded
# path is derived rather than enumerated per agent.
_NAMESPACE_MIGRATION_VERSION = "0.14.0"


def _superseded_agent_path(dest: str) -> str | None:
    """The pre-namespace path `dest` superseded, or None when `dest` is not a
    namespaced (or `govkit-` prefixed) govkit agent file.

    Governance entries are exempt. Their superseded location is a top-level
    instruction file (`CLAUDE.md`, `.github/copilot-instructions.md`, …) that
    `_LEGACY_INSTRUCTION_DEST` maps explicitly and
    `reconcile_legacy_instruction_files` already retires — not the namespaced
    sibling this derivation would produce. Deriving
    `.claude/rules/governance.md` from `.claude/rules/govkit/governance.md`
    would claim a path govkit has never written, so a team's own file sitting
    there could be deleted.
    """
    if dest in _LEGACY_INSTRUCTION_DEST:
        return None
    if "/govkit/" in dest:
        return dest.replace("/govkit/", "/", 1)
    if "/skills/govkit-" in dest:
        return dest.replace("/skills/govkit-", "/skills/", 1)
    return None


def _trees_identical(legacy: Path, src: Path) -> bool:
    """True when `legacy` contains exactly govkit's bundled `src` tree: the
    same relative file paths, no extras, every file's content identical.

    One extra or differing file protects the whole directory — it is (or may
    be) the team's work. Content is compared as decoded text so a checkout's
    line-ending rewrite cannot disguise govkit's own copy. An empty legacy
    tree proves nothing and returns False, so it stays.
    """
    legacy_files = [p for p in legacy.rglob("*") if p.is_file()]
    if not legacy_files:
        return False
    src_files = {p.relative_to(src) for p in src.rglob("*") if p.is_file()}
    for p in legacy_files:
        rel = p.relative_to(legacy)
        if rel not in src_files:
            return False
        legacy_text = read_text_or_none(p)
        if legacy_text is None or legacy_text != read_text_or_none(src / rel):
            return False
    return True


def _is_govkit_pre_namespace_copy(legacy: Path, src: Path) -> bool:
    """True when `legacy` is provably govkit's own copy rather than the team's.

    Provenance is content, not timestamps: a file qualifies only when it is
    identical to what govkit installs today; a directory only when its whole
    tree is (`_trees_identical`). Merely predating the marker's `applied_at`
    proves nothing — a team file authored before the last apply also has an
    old mtime, and deleting it would destroy their work. The cost of the
    stricter test is that an older govkit version's drifted copy is left for
    the team to remove; the caller prints a note pointing at it.
    """
    if legacy.is_dir():
        return src.is_dir() and _trees_identical(legacy, src)
    if not src.is_file():
        return False
    legacy_text = read_text_or_none(legacy)
    return legacy_text is not None and legacy_text == read_text_or_none(src)


def retire_pre_namespace_agent_files(
    target: Path, agent_dir: Path, files: list,
    stored_version: str | None = None,
) -> None:
    """Remove the pre-namespace rules/skills an upgrade would otherwise orphan.

    Runs only while the marker predates the namespace move, so a same-named
    file the team authors at an old path *after* migrating is never a
    candidate. Inside that window a path is removed only when it is provably
    govkit's own — identical to the bundled source (see
    `_is_govkit_pre_namespace_copy`); anything else may be the team's and is
    left in place with a note — govkit's namespaced copy installs alongside
    it, which is the entire point of the namespace. A failed delete warns and
    never aborts the upgrade.
    """
    if _compare_version(stored_version or "", _NAMESPACE_MIGRATION_VERSION) >= 0:
        return
    for entry in files:
        legacy_rel = _superseded_agent_path(entry["dest"])
        if legacy_rel is None:
            continue
        legacy = target / legacy_rel
        if not legacy.exists():
            continue
        if not _is_govkit_pre_namespace_copy(legacy, agent_dir / entry["src"]):
            print(
                f"  kept    {legacy_rel}  (cannot verify it is govkit's own "
                f"copy; if it is a leftover govkit file it duplicates "
                f"{entry['dest']} — review and remove it manually)",
                file=sys.stderr,
            )
            continue
        try:
            if legacy.is_dir():
                shutil.rmtree(legacy)
            else:
                legacy.unlink()
        except OSError as exc:
            print(
                f"  warning: could not remove superseded {legacy_rel} ({exc}); "
                f"it now duplicates {entry['dest']}. Delete {legacy_rel} manually "
                "so the agent does not load both copies.",
                file=sys.stderr,
            )
            continue
        print(f"  retired {legacy_rel}  (superseded by {entry['dest']})")


CONTRACTS_PACK = "architecture-contracts"


def bundled_source(rel: str) -> Path:
    """Where the bundle holds a governed or shared entry.

    The contract documents and templates live in the architecture-contracts
    pack (ADR 0048); every other entry is under the bundle root. The pack
    holds each entry whole, so an entry found there is read only from there.
    """
    packed = paths.EXTENSION_PACKS_DIR / CONTRACTS_PACK / rel
    return packed if packed.exists() else paths.REPO_ROOT / rel


def bundled_sources(rel: str) -> list[Path]:
    """Every place the bundle holds a governed or shared entry.

    One place for a file and for a folder held in one place. A folder that
    exists both under the bundle root and in the pack, such as `governance/`
    in a custom manifest, is copied from both: each holds files the other
    does not. A file found in both is one of the pack's copies and is equal.
    """
    packed = paths.EXTENSION_PACKS_DIR / CONTRACTS_PACK / rel
    rooted = paths.REPO_ROOT / rel
    if packed.is_dir() and rooted.is_dir():
        return [rooted, packed]
    return [bundled_source(rel)]


def copy_governed_or_shared(
    rel_paths: list, target: Path, prior_applied_at: str | None,
    force: bool, baseline: str,
    skip_existing: bool = True,
) -> None:
    """Copy each governed/shared dir from the bundle to target.

    `features/` entries are deferred — those land via `govkit init`, not
    apply/upgrade. `skip_existing=True` (the default) is correct for `apply`
    governed/shared and for `upgrade` shared. `upgrade` governed passes
    `skip_existing=False` because upgrade re-installs governed contracts.

    A destination the pack lock lists as a project file is left, also with
    `force`.
    """
    leave = pack_left.paths_in(target)
    for rel in rel_paths:
        if rel.startswith(paths.FEATURES_PREFIX):
            continue
        for source in bundled_sources(rel):
            copy_entry(
                source, target / rel,
                skip_existing=skip_existing,
                applied_at=prior_applied_at,
                force=force,
                header_baseline=baseline,
                leave=leave,
            )


def stop_on_unreadable_pack_lock(target: Path) -> None:
    """End a level command before it writes when the pack lock cannot be read.

    The lock says which project files a pack wrote and the command must leave
    (ADR 0048). An unreadable lock is never read as "none".
    """
    try:
        pack_left.destinations(target)
    except pack_left.LockUnreadable as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


def post_install_finalize(
    target: Path, agent: str,
    marker: dict | None = None, profile: RepoProfile | None = None,
) -> None:
    """Write derived files (setup review + skill_context), re-template rule
    globs to match the team's actual layout, print the post-install checklist.

    `marker` and `profile` may be passed in by callers that already have them
    in hand (cmd_apply, cmd_upgrade) so we skip a redundant marker read +
    repo-tree walk. If omitted, both are derived from disk/target.

    No-op when no marker is available (something earlier failed)."""
    from .extensions import report_extensions
    report_extensions(target)

    if marker is None:
        marker = read_govkit_marker(target)
    if marker is None:
        return
    from .rule_templating import template_installed_rules
    from .setup_review import print_review_checklist, write_setup_review
    from .skill_context import load_skill_context, write_skill_context
    from .skill_templating import template_installed_rule_bodies, template_installed_skills
    write_setup_review(target, marker)
    write_skill_context(target, marker, profile=profile)
    sc = load_skill_context(target)
    if sc is not None:
        template_installed_rules(target, agent, sc.layers)
        template_installed_skills(target, agent, sc.docs_area)
        template_installed_rule_bodies(target, agent, sc.pii_keywords)
    print_review_checklist(target, marker)
