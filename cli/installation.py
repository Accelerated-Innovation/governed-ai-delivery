# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Installation history for pack-based installations (ADR 0051).

Only the installer supplies paths and bytes. A receipt is evidence of earlier
observations, never a list of destinations to write or authority to delete.
"""

from __future__ import annotations

import json
import stat
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from . import version
from .agent_layout import AGENT_LAYOUTS
from .headers import GOVKIT_BLOCK_BEGIN, GOVKIT_BLOCK_END
from .pack_loading import PackError, safe_relative
from .schema_validation import canonical_json, content_digest, validate_document

if TYPE_CHECKING:
    from .pack_models import PackResolution
    from .profiles import ProjectProfile

RECEIPT = ".govkit/installation.json"
RETAINED = ".govkit/retained-templates.json"
LOCK = ".govkit/pack-lock.json"


@dataclass(frozen=True)
class Installation:
    """Explicit opt-in. Team operations such as govkit init never opt in."""

    profile: ProjectProfile | None = None
    resolution: PackResolution | None = None
    setup_agent: str | None = None
    expected: dict | None = None


def _digest(data):
    return None if data is None else content_digest(data)


def encode_receipt(record):
    payload = canonical_json(record).encode()
    return (canonical_json({**record, "checksum": content_digest(payload)}) + "\n").encode()


def read_receipt(content: bytes, *, retained: bool = False) -> dict:
    """Require canonical bytes, including the checksum. It detects damage, not authorship."""
    try:
        record = json.loads(content)
        validate_document(record, "retained-templates" if retained else "installation")
        record.pop("checksum")
        if content != encode_receipt(record):
            raise ValueError("non-canonical or edited receipt")
        for path in (*record["files"], *record["directories"]):
            safe_relative(path)
        for entry in record["files"].values():
            if "source" in entry:
                safe_relative(entry["source"]["resource"])
            if not retained and entry["origin"] == "created" and (
                entry["initial_exists"] is not False
                or entry["first_action"] not in ("create", "write")
            ):
                raise ValueError("Inconsistent creation history")
        return record
    except (TypeError, KeyError, ValueError, RecursionError) as exc:
        raise PackError(f"Reconcile invalid {RETAINED if retained else RECEIPT}") from exc


def _mode(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(info.st_mode) or (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise PackError(f"Refusing linked installation path: {path}")
    return info.st_mode


def _file(path):
    mode = _mode(path)
    if mode is None:
        return None
    if not stat.S_ISREG(mode) or path.lstat().st_nlink != 1:
        raise PackError(f"Expected a private regular installation file: {path}")
    return path.read_bytes()


def _tracked(target: Path) -> bool:
    """Legacy and migration writes stay separate."""
    from .project_writer import check_recovery

    check_recovery(target)
    root = target / ".govkit"
    mode = _mode(root)
    if mode is not None and not stat.S_ISDIR(mode):
        return False
    if any(
        _mode(root / name) is not None
        for name in ("marker.json", "migration.json", "migration-source.json")
    ):
        return False
    if _mode(target / RETAINED) is not None:
        raise PackError(
            "Resolve retained templates before starting another installation. Preview "
            "govkit unapply --include-templates or govkit unapply --forget-templates on this target."
        )
    return True


def _summary(content):
    return {"path": RECEIPT, "before_digest": _digest(content)}


def _check_agent(record: dict, agent: str | None) -> None:
    """One shared native directory can represent only one recorded identity."""
    layout = AGENT_LAYOUTS.get(agent)
    if not layout or not layout.skills_dir:
        return
    for prior in record["agents"]:
        if prior != agent and AGENT_LAYOUTS[prior].skills_dir == layout.skills_dir:
            raise PackError(
                f"{layout.skills_dir} is already tracked for {prior}. "
                f"Review the existing installation before selecting {agent}."
            )


def preview_history(
    target: Path, agent: str | None = None, *, require_valid: bool = False
) -> dict | None:
    """Check ownership and include the receipt in preview equality and reviewed digests."""
    if not _tracked(target):
        return None
    before = _file(target / RECEIPT)
    if before is not None and (agent or require_valid):
        try:
            record = read_receipt(before)
        except PackError:
            if require_valid:
                raise
            # Keep damaged bytes in preview equality. A stale preview must be
            # rejected first. begin() validates the receipt before any write.
            return _summary(before)
        _check_agent(record, agent)
    return _summary(before)


def begin(target: Path, scope: Installation):
    tracked = _tracked(target)
    before = _file(target / RECEIPT) if tracked else None
    if scope.expected is not None and (not tracked or scope.expected != _summary(before)):
        raise PackError("Installation history changed. Preview again.")
    if not tracked:
        return None
    if before is not None:
        record = read_receipt(before)
        agent = scope.profile.repository.integrations.agent if scope.profile else scope.setup_agent
        _check_agent(record, agent)
        return before, record
    return None, {
        "schema_version": 1,
        "kind": "installation",
        "installation_id": str(uuid.uuid4()),
        "installed_with": version.GOVKIT_VERSION,
        "component": ".",
        "agents": [],
        "capabilities": [],
        "profile_digest": None,
        "lock_digest": None,
        "directories": [],
        "files": {},
    }


def _template_type(pack, path):
    """Only supplied destinations of selected bundled packs can be candidates."""
    if pack.source_kind != "bundled":
        return None
    parts = PurePosixPath(path).parts
    if pack.id == "architecture-contracts":
        if (
            len(parts) == 4
            and parts[0] == "docs"
            and parts[2] == "architecture"
            and path.endswith(".md")
        ) or (
            len(parts) == 5
            and parts[0] == "docs"
            and parts[2:] == ("architecture", "ADR", "TEMPLATE.md")
        ):
            return "architecture"
        if (
            len(parts) in (3, 4)
            and parts[0] == "governance"
            and parts[-2] == "schemas"
            and path.endswith(".schema.json")
        ):
            return "schema"
    if (
        pack.id in {"delivery-assurance", "genai-operations", "pdg-integration"}
        and len(parts) == 3
        and parts[:2] in {("ci", "github"), ("ci", "azure")}
        and path.endswith(".yml")
    ):
        return "ci"
    return None


def _project_sources(scope):
    if scope.resolution is None:
        return {}
    context = scope.profile.repository.integrations
    return {
        item.install_to: {
            "pack": pack.id,
            "version": pack.version,
            "resource": item.path,
            "digest": content_digest(item.content),
            "template": _template_type(pack, item.install_to),
        }
        for pack in scope.resolution.packs
        for item in pack.files
        if item.written_for(context.project_type, context.stack)
    }


def _kind(op, sources):
    if op.path in sources:
        return "project"
    if op.path.startswith(".govkit/packs/"):
        return "pack"
    if op.owner == "team":
        return "team"
    if op.path.startswith(".govkit/") or op.path == "GOVKIT_SETUP_REVIEW.md":
        return "metadata"
    if PurePosixPath(op.path).name == "AGENTS.md" and "/skills/" not in op.path:
        return "block"
    return "skill" if "/skills/" in op.path else "rule"


def _block(op, entry):
    """Store only inverse instructions for the fenced edit, never the surrounding text."""
    start = GOVKIT_BLOCK_BEGIN.encode()
    end = GOVKIT_BLOCK_END.encode()
    if not op.content or start not in op.content:
        # Removing a pack can leave only the team's text.
        entry.pop("block_digest", None)
        entry.pop("separator", None)
        return
    if op.content.count(start) != 1 or op.content.count(end) != 1:
        raise PackError(f"Ambiguous managed block in {op.path}")
    block = op.content[op.content.index(start) : op.content.index(end) + len(end)]
    entry["block_digest"] = content_digest(block)
    if "separator" not in entry:
        # A block already present without a receipt has no provable separator.
        before = op.before or b""
        if start in before:
            entry["separator"] = None
        else:
            prefix = op.content[: op.content.index(start)]
            separator = prefix[len(before) :]
            if not prefix.startswith(before) or separator not in (b"", b"\n", b"\n\n"):
                raise PackError(f"Cannot record managed block in {op.path}")
            entry["separator"] = separator.decode()


def _observe(files, op, sources, old_mode, new_mode, written):
    kind = _kind(op, sources)
    initial = op.before is not None
    origin = "pre-existing" if initial else "created" if written else "unknown"
    entry = files.setdefault(
        op.path,
        {
            "origin": origin,
            "first_action": op.action,
            "initial_exists": initial if origin != "unknown" else None,
            "initial_digest": _digest(op.before),
            "initial_mode": old_mode,
            "installed_digest": None,
            "installed_mode": None,
            "observed_edit": False,
        },
    )
    if entry["installed_digest"] is not None and (
        entry["installed_digest"] != _digest(op.before) or entry["installed_mode"] != old_mode
    ):
        entry["observed_edit"] = True
    if entry.get("kind", kind) != kind:
        entry["observed_edit"] = True
    entry.update(owner=op.owner, kind=kind)
    if kind == "block":
        _block(op, entry)
    if written:
        entry.update(installed_digest=_digest(op.content), installed_mode=new_mode)
    if kind == "project":
        if op.action == "left" and entry["origin"] == "created":
            entry["observed_edit"] = True
        if written or "source" not in entry:
            entry["source"] = sources[op.path]
        elif sources[op.path]["template"] is None:
            # Never carry eligibility into an unreviewed provider.
            entry["source"]["template"] = None
    entry["restoration"] = _strategy(entry)


def _strategy(entry):
    if entry["kind"] == "block":
        return "managed-block" if entry.get("block_digest") else "preserve"
    if entry["kind"] == "team" or entry["origin"] != "created":
        return "preserve"
    if entry["observed_edit"] or not entry["installed_digest"]:
        return "preserve"
    if entry["kind"] == "project":
        return "template" if entry["source"]["template"] else "preserve"
    return "managed"


def finish(target, record, scope, operations, written, stats, created):
    """Describe actual writes, including the directories created by this transaction."""
    agents = set(record["agents"])
    if scope.setup_agent:
        agents.add(scope.setup_agent)
    if scope.profile:
        repo = scope.profile.repository
        record["component"] = repo.id
        record["capabilities"] = sorted(c.id for c in repo.capabilities)
        record["profile_digest"] = scope.profile.digest
        if repo.integrations.agent in AGENT_LAYOUTS:
            agents.add(repo.integrations.agent)
    record["agents"] = sorted(agents)
    record["directories"] = sorted(
        set(record["directories"]) | {path.relative_to(target).as_posix() for path in created}
    )
    files = record["files"]
    sources = _project_sources(scope)
    for op in operations:
        if op.path == LOCK:
            record["lock_digest"] = _digest(op.content)
            lock = json.loads(op.content)
            record["skills_left"] = lock.get("skills_left", [])
        changed = op.path in written
        # The installer never captures bytes for a linked or inaccessible destination.
        mode = None
        if (op.content if changed else op.before) is not None:
            try:
                mode = stat.S_IMODE((target / op.path).lstat().st_mode)
            except OSError:
                if op.action != "left":
                    raise
        prior = stats.get(op.path)
        old_mode = None if changed else mode
        if prior:
            old_mode = stat.S_IMODE(prior.st_mode)
        _observe(files, op, sources, old_mode, mode, changed)
    return encode_receipt(record)
