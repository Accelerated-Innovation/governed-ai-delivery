# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Pinned resource installation and independent, explicit check execution.

Locks prove reproducible content/ownership, not authenticated policy approval.
Writes are per-file atomic with rollback on caught failures, not crash recovery
or a transaction against concurrent writers. Check code is explicitly trusted
by selecting its source; this module is not a sandbox for arbitrary pack code.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

from packaging.version import InvalidVersion, Version

from . import installation, version
from .agent_layout import AGENT_LAYOUTS, AGENTS
from .fs import stage_bytes
from .headers import GOVKIT_BLOCK_BEGIN, GOVKIT_BLOCK_END
from .marker import TYPE_AREA
from .native_skills import (
    SKILL_RENDERING,
    render_native_skill,
    rendering_for,
    skill_aliases,
    supports_rendering,
)
from .pack_loading import PackError, load_pack, safe_relative
from .pack_models import PackDecision, PackResolution, PackSnapshot
from .pack_resolution import resolve_packs
from .preset_assets import RENDERER, bind_catalog, rendered_rules
from .profiles import ProjectProfile, load_profile, parse_profile
from .schema_validation import (
    DocumentError,
    canonical_json,
    content_digest,
    read_document,
    validate_document,
)
from .skill_templating import expand_skill_tokens

_LOCK = ".govkit/pack-lock.json"
# Operations that write nothing: an owned resource already in place, and a
# project file that is current or left (ADR 0047).
_UNWRITTEN = ("preserve", "current", "left")
_PROFILE = ".govkit/profile.yaml"


@dataclass(frozen=True)
class PackOperation:
    path: str
    action: str
    before: bytes | None
    content: bytes | None
    owner: str

    def summary(self):
        return {
            "path": self.path,
            "action": self.action,
            "owner": self.owner,
            "before_digest": content_digest(self.before) if self.before is not None else None,
            "proposed_digest": content_digest(self.content) if self.content is not None else None,
        }


@dataclass(frozen=True)
class PackPreview:
    source: Path
    source_content: bytes
    target: Path
    catalog: tuple[PackSnapshot, ...]
    resolution: PackResolution
    operations: tuple[PackOperation, ...]
    history: dict | None
    # What was not installed and why (ADR 0046). Empty for most previews, and
    # then absent from the report.
    notices: tuple[str, ...] = ()

    def to_json(self):
        report = {
            "schema_version": 1,
            "kind": "pack-preview",
            "installation": self.history,
            "resolution": json.loads(self.resolution.to_json()),
            "operations": [op.summary() for op in self.operations],
        }
        if self.notices:
            report["notices"] = list(self.notices)
        return canonical_json(report)


@dataclass(frozen=True)
class LockVerification:
    agent: str | None
    decisions: tuple[PackDecision, ...]
    # (destination, state) for each project file of the lock (ADR 0047). A
    # state is never a decision: the lock does not own these files.
    project_files: tuple[tuple[str, str], ...] = ()

    @property
    def ready(self):
        return not self.decisions


def _destination(target: Path, relative: str) -> Path:
    safe_relative(relative)
    if target.is_symlink() or not target.is_dir():
        raise PackError(f"Target must be an existing directory, not a symlink: {target}")
    current = target
    parts = relative.split("/")
    for index, part in enumerate(parts):
        current /= part
        if current.is_symlink():
            raise PackError(f"Refusing symlink destination: {relative}")
        if current.exists() and index < len(parts) - 1 and not current.is_dir():
            raise PackError(f"Destination parent is not a directory: {relative}")
    if current.exists() and not current.is_file():
        raise PackError(f"Destination is not a regular file: {relative}")
    return current


def _existing(target: Path, relative: str) -> bytes | None:
    path = _destination(target, relative)
    return path.read_bytes() if path.exists() else None


def _for_this_project(skill, project_type: str | None) -> bool:
    """Whether the profile's project type selects the skill (ADR 0046)."""
    return not skill.project_types or project_type in skill.project_types


# The states of a project file (ADR 0047). A public contract: add, never rename.
PROJECT_FILE_STATES = ("write", "update", "current", "left")


def _project_files(profile: ProjectProfile, resolution: PackResolution) -> dict:
    """Destination -> (bytes, owning pack) for each project file the selected
    packs install for this project type. From the manifests and the profile
    alone: the project's own files are never read here."""
    integrations = profile.repository.integrations
    found = {}
    for pack in resolution.packs:
        for item in pack.files:
            if not item.written_for(integrations.project_type, integrations.stack):
                continue
            # Two packs for one destination is `duplicate-project-file` in the
            # resolution, which stops the apply. The preview must still be
            # built to say so, so the first is shown and nothing is raised.
            found.setdefault(item.install_to, (item.content, pack.id))
    return found


def _held(target: Path, relative: str) -> tuple[bytes | None, bool]:
    """The bytes at a project file's destination, and whether it can be
    written there. A link on the way, a folder, another kind of file, or a
    file that cannot be read or written is not an error for a project file:
    it is left."""
    try:
        before = _existing(target, relative)
    except (OSError, PackError):
        return None, False
    if before is not None and not os.access(target / relative, os.W_OK):
        return before, False
    # The apply stages its file beside the destination and creates missing
    # folders, so the nearest folder that exists must take a new entry.
    folder = (target / relative).parent
    while not folder.exists():
        folder = folder.parent
    return before, os.access(folder, os.W_OK | os.X_OK)


def _project_state(before: bytes | None, writable: bool, content: bytes, recorded) -> str:
    """One of PROJECT_FILE_STATES. `recorded` is the digest the lock being
    replaced holds for the destination, or None."""
    if before is not None and before == content:
        return "current"
    if not writable:
        return "left"
    if before is None:
        return "write"
    return "update" if recorded == content_digest(before) else "left"


def _retained_native(target, profile):
    """A reviewed preset migration leaves pre-existing native files under legacy control."""
    source = ".govkit/migration-source.json"
    if profile.document["source"]["reference"] != source or not any(
        c.id == "delivery-assurance" for c in profile.repository.capabilities
    ):
        return frozenset()
    document = read_document(_destination(target, source))
    if not isinstance(document, dict) or document.get("preset") not in ("spec-driven", "genai"):
        raise PackError("Review the legacy migration source for this delivery profile")
    preserved = document.get("preserved_paths")
    if not isinstance(preserved, list) or not all(isinstance(p, str) for p in preserved):
        raise PackError("Invalid retained legacy paths")
    return frozenset(preserved)


def _resources(
    profile: ProjectProfile,
    resolution: PackResolution,
    *,
    skill_rendering: str | None = SKILL_RENDERING,
    left: tuple[str, ...] = (),
    retained: frozenset[str] = frozenset(),
):
    """Derive every owned destination from verified manifests, never lock paths.

    `left` names native skills the lock does not own, because a copy was in
    the project already. Each must be a skill a selected pack states the
    level install also ships; anything else is refused.
    """
    files, owners, checks = {}, {}, {}
    agent = profile.repository.integrations.agent
    project_type = profile.repository.integrations.project_type
    native_skills = False
    leavable = {
        skill.install_as
        for pack in resolution.packs
        for skill in pack.skills
        if skill.level_install and _for_this_project(skill, project_type)
    }
    if len(set(left)) != len(left) or not set(left) <= leavable:
        raise PackError("The lock leaves a skill no selected pack allows it to leave")
    for pack in resolution.packs:
        prefix = f".govkit/packs/{pack.id}/{pack.digest}"
        for item in pack.files:
            relative = f"{prefix}/{item.path}"
            files[relative], owners[relative] = item.content, pack.id
        source_files = {item.path: item.content for item in pack.files}
        aliases = (
            skill_aliases(
                (skill.install_as, source_files[f"{skill.path}/SKILL.md"]) for skill in pack.skills
            )
            if skill_rendering
            else {}
        )
        for skill in pack.skills:
            if agent not in AGENT_LAYOUTS:
                continue  # Resolution reports missing/unsupported integration.
            native_skills = True
            if not _for_this_project(skill, project_type) or skill.install_as in left:
                continue
            skill_files = {
                item.path[len(skill.path) + 1 :]: item.content
                for item in pack.files
                if item.path.startswith(skill.path + "/")
            }
            if skill_rendering:
                skill_files = render_native_skill(
                    skill_files, skill.install_as, aliases, agent, rendering=skill_rendering
                )
            if skill.project_types and project_type in TYPE_AREA:
                # A skill for some project types is written for this one's docs area.
                skill_files["SKILL.md"] = expand_skill_tokens(
                    skill_files["SKILL.md"].decode("utf-8"), TYPE_AREA[project_type]
                ).encode("utf-8")
            for suffix, content in skill_files.items():
                relative = f"{AGENT_LAYOUTS[agent].skills_dir}/{skill.install_as}/{suffix}"
                files[relative] = content.replace(b"{{pack_root}}", prefix.encode())
                owners[relative] = pack.id
        for path, content in rendered_rules(pack, agent):
            if path in files:
                raise PackError(f"Duplicate rule destination: {path}")
            files[path], owners[path] = content, pack.id
        for check in pack.checks:
            checks[check.id] = {
                "pack": pack.id,
                "path": f"{prefix}/{check.path}",
                "required": check.id in resolution.required_checks,
            }
    for path in retained.intersection(files):
        # Retention can never exempt a pinned pack file from verification.
        if not path.startswith(".govkit/"):
            del files[path], owners[path]
    lock = {
        "schema_version": 1,
        "kind": "pack-lock",
        "govkit_version": resolution.govkit_version,
        "profile_digest": profile.digest,
        "profile": profile.document,
        "agent": agent,
        "packs": [p.summary() for p in resolution.packs],
        "edges": [asdict(edge) for edge in resolution.edges],
        "required_checks": list(resolution.required_checks),
        "checks": checks,
        "files": {name: content_digest(content) for name, content in sorted(files.items())},
        "owners": dict(sorted(owners.items())),
        "execution": "not-run",
    }
    if any(p.renderer for p in resolution.packs):
        lock["asset_rendering"] = RENDERER
    if native_skills and not supports_rendering(agent, skill_rendering):
        raise PackError(f"Unsupported skill rendering for {agent}: {skill_rendering}")
    if native_skills and skill_rendering:
        lock["skill_rendering"] = skill_rendering
    if left:
        lock["skills_left"] = sorted(left)
    project_files = _project_files(profile, resolution)
    clash = sorted(project_files.keys() & files.keys())
    if clash:
        raise PackError(f"A project file would replace an owned resource: {clash[0]}")
    if project_files:
        lock["project_files"] = {
            name: content_digest(content) for name, (content, _) in sorted(project_files.items())
        }
    return files, owners, lock


def skill_conflicts(target: Path, agent: str | None, names: Iterable[str]) -> tuple[str, ...]:
    """Check only the planned skill names. Never read or manage another agent's files."""
    spec = AGENTS.get(agent)
    if not spec or not spec.other_skill_dirs:
        return ()
    notices = []
    planned = sorted(set(names))
    for directory in spec.other_skill_dirs:
        for name in planned:
            relative = f"{directory}/{name}/SKILL.md"
            try:
                exists = _destination(target, relative).is_file()
            except (OSError, PackError):
                notices.append(f"Could not check {relative} for a conflicting skill.")
                continue
            if exists:
                notices.append(
                    f"{relative} may shadow {spec.invocation.command(name)} in "
                    f"{spec.layout.skills_dir}. Review both copies before invoking the skill."
                )
    return tuple(notices)


def _notices(target, profile, resolution, left) -> tuple[str, ...]:
    """What a person should know was not installed, in words.

    A skill needs an agent's layout; a project file does not, so its notices
    are stated for a profile with no agent too.
    """
    skills = profile.repository.integrations.agent in AGENT_LAYOUTS
    project_type = profile.repository.integrations.project_type
    found = []
    for pack in resolution.packs:
        typed = sorted(s.install_as for s in pack.skills if s.project_types)
        if skills and typed and project_type is None:
            found.append(
                f"{pack.id}: not installed because the profile states no project type: "
                + ", ".join(typed)
            )
        typed_files = sorted(f.install_to for f in pack.files if f.install_to and f.project_types)
        if typed_files and project_type is None:
            found.append(
                f"{pack.id}: not written because the profile states no project type: "
                + ", ".join(typed_files)
            )
        # Stack files this project type would get, were its stack one of theirs.
        stack = profile.repository.integrations.stack
        for_stacks = [
            f
            for f in pack.files
            if f.install_to
            and f.stacks
            and (not f.project_types or project_type in f.project_types)
        ]
        if for_stacks and not any(stack in f.stacks for f in for_stacks):
            reason = (
                "the profile states no stack"
                if stack is None
                else f"no file is for the profile's stack {stack}"
            )
            found.append(
                f"{pack.id}: not written because {reason}: "
                + ", ".join(sorted({f.install_to for f in for_stacks}))
            )
        kept = sorted(s.install_as for s in pack.skills if s.install_as in left)
        if skills and kept:
            found.append(
                f"{pack.id}: left in place because the project already holds a copy this "
                "lock does not own, such as one from `govkit apply`: " + ", ".join(kept)
            )
    names = (
        skill.install_as
        for pack in resolution.packs
        for skill in pack.skills
        if _for_this_project(skill, project_type)
    )
    return tuple(found) + skill_conflicts(target, profile.repository.integrations.agent, names)


def _left(target: Path, profile, resolution, old: dict) -> tuple[str, ...]:
    """Skills a pack says the level install also ships, already in the project
    and not owned by the lock being replaced."""
    agent = profile.repository.integrations.agent
    if agent not in AGENT_LAYOUTS:
        return ()
    project_type = profile.repository.integrations.project_type
    found = []
    for pack in resolution.packs:
        for skill in pack.skills:
            if not skill.level_install or not _for_this_project(skill, project_type):
                continue
            folder = f"{AGENT_LAYOUTS[agent].skills_dir}/{skill.install_as}"
            if any(name.startswith(folder + "/") for name in old):
                continue  # The lock owns it: the ordinary protection applies.
            # Reached through the entry file, which refuses a link on the way.
            # An empty folder, such as one a removal left, is not a copy.
            held = _destination(target, folder + "/SKILL.md").parent
            if held.is_dir() and any(p.is_file() or p.is_symlink() for p in held.rglob("*")):
                found.append(skill.install_as)
    return tuple(sorted(found))


def _read_lock(target: Path):
    """Replay the lock from pinned resource closure; native edits stay inspectable."""
    path = _destination(target, _LOCK)
    document = read_document(path)

    def pinned(entry):
        root = f".govkit/packs/{entry['id']}/{entry['digest']}"
        _destination(target, root + "/manifest.yaml")
        return load_pack(target / root, source_kind=entry["source"])

    files, owners = replay_lock(
        document, pinned, retained=lambda profile: _retained_native(target, profile)
    )
    if path.read_bytes() != (canonical_json(document) + "\n").encode():
        raise PackError("Lock metadata was edited; reconcile it explicitly")
    return document, files, owners


def replay_lock(document, pinned, *, retained=None):
    """Independently derive destinations from verified pins supplied by the reader."""
    validate_document(document, "pack-lock")
    try:
        Version(document["govkit_version"])
    except InvalidVersion as exc:
        raise PackError("Invalid GovKit version in pack lock") from exc
    profile = parse_profile(document["profile"])
    catalog = []
    for entry in document["packs"]:
        pack = pinned(entry)
        if pack.digest != entry["digest"] or pack.id != entry["id"]:
            raise PackError(f"Pinned resource digest mismatch: {entry['id']}")
        if Version(version.GOVKIT_VERSION) < Version(pack.govkit_min_version):
            raise PackError(
                f"{pack.id} requires GovKit >= {pack.govkit_min_version}; running {version.GOVKIT_VERSION}"
            )
        catalog.append(pack)
    resolution = resolve_packs(profile, tuple(catalog), govkit_version=document["govkit_version"])
    if not resolution.ready:
        raise PackError("Pinned lock has unresolved requirements")
    files, owners, expected = _resources(
        profile,
        resolution,
        skill_rendering=document.get("skill_rendering"),
        left=tuple(document.get("skills_left", ())),
        retained=retained(profile) if retained else frozenset(),
    )
    if canonical_json(document) != canonical_json(expected):
        raise PackError(
            "Lock does not match its pinned manifests/profile/ownership; reconcile it explicitly"
        )
    return files, owners


_BEGIN = GOVKIT_BLOCK_BEGIN.encode()
_END = GOVKIT_BLOCK_END.encode()


def _is_block(path, content):
    return (
        Path(path).name == "AGENTS.md"
        and not path.startswith(".govkit/")
        and content is not None
        and content.startswith(_BEGIN)
    )


def _matches(path, actual, owned):
    if not _is_block(path, owned):
        return actual == owned
    return (
        actual is not None
        and actual.count(_BEGIN) == actual.count(_END) == 1
        and owned.rstrip(b"\n") in actual
    )


def _block_change(before, old, proposed):
    """Compare and replace only the fenced bytes, preserving team text verbatim."""
    if old is None:
        if _BEGIN in before or _END in before:
            return "protected", proposed
        separator = b"" if not before else b"\n" if before.endswith(b"\n") else b"\n\n"
        return "update", before + separator + proposed
    if not _matches("AGENTS.md", before, old):
        return "protected", proposed
    if proposed is None and before == old:
        return "remove", None
    after = before.replace(old.rstrip(b"\n"), (proposed or b"").rstrip(b"\n"), 1)
    return ("preserve" if after == before else "update"), after


def preview_install(
    source: Path,
    target: Path,
    catalog: tuple[PackSnapshot, ...],
    *,
    govkit_version: str,
    candidate: ProjectProfile | None = None,
    rule_context: dict | None = None,
) -> PackPreview:
    source, target = source.absolute(), target.absolute()
    try:
        _destination(target, _PROFILE)
        if candidate is None:
            source_content = source.read_bytes()
            profile = load_profile(source)
        else:
            profile = candidate
            source_content = canonical_json(candidate.document).encode()
        selected = {c.id for c in profile.repository.capabilities}
        if any(pack.asset_set and pack.id in selected for pack in catalog):
            _destination(target, ".govkit/skill_context.yaml")
        bound = bind_catalog(profile, catalog, target=target, rule_context=rule_context)
        resolution = resolve_packs(profile, bound, govkit_version=govkit_version)
        old, old_owners, recorded, old_lock = {}, {}, {}, {}
        previous_lock = _existing(target, _LOCK)
        if previous_lock is not None:
            old_lock, old, old_owners = _read_lock(target)
            recorded = old_lock.get("project_files", {})
            lost = set(old_lock["required_checks"]).difference(resolution.required_checks)
            # Removing a provider and its policy in a reviewed profile is an
            # explicit action. An upgrade of a retained provider must not
            # silently weaken existing requirements, even without a pin.
            selected_ids = {p.id for p in resolution.packs}
            if profile.digest != old_lock["profile_digest"]:
                lost = {key for key in lost if old_lock["checks"][key]["pack"] in selected_ids}
            if lost and resolution.ready:
                raise PackError(f"Review removal of required checks: {', '.join(sorted(lost))}")
        left = _left(target, profile, resolution, old)
        proposed, owners, lock = _resources(
            profile,
            resolution,
            skill_rendering=rendering_for(profile.repository.integrations.agent),
            left=left,
            retained=_retained_native(target, profile),
        )
        operations = []
        for relative in sorted(old.keys() | proposed.keys()):
            before = _existing(target, relative)
            content = proposed.get(relative)
            if before is None and relative in old and old_lock.get("asset_rendering"):
                action = "protected"
            elif before is None:
                action = "create" if content is not None else "preserve"
            elif _is_block(relative, old.get(relative)) or _is_block(relative, content):
                action, content = _block_change(before, old.get(relative), content)
            elif relative not in old or before != old[relative]:
                action = "protected"
            elif content is None:
                action = "remove"
            else:
                action = "preserve" if before == content else "update"
            operations.append(
                PackOperation(
                    relative,
                    action,
                    before,
                    content,
                    owners.get(relative, old_owners.get(relative)),
                )
            )
        # Project files: written when absent, replaced only while unedited,
        # otherwise left. A destination that leaves the selection is not
        # deleted, so only the proposed ones are listed.
        project_files = _project_files(profile, resolution)
        taken = sorted(project_files.keys() & old.keys())
        if taken:
            # One path would get a removal and a project file in one apply.
            raise PackError(
                f"A project file may not replace a resource the lock owns: {taken[0]}; "
                "apply without it first"
            )
        for relative, (content, owner) in sorted(project_files.items()):
            before, writable = _held(target, relative)
            operations.append(
                PackOperation(
                    relative,
                    _project_state(before, writable, content, recorded.get(relative)),
                    before,
                    content,
                    owner,
                )
            )
        lock_content = (canonical_json(lock) + "\n").encode()
        operations.append(
            PackOperation(
                _LOCK,
                "preserve"
                if previous_lock == lock_content
                else "create"
                if previous_lock is None
                else "update",
                previous_lock,
                lock_content,
                "govkit",
            )
        )
        return PackPreview(
            source,
            source_content,
            target,
            catalog,
            resolution,
            tuple(operations),
            installation.preview_history(target, profile.repository.integrations.agent),
            _notices(target, profile, resolution, left),
        )
    except (OSError, DocumentError) as exc:
        raise PackError(f"Cannot preview packs: {exc}") from exc


def _accepted(preview: PackPreview):
    accepted = _destination(preview.target, _PROFILE)
    if not accepted.exists() or load_profile(accepted).digest != preview.resolution.profile_digest:
        raise PackError(
            "Apply requires the same accepted .govkit/profile.yaml; accept the profile explicitly first"
        )


def apply_install(preview: PackPreview) -> None:
    """Re-read every source/destination before writing; apply the lock last."""
    try:
        catalog = tuple(
            load_pack(pack.root, source_kind=pack.source_kind) for pack in preview.catalog
        )
        current = preview_install(
            preview.source,
            preview.target,
            catalog,
            govkit_version=preview.resolution.govkit_version,
        )
        if current != preview:
            raise PackError("Stale pack preview: inputs or destinations changed; preview again")
        if not current.resolution.ready:
            reasons = "; ".join(
                f"[{decision.code}] {decision.message}" for decision in current.resolution.decisions
            )
            raise PackError(
                "Pack requirements are unresolved; reconcile them before applying"
                + (f": {reasons}" if reasons else "")
            )
        if any(op.action == "protected" for op in current.operations):
            raise PackError("Pack resources are protected; reconcile user edits explicitly")
        _accepted(current)

        def recheck():
            if preview.source.read_bytes() != preview.source_content:
                raise PackError("Stale profile source; preview again")
            _accepted(current)

        write_operations(
            current.target,
            current.operations,
            recheck=recheck,
            tracking=installation.Installation(
                load_profile(current.target / _PROFILE),
                current.resolution,
                expected=current.history,
            ),
        )
    except (OSError, DocumentError) as exc:
        raise PackError(f"Packs were not applied: {exc}") from exc


def write_operations(
    target,
    operations,
    *,
    recheck,
    directories=(),
    verify=None,
    tracking=None,
):
    from .project_writer import project_writer

    with project_writer(target):
        _write_locked(target, operations, recheck, directories, verify, tracking)


def _write_locked(target, operations, recheck, directories, verify, tracking):
    """Stage as one unit, recheck before committing and restore only our writes."""
    pending = [op for op in operations if op.action not in _UNWRITTEN]
    if any(op.action == "protected" for op in pending):
        raise PackError("Protected resources require reconciliation before setup")
    history = installation.begin(target, tracking) if tracking else None
    if not pending and not directories:
        if history is None:
            return
        before, record = history
        if before == installation.finish(target, record, tracking, operations, set(), {}, []):
            recheck()
            if verify:
                verify()
            return
    completed, created, stats = [], [], {}

    def ensure(folder):
        if folder == target:
            return
        if folder.is_symlink():
            raise PackError(f"Refusing symlink directory: {folder}")
        if not folder.exists():
            ensure(folder.parent)
            folder.mkdir()
            created.append(folder)

    def unchanged(op):
        if _existing(target, op.path) != op.before:
            raise PackError(f"Stale destination {op.path}; preview again")

    try:
        with tempfile.TemporaryDirectory(dir=target, prefix=".govkit-stage-") as staging:
            staged = {}
            for op in pending:
                path = _destination(target, op.path)
                if path.exists():
                    stats[op.path] = path.stat()
                if op.content is not None:
                    staged[op.path] = stage_bytes(Path(staging) / "payload", op.content)
                    if op.path in stats:
                        staged[op.path].chmod(stats[op.path].st_mode & 0o777)
            recheck()
            for op in operations:
                if op.action != "left":
                    unchanged(op)
            for folder in directories:
                ensure(target / safe_relative(folder))
            for op in pending:
                destination = _destination(target, op.path)
                if tracking and tracking.setup_agent:
                    # The bootstrap skill reserves a new, exclusive directory.
                    ensure(destination.parent.parent)
                    destination.parent.mkdir()
                    created.append(destination.parent)
                    unchanged(op)
                    os.link(staged[op.path], destination)
                    completed.append(op)
                    continue
                ensure(destination.parent)
                unchanged(op)
                if op.content is None:
                    destination.unlink()
                else:
                    os.replace(staged[op.path], destination)
                completed.append(op)
            if verify:
                verify()
            if history is not None:
                before, record = history
                path = installation.RECEIPT
                destination = _destination(target, path)
                ensure(destination.parent)
                content = installation.finish(
                    target,
                    record,
                    tracking,
                    operations,
                    {op.path for op in completed},
                    stats,
                    created,
                )
                receipt = PackOperation(
                    path, "update" if before else "create", before, content, "govkit"
                )
                unchanged(receipt)
                if content != before:
                    # Never publish a record that a subsequent installer would reject.
                    installation.read_receipt(content)
                    staged_receipt = stage_bytes(Path(staging) / "receipt", content)
                    if before is not None:
                        stats[path] = destination.stat()
                        staged_receipt.chmod(stats[path].st_mode & 0o777)
                    unchanged(receipt)
                    os.replace(staged_receipt, destination)
                    completed.append(receipt)
    except BaseException as exc:
        kept = []
        for op in reversed(completed):
            try:
                destination = _destination(target, op.path)
                if _existing(target, op.path) != op.content:
                    kept.append(op.path)
                    continue
                if op.before is None:
                    destination.unlink()
                else:
                    restore = stage_bytes(destination, op.before)
                    try:
                        os.replace(restore, destination)
                        stat = stats[op.path]
                        destination.chmod(stat.st_mode & 0o777)
                        os.utime(destination, ns=(stat.st_atime_ns, stat.st_mtime_ns))
                    finally:
                        restore.unlink(missing_ok=True)
            except (OSError, PackError):
                kept.append(op.path)
        for directory in reversed(created):
            try:
                directory.rmdir()
            except OSError:
                pass  # An intervening writer may have added its own files.
        if kept:
            raise PackError(
                f"Rollback left changed paths for manual recovery: {', '.join(kept)}"
            ) from exc
        raise


def _verify_lock_snapshot(
    target: Path, *, include_skills: bool = True
) -> tuple[dict | None, LockVerification]:
    """Keep the replayed document together with its profile/resource verification."""
    target = target.absolute()
    try:
        lock, files, _ = _read_lock(target)
        profile = load_profile(_destination(target, _PROFILE))
        if profile.digest != lock["profile_digest"]:
            raise PackError("Accepted profile changed; preview and apply its pack plan")
        decisions = []
        for relative, expected in files.items():
            if not include_skills and not relative.startswith(".govkit/packs/"):
                continue
            if not _matches(relative, _existing(target, relative), expected):
                decisions.append(
                    PackDecision(
                        "resource-drift", (relative,), "Missing or modified installed resource"
                    )
                )
        states = []
        for relative, digest in sorted(lock.get("project_files", {}).items()):
            before, writable = _held(target, relative)
            if before is not None and content_digest(before) == digest:
                states.append((relative, "current"))
            else:
                states.append((relative, "write" if writable and before is None else "left"))
        return lock, LockVerification(lock["agent"], tuple(decisions), tuple(states))
    except (OSError, DocumentError, PackError) as exc:
        return None, LockVerification(None, (PackDecision("invalid-lock", (_LOCK,), str(exc)),))


def verify_lock(target: Path, *, include_skills: bool = True) -> LockVerification:
    return _verify_lock_snapshot(target, include_skills=include_skills)[1]


def locked_check_requirements(target: Path) -> tuple[tuple[str, bool], ...]:
    """Expose selected controls only after replaying their pinned lock inputs."""
    lock, _, _ = _read_lock(target.absolute())
    return tuple(
        (identifier, check["required"]) for identifier, check in sorted(lock["checks"].items())
    )


def verified_lock_document(target: Path) -> dict:
    """Read the replayed lock only when current profile and all resources match.

    Planning consumers may advertise native guidance only through this verified
    boundary. Return that exact snapshot, never a later unverified reread. This
    is an observation, not a transaction against concurrent filesystem writers
    or approval/check-execution evidence.
    """
    lock, verification = _verify_lock_snapshot(target)
    if lock is None or not verification.ready:
        raise PackError("Pinned profile/resources are unavailable or modified; run pack verify")
    return lock


def execute_check(
    target: Path,
    check_id: str,
    arguments: tuple[str, ...],
    *,
    working_directory: Path | None = None,
) -> subprocess.CompletedProcess:
    """Execute an explicitly requested pinned Python control, independently of skills."""
    target = target.absolute()
    lock, verification = _verify_lock_snapshot(target, include_skills=False)
    if lock is None or not verification.ready:
        raise PackError(
            "Pinned check verification failed: "
            + "; ".join(d.message for d in verification.decisions)
        )
    if check_id not in lock["checks"]:
        raise PackError(f"No selected executable check: {check_id}")
    script = _destination(target, lock["checks"][check_id]["path"])
    return subprocess.run(
        [sys.executable, "-I", str(script), *arguments],
        cwd=working_directory if working_directory is not None else target,
        capture_output=True,
        text=True,
        check=False,
    )
