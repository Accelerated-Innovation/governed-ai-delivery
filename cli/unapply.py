# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Read-only, local repository removal planning. No prompts, output or execution."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from . import setup_skill
from .agent_layout import AGENT_LAYOUTS
from .headers import GOVKIT_BLOCK_BEGIN, GOVKIT_BLOCK_END
from .installation import LOCK, RECEIPT, RETAINED, encode_receipt, read_receipt
from .schema_validation import canonical_json, content_digest
from .unapply_dependencies import removal_dependencies
from .unapply_inventory import (
    CALIBRATION,
    CONTEXT,
    METADATA,
    REVIEW,
    inventory,
)
from .unapply_state import Snapshot, Unsafe
from .unapply_templates import catalog_match, retained_record, template_catalog

MODES = ("default", "include-templates", "forget-templates")
_UNVERIFIED = "Provider settings, required checks and remote PDG state were not inspected."
_RECONCILE = "Save team changes and reconcile this file with the installed copy before retrying."


@dataclass(frozen=True)
class RemovalPlan:
    """Only the redacted document is public. Never serialize replacement bytes."""

    document: dict
    replacements: dict[str, bytes] = field(repr=False)
    observations: dict = field(repr=False)

    def to_json(self):
        return canonical_json(self.document)


def _inverse(before, owned, entry, *, unchanged):
    """Reverse just the verified append, preserving later team text on either side."""
    begin, end = GOVKIT_BLOCK_BEGIN.encode(), GOVKIT_BLOCK_END.encode()
    block = owned.rstrip(b"\n")
    if before.count(begin) != 1 or before.count(end) != 1 or block not in before:
        raise ValueError
    if entry and (
        entry.get("block_digest") != content_digest(block)
        or entry["restoration"] != "managed-block"
    ):
        raise ValueError
    left, right = before.split(block, 1)
    if (left and not left.endswith(b"\n")) or (right and not right.startswith((b"\n", b"\r\n"))):
        raise ValueError
    separator = entry.get("separator") if entry else None
    if separator is None:
        # No insertion history. Neither the surrounding whitespace nor the file is ours.
        return (
            left + right,
            "Remove only the verified block. Original spacing and file origin are unknown.",
        )
    if not left.endswith(separator.encode()) or (entry["origin"] == "created" and separator):
        raise ValueError
    if (
        entry["origin"] == "pre-existing"
        and entry["initial_digest"] == content_digest(b"")
        and separator
    ):
        raise ValueError
    left = left.removesuffix(separator.encode())
    after = left + right.removeprefix(b"\n")
    if unchanged and not after and entry["origin"] == "created" and not entry["observed_edit"]:
        return None, "GovKit created this file and only its managed block remains."
    return after, "Remove the verified block and inserted separator. Keep the surrounding text."


def _parents(paths):
    return {str(p) for path in paths for p in PurePosixPath(path).parents if str(p) != "."}


class _Planner:
    def __init__(self, target, mode):
        self.view = Snapshot(target)
        self.mode = mode
        self.state = "invalid"
        self.operations = {}
        self.replacements = {}
        self.diagnostics = []
        self.dependencies = []
        self.agents = set()
        self.capabilities = []
        self.identity = None
        self.component = None
        self.candidates = {}
        self.transition = "none"
        self.evidence = set()

    def decide(self, path, action, reason, kind="file", *, replacement=None):
        if path in self.operations and action != "blocked":
            raise Unsafe(path, "Conflicting destinations. Reconcile the installation records.")
        op = {"path": path, "action": action, "kind": kind, "reason": reason}
        self.operations[path] = op
        if replacement is not None:
            self.replacements[path] = replacement
            op["after_digest"] = content_digest(replacement)
        if action == "blocked":
            self.diagnostics.append(f"{path} — {reason}")

    def managed(self, path, expected, entry, owner, kind):
        data = self.view.read(path)
        self.evidence.add(path)
        if data is None:
            self.decide(path, "skip", "Managed file is already absent.", kind)
        elif kind == "block":
            try:
                after, why = _inverse(
                    data,
                    expected,
                    entry,
                    unchanged=entry is not None and self.view.matches(path, entry),
                )
                self.decide(
                    path, "restore" if after is not None else "remove", why, kind, replacement=after
                )
            except ValueError:
                self.decide(
                    path, "blocked", "Managed boundaries or content changed. " + _RECONCILE, kind
                )
        elif data != expected:
            self.decide(path, "blocked", "Modified managed resource. " + _RECONCILE, kind)
        elif (
            entry
            and entry["origin"] == "created"
            and (
                entry["restoration"] != "managed"
                or entry["observed_edit"]
                or not self.view.matches(path, entry)
            )
        ):
            self.decide(
                path, "blocked", "Managed bytes or permissions changed. " + _RECONCILE, kind
            )
        elif entry and entry["origin"] == "unknown":
            self.decide(path, "blocked", "Unknown ownership. " + _RECONCILE, kind)
        elif entry and entry["origin"] == "pre-existing" and kind != "pack":
            self.decide(
                path,
                "blocked",
                "Pre-existing agent file. Save it outside the installation and reconcile ownership.",
                kind,
            )
        else:
            self.decide(path, "remove", f"Verified against the pinned {owner} pack.", kind)

    def resources(self, inv):
        for path, expected in sorted(inv.resources.items()):
            entry = inv.files.get(path)
            owner = inv.owners[path]
            kind = (
                "pack"
                if path.startswith(".govkit/packs/")
                else "block"
                if PurePosixPath(path).name == "AGENTS.md" and "/skills/" not in path
                else "skill"
                if "/skills/" in path
                else "rule"
            )
            if inv.record and (not entry or entry["owner"] != owner or entry["kind"] != kind):
                self.decide(
                    path,
                    "blocked",
                    "Ownership differs between the lock and receipt. " + _RECONCILE,
                    kind,
                )
                continue
            self.managed(path, expected, entry, owner, kind)
        if inv.lock:
            for skill in inv.lock.get("skills_left", []):
                path = f"{AGENT_LAYOUTS[inv.lock['agent']].skills_dir}/{skill}"
                if self.view.directory(path):
                    self.decide(
                        path, "preserve", "The installer skipped this existing skill.", "directory"
                    )
                else:
                    self.decide(path, "skip", "Skipped skill is absent.", "directory")

    def bootstrap(self, inv):
        for path, candidates in inv.setup.items():
            entry = inv.files.get(path)
            data = self.view.read(path)
            if not entry and data is None:
                continue
            if not entry or entry["origin"] != "created":
                self.decide(
                    path, "preserve", "No evidence GovKit created this setup skill.", "skill"
                )
                continue
            # A shared path narrows the candidates. Only the receipt supplies identity.
            recorded = candidates.intersection(inv.record["agents"])
            if entry["kind"] != "skill" or entry["owner"] != setup_skill.NAME or len(recorded) != 1:
                raise Unsafe(path, "Setup ownership conflicts with the installation receipt.")
            (agent,) = recorded
            self.evidence.add(path)
            if data is None:
                self.decide(path, "skip", "Setup skill is absent.", "skill")
            elif (
                data != setup_skill._content(agent)
                or not self.view.matches(path, entry)
                or entry["observed_edit"]
                or entry["restoration"] != "managed"
            ):
                self.decide(
                    path,
                    "blocked",
                    "Setup skill changed or its version cannot be verified. " + _RECONCILE,
                    "skill",
                )
            else:
                self.decide(path, "remove", "Verified installer-created setup skill.", "skill")

    def metadata(self, inv):
        for path, owner in METADATA.items():
            entry = inv.files.get(path)
            data = self.view.read(path)
            if not entry and data is None:
                continue
            self.evidence.add(path)
            if data is None:
                self.decide(path, "skip", "Metadata is absent.", "metadata")
            elif (
                entry
                and (path != REVIEW or (inv.lock and inv.lock.get("asset_rendering")))
                and entry["kind"] == "metadata"
                and entry["owner"] == owner
                and entry["origin"] == "created"
                and entry["restoration"] == "managed"
                and not entry["observed_edit"]
                and self.view.matches(path, entry)
            ):
                self.decide(path, "remove", "Verified generated metadata.", "metadata")
            elif (
                path == LOCK
                and inv.lock
                and (not inv.record or (entry and entry["origin"] == "pre-existing"))
            ):
                self.decide(
                    path, "remove", "Canonical lock verified against the pinned packs.", "metadata"
                )
            else:
                self.decide(
                    path,
                    "blocked",
                    "Keep this pre-existing, edited or unverified metadata. "
                    "Save a copy outside the installation and reconcile the active state before retrying.",
                    "metadata",
                )
        if self.view.read(CALIBRATION) is not None:
            self.decide(CALIBRATION, "preserve", "Team calibration decisions.", "team")

    def templates(self, inv):
        projects = inv.lock.get("project_files", {}) if inv.lock else {}
        names = set(projects) | {
            p for p, e in inv.files.items() if inv.retained or e["kind"] == "project"
        }
        if not names:
            return
        catalog = template_catalog()
        known = {item[0] for item in catalog.values()}
        for path in sorted(names):
            entry = inv.files.get(path)
            source = entry.get("source") if entry else None
            if path in METADATA or path in inv.setup or path in (RECEIPT, RETAINED, CALIBRATION):
                raise Unsafe(path, "Project file conflicts with reserved installation metadata.")
            if path not in projects and path not in known:
                # Never open arbitrary historical paths supplied by a receipt.
                self.decide(
                    path, "preserve", "No supported catalog mapping. Keep this file.", "project"
                )
                continue
            if self.view.read(path) is None:
                self.decide(path, "skip", "Project file is absent.", "project")
                continue
            reason = None
            if not source or entry["origin"] != "created":
                reason = "No first-write evidence. Keep this project file."
            elif entry["observed_edit"] or not self.view.matches(path, entry):
                reason = "Customized content or permissions. Keep the team's copy."
            elif not inv.retained and (
                entry["restoration"] != "template" or entry["owner"] != source["pack"]
            ):
                reason = "Team-owned or outside the eligible template list."
            elif (
                not catalog_match(catalog, path, source)
                or source["digest"] != entry["installed_digest"]
            ):
                reason = "Source, version or bytes are outside the reviewed template catalog."
            elif path in projects and (
                projects[path] != source["digest"]
                or not any(
                    pack["id"] == source["pack"]
                    and pack["source"] == "bundled"
                    and pack["version"] == source["version"]
                    for pack in inv.lock["packs"]
                )
            ):
                reason = "The active pack cannot verify the recorded template."
            if reason:
                self.decide(path, "preserve", reason, "project")
                continue
            self.evidence.add(path)
            self.candidates[path] = entry
            if self.mode == "include-templates":
                self.decide(
                    path, "remove", "Verified untouched template created by GovKit.", "template"
                )
            elif self.mode == "forget-templates":
                self.decide(
                    path,
                    "preserve",
                    "Keep template and relinquish cleanup eligibility.",
                    "template",
                )
            else:
                self.decide(
                    path, "preserve", "Keep template eligible for later cleanup.", "template"
                )

    def receipts(self, inv):
        if not inv.record:
            return
        if inv.retained:
            if self.mode == "default":
                self.transition = "keep-retained"
                self.decide(
                    RETAINED,
                    "preserve",
                    "Inactive receipt. Use --include-templates or --forget-templates.",
                    "receipt",
                )
                self.diagnostics.append(
                    "Inactive installation. Preview govkit unapply --include-templates or govkit unapply --forget-templates."
                )
            else:
                self.transition = "retire-retained"
                self.decide(RETAINED, "remove", "Retire template cleanup history.", "receipt")
            return
        self.transition = "retire-active"
        self.decide(RECEIPT, "remove", "Retire active installation history.", "receipt")
        if self.candidates and self.mode == "default":
            parents = _parents(set(self.candidates) | {RETAINED})
            folders = parents.intersection(inv.record["directories"])
            data = encode_receipt(retained_record(inv.record, self.candidates, folders))
            read_receipt(data, retained=True)
            self.transition = "retain-templates"
            self.decide(
                RETAINED,
                "restore",
                "Write minimal history for later template cleanup.",
                "receipt",
                replacement=data,
            )

    def directories(self, inv):
        if not inv.record:
            return
        parents = _parents(self.evidence | {RECEIPT, RETAINED})
        if inv.lock and inv.lock.get("asset_rendering"):
            parents.add("features")
        for name in sorted(inv.record["directories"], key=lambda p: (-p.count("/"), p)):
            if name not in parents:
                self.decide(
                    name, "preserve", "No independently verified reason to prune.", "directory"
                )
                continue
            if not self.view.directory(name):
                self.decide(name, "skip", "Directory is absent.", "directory")
                continue
            children = {name + "/" + leaf for leaf in self.view.children(name)}
            if self.transition == "retain-templates" and name == ".govkit":
                children.add(RETAINED)
            if (
                inv.retained
                and (
                    self.mode == "default"
                    or (self.mode == "forget-templates" and name != ".govkit")
                )
            ) or any(
                self.operations.get(child, {}).get("action") != "remove" for child in children
            ):
                self.decide(name, "preserve", "Keep directory and remaining contents.", "directory")
            else:
                self.decide(name, "remove", "Prune only if still empty after cleanup.", "directory")

    def callers(self, inv):
        active = bool(inv.profile or inv.lock)
        for dependency in removal_dependencies(self.view, self.operations.values(), active=active):
            self.dependencies.append(dependency)
            self.decide(
                dependency["path"],
                "blocked",
                "Keep this caller. Disconnect or replace "
                + ", ".join(dependency["references"])
                + " and preview again.",
                "pipeline",
            )

    def build(self):
        inv = inventory(self.view)
        if inv.record:
            self.identity = inv.record["installation_id"]
            self.component = inv.record["component"]
        if inv.retained:
            self.state = "retained"
        elif inv.record or inv.profile or inv.lock:
            self.state = "active"
            if inv.record:
                self.agents.update(inv.record["agents"])
            else:
                self.diagnostics.append(
                    "No installation history. Keep ambiguous project files, setup skills and whitespace."
                )
            if inv.profile:
                repo = inv.profile.repository
                self.component = repo.id
                self.capabilities = sorted(c.id for c in repo.capabilities)
                if repo.integrations.agent:
                    self.agents.add(repo.integrations.agent)
            self.resources(inv)
            self.metadata(inv)
            self.bootstrap(inv)
            for name, entry in inv.files.items():
                if name in self.operations or entry["kind"] == "project":
                    continue
                if entry["installed_digest"] is not None and entry["kind"] != "team":
                    raise Unsafe(
                        RECEIPT,
                        "Managed path has no verified provider. Reconcile the receipt and lock.",
                    )
        else:
            self.state = "empty"
            for path in (CONTEXT, REVIEW):
                if self.view.info(path):
                    raise Unsafe(
                        path,
                        "Incomplete installation. Save this file and restore the matching profile and lock.",
                    )
            self.bootstrap(inv)
            self.diagnostics.append(
                "No verified installation or cleanup candidates. Nothing to remove."
            )
            return
        if self.mode == "forget-templates":
            self.diagnostics.append(
                "Forgetting ends automatic cleanup eligibility for retained templates. The templates stay in place."
            )
        self.templates(inv)
        self.receipts(inv)
        self.callers(inv)
        self.directories(inv)

    def result(self):
        operations = list(self.operations.values())
        counts = Counter(op["action"] for op in operations)
        report = {
            "schema_version": 1,
            "kind": "unapply-preview",
            "target": str(self.view.root),
            "mode": self.mode,
            "state": self.state,
            "ready": not counts["blocked"],
            "installation_id": self.identity,
            "component": self.component,
            "agents": sorted(self.agents),
            "capabilities": self.capabilities,
            "receipt_transition": self.transition,
            "summary": {
                name: counts[name] for name in ("remove", "restore", "preserve", "skip", "blocked")
            },
            "dependencies": self.dependencies,
            "unverified": [_UNVERIFIED],
            "operations": operations,
            "diagnostics": self.diagnostics,
        }
        report["digest"] = content_digest(
            canonical_json({"preview": report, "observations": self.view.state}).encode()
        )
        return RemovalPlan(report, self.replacements if report["ready"] else {}, self.view.state)


def preview_unapply(target: Path, *, mode: str = "default") -> RemovalPlan:
    if mode not in MODES:
        raise ValueError("Unknown removal mode")
    planner = _Planner(target, mode)
    try:
        planner.build()
    except Unsafe as exc:
        planner.decide(exc.path, "blocked", str(exc))
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        planner.decide(
            ".",
            "blocked",
            "Cannot verify the installation. Reconcile the records and preview again.",
        )
    return planner.result()
