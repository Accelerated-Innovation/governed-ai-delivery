# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Read and cross-check local installation evidence before planning any removal."""

from __future__ import annotations

import json
import stat
from dataclasses import dataclass

from .agent_layout import AGENT_LAYOUTS
from .installation import LOCK, RECEIPT, RETAINED, read_receipt
from .pack_loading import load_pack
from .pack_store import replay_lock
from .profiles import ProjectProfile, parse_profile, parse_resolution
from .project_writer import RECOVERY, RECOVERY_HELP
from .schema_validation import canonical_json, content_digest, parse_document
from .unapply_state import Unsafe, checked

PROFILE = ".govkit/profile.yaml"
RESOLUTION = ".govkit/resolution.json"
CONTEXT = ".govkit/skill_context.yaml"
REVIEW = "GOVKIT_SETUP_REVIEW.md"
CALIBRATION = ".govkit/calibration.json"
METADATA = {
    PROFILE: "profile",
    RESOLUTION: "profile",
    LOCK: "govkit",
    CONTEXT: "govkit",
    REVIEW: "govkit",
}
LEGACY = (
    ".govkit.legacy.bak",
    ".govkit/marker.json",
    ".govkit/migration.json",
    ".govkit/migration-source.json",
)
MIGRATION = (
    "Level, migrated or mixed installation. Follow docs/LEGACY_MIGRATION.md before retrying."
)


@dataclass(frozen=True)
class Inventory:
    record: dict | None
    retained: bool
    profile: ProjectProfile | None
    lock: dict | None
    resources: dict[str, bytes]
    owners: dict[str, str]
    setup: dict[str, set[str]]

    @property
    def files(self):
        return self.record["files"] if self.record else {}


def _receipt(view, name):
    data = view.read(name)
    if data is None:
        return None
    try:
        record = read_receipt(data, retained=name == RETAINED)
        if set(record["directories"]).intersection(record["files"]) or (
            set(record["files"]) | set(record["directories"])
        ).intersection({RECEIPT, RETAINED}):
            raise ValueError
        for path in [*record["files"], *record["directories"]]:
            view.register(path)
        for entry in record["files"].values():
            if "source" in entry:
                checked(entry["source"]["resource"])
            if name == RECEIPT:
                if (entry["installed_digest"] is None) != (entry["installed_mode"] is None):
                    raise ValueError
                if entry["origin"] == "pre-existing" and (
                    entry["initial_exists"] is not True or entry["initial_digest"] is None
                ):
                    raise ValueError
                if entry["origin"] == "created" and (
                    entry["initial_digest"] is not None or entry["initial_mode"] is not None
                ):
                    raise ValueError
        return record
    except (KeyError, ValueError, TypeError, RecursionError) as exc:
        raise Unsafe(
            name, "Invalid receipt. Recover the original from trusted history and preview again."
        ) from exc


def _pins(view, lock):
    """Supply only declared, safely captured bytes. Never import or execute a pack."""

    def load(entry):
        root = f".govkit/packs/{entry['id']}/{entry['digest']}"
        payload = {}
        for path in sorted(lock["files"]):
            if path.startswith(root + "/"):
                data = view.read(path)
                if data is None or content_digest(data) != lock["files"][path]:
                    raise Unsafe(
                        path, "Missing or edited pin. Recover the trusted pack and preview again."
                    )
                payload[path[len(root) + 1 :]] = data
        return load_pack(view.root / root, source_kind=entry["source"], _payload=payload)

    return load


def _lock(view, profile):
    raw = view.read(LOCK)
    if raw is None:
        return None, {}, {}
    try:
        document = json.loads(raw)
        if raw != (canonical_json(document) + "\n").encode():
            raise ValueError
        resources, owners = replay_lock(document, _pins(view, document))
        if not profile or profile.digest != document["profile_digest"]:
            raise Unsafe(PROFILE, "Restore the accepted profile matching the pack lock.")
        for path in [*resources, *document.get("project_files", {})]:
            view.register(path)
        return document, resources, owners
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        raise Unsafe(
            LOCK,
            "Invalid pack lock or pins. Recover a matching lock and pack files, then run govkit pack verify.",
        ) from exc


def _profile(view):
    data = view.read(PROFILE)
    if data is None:
        return None
    try:
        profile = parse_profile(parse_document(data))
        if profile.document["source"]["reference"] == ".govkit/migration-source.json":
            raise Unsafe(PROFILE, MIGRATION)
        return profile
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        raise Unsafe(
            PROFILE, "Recover the accepted profile before removing this installation."
        ) from exc


def inventory(view) -> Inventory:
    view.validate_root()
    if view.info(RECOVERY):
        raise Unsafe(RECOVERY, RECOVERY_HELP)
    root = view.info(".govkit")
    if root and not stat.S_ISDIR(root.st_mode):
        raise Unsafe(".govkit", MIGRATION)
    for path in LEGACY:
        if view.info(path):
            raise Unsafe(path, MIGRATION)
    active = _receipt(view, RECEIPT)
    retained = _receipt(view, RETAINED)
    if retained and (
        active or any(view.info(path) for path in (PROFILE, LOCK, RESOLUTION, CONTEXT, REVIEW))
    ):
        raise Unsafe(
            RETAINED, "Conflicting cleanup and active state. Reconcile the two installations first."
        )
    profile = _profile(view)
    lock, files, owners = _lock(view, profile)
    if not lock and view.children(".govkit/packs"):
        raise Unsafe(LOCK, "Pinned packs without a lock. Recover the matching lock and profile.")
    raw = view.read(RESOLUTION)
    if profile and profile.document["source"]["reference"].startswith("govkit:preset/"):
        if not lock or not lock.get("asset_rendering"):
            raise Unsafe(LOCK, "Incomplete preset. Recover the matching pack lock and its pins.")
        if raw is None:
            raise Unsafe(RESOLUTION, "Incomplete preset. Recover the matching resolution.")
    if raw is not None:
        try:
            resolution = parse_resolution(parse_document(raw))
            if not profile or not resolution.ready or resolution.profile_digest != profile.digest:
                raise ValueError
        except (ValueError, TypeError, KeyError, RecursionError) as exc:
            raise Unsafe(
                RESOLUTION, "Recover the resolution matching the accepted profile."
            ) from exc
    setup: dict[str, set[str]] = {}
    for agent, layout in AGENT_LAYOUTS.items():
        if layout.skills_dir:
            path = f"{layout.skills_dir}/govkit-setup/SKILL.md"
            setup.setdefault(path, set()).add(agent)
    if active:
        if not profile and (
            active["capabilities"] or any(path not in setup for path in active["files"])
        ):
            raise Unsafe(
                RECEIPT, "Standalone setup cannot claim project files or profile metadata."
            )
        if not lock and any(entry["kind"] == "project" for entry in active["files"].values()):
            raise Unsafe(LOCK, "Restore the pack lock before claiming project templates.")
        if active["lock_digest"] != (content_digest(view.read(LOCK)) if lock else None):
            raise Unsafe(
                LOCK, "Receipt and lock disagree. Restore the matching installation records."
            )
        if active["profile_digest"] != (profile.digest if profile else None):
            raise Unsafe(
                PROFILE, "Receipt and profile disagree. Restore the matching installation records."
            )
        if profile:
            repo = profile.repository
            agent = repo.integrations.agent
            if (
                active["component"] != repo.id
                or active["capabilities"] != sorted(c.id for c in repo.capabilities)
                or (agent in AGENT_LAYOUTS and agent not in active["agents"])
            ):
                raise Unsafe(RECEIPT, "Wrong installation scope. Restore this component's receipt.")
        if lock and active.get("skills_left", []) != lock.get("skills_left", []):
            raise Unsafe(
                RECEIPT, "Skipped skills disagree with the pack lock. Restore the receipt."
            )
    return Inventory(active or retained, bool(retained), profile, lock, files, owners, setup)
