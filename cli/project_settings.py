# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Read accepted delivery settings without installing, migrating or inferring consent."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

from .profiles import ProjectProfile, load_profile, load_resolution
from .schema_validation import DocumentError
from .skill_context import ContextFacts, facts_from_marker, facts_from_profile

_DELIVERY = frozenset({"delivery-assurance", "gherkin-delivery"})


def declares_delivery(profile: ProjectProfile) -> bool:
    """Also recognize an incomplete preset so it cannot fall back to legacy defaults."""
    return any(c.id == "delivery-assurance" for c in profile.repository.capabilities) or (
        profile.document["source"]["reference"].startswith("govkit:preset/")
    )


def has_pack_state(root: Path) -> bool:
    """An empty, pre-existing packs directory may outlive a removed installation."""
    path = root / "packs"
    try:
        return path.is_symlink() or (path.exists() and (not path.is_dir() or any(path.iterdir())))
    except OSError:
        return True


def has_profile_state(target: Path) -> bool:
    root = target / ".govkit"
    return (
        root.is_symlink()
        or has_pack_state(root)
        or any(
            path.exists() or path.is_symlink()
            for path in (
                root / "profile.yaml",
                root / "pack-lock.json",
                root / "resolution.json",
            )
        )
    )


def stack_record(facts: ContextFacts) -> dict:
    if not facts.stack_id:
        return {}
    return {
        "id": facts.stack_id,
        "version": facts.stack_version,
        "display_name": facts.stack_display_name,
    }


class SettingsError(ValueError):
    """An installation is present but its obligations cannot be determined."""


@dataclass(frozen=True)
class ProjectSettings:
    facts: ContextFacts
    marker: dict | None = None
    profile: ProjectProfile | None = None
    lock: dict | None = None

    @property
    def capabilities(self) -> frozenset[str]:
        if self.profile is None:
            return frozenset()
        return frozenset(c.id for c in self.profile.repository.capabilities)

    @property
    def delivery(self) -> bool:
        return _DELIVERY <= self.capabilities

    @property
    def agent(self) -> str | None:
        if self.profile:
            return self.profile.repository.integrations.agent
        return (self.marker or {}).get("agent")

    def legacy_level(self, explicit: str | None) -> str | None:
        """Only unconfigured projects and legacy installs have a level default."""
        if self.delivery:
            return None
        return explicit or (self.marker or {}).get("level") or "3"

    def diagnostics(self) -> dict | None:
        """Input for existing doctor and checklist checks. Never manufacture a level."""
        if not self.delivery:
            return self.marker
        facts = self.facts
        return {
            "agent": self.agent,
            "version": self.lock["govkit_version"],
            "options": {"type": facts.project_type, "ci": facts.ci, "stack": facts.stack_id},
            "stack": stack_record(facts),
            "authority": facts.authority,
            "capabilities": self.capabilities,
            "installed_paths": frozenset(self.lock["files"]),
        }


def _check_migration(target, marker, profile):
    """Both sources remain binding. A lock by itself cannot authorize migration."""
    from .migration import METADATA, RECEIPT, SOURCE, _legacy_checks
    from .schema_validation import content_digest, read_document, validate_document

    if marker is None or profile.document["source"]["reference"] != SOURCE:
        raise SettingsError("reconcile the legacy marker and delivery profile before use")
    if any((target / path).is_symlink() for path in (SOURCE, RECEIPT)):
        raise SettingsError("unsafe migration metadata link")
    receipt = read_document(target / RECEIPT)
    validate_document(receipt, "migration-receipt")
    source = read_document(target / SOURCE)
    if (
        receipt["profile_digest"] != profile.digest
        or any(
            receipt["created"][path]["digest"] != content_digest((target / path).read_bytes())
            for path in METADATA
        )
        or source["marker"] != marker
        or source["preset"] != {"4": "spec-driven", "5": "genai"}.get(marker.get("level"))
        or set(source["preserved_paths"]) != set(receipt["preserved"])
        or "migration:legacy-controls" not in _legacy_checks(profile.document)
    ):
        raise SettingsError("reconcile conflicting migration receipt, profile and legacy marker")


def _read(target: Path) -> ProjectSettings:
    from .project_writer import check_recovery

    try:
        check_recovery(target)
    except DocumentError as exc:
        raise SettingsError(str(exc)) from exc
    root = target / ".govkit"
    if root.is_symlink():
        raise SettingsError("unsafe .govkit link")
    backup = target / ".govkit.legacy.bak"
    if not root.exists() and (backup.exists() or backup.is_symlink()):
        raise SettingsError("recover the interrupted legacy marker migration")
    marker_path = root / "marker.json" if root.is_dir() else root
    profile_path = root / "profile.yaml"
    lock_path = root / "pack-lock.json"
    resolution_path = root / "resolution.json"
    for path in (marker_path, profile_path, lock_path, resolution_path, root / "packs"):
        if path.is_symlink():
            raise SettingsError(f"unsafe link at {path}")
    marker = None
    if marker_path.exists():
        if not marker_path.is_file():
            raise SettingsError("expected a regular marker file")
        try:
            marker = json.loads(marker_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SettingsError(f"marker {marker_path} could not be read") from exc
        if not isinstance(marker, dict):
            raise SettingsError("invalid marker")
        if marker.get("level") is not None and marker["level"] not in ("3", "4", "5"):
            raise SettingsError("invalid marker level")
        authority = marker.get("authority", {"source": "none"})
        if not isinstance(authority, dict) or authority.get("source", "none") not in (
            "none",
            "pdg",
        ):
            raise SettingsError("invalid marker authority")
    legacy = ProjectSettings(facts_from_marker(marker or {}), marker)
    if not profile_path.exists():
        if (root / "migration.json").exists() or (root / "migration-source.json").exists():
            raise SettingsError("restore the migrated profile and receipt before use")
        if resolution_path.exists() or has_pack_state(root):
            raise SettingsError("missing .govkit/profile.yaml")
        if lock_path.exists():
            # ADR 0048 also permits a legacy marker beside a list of protected
            # destinations. It cannot stand in for an actual installation lock.
            from .pack_left import LockUnreadable, destinations

            try:
                destinations(target)
            except LockUnreadable as exc:
                raise SettingsError(str(exc)) from exc
            if marker is None or set(json.loads(lock_path.read_bytes())) != {"project_files"}:
                raise SettingsError("missing .govkit/profile.yaml")
        return legacy

    if not profile_path.is_file():
        raise SettingsError("expected a regular profile file")
    profile = load_profile(profile_path)
    doc = profile.document
    caps = {c.id for c in profile.repository.capabilities}
    delivery = _DELIVERY <= caps
    preset = doc["source"]["reference"].startswith("govkit:preset/")
    if preset and not delivery:
        raise SettingsError("incomplete preset capabilities")
    facts = facts_from_profile(profile)
    if marker is not None:
        if "authority" in doc and legacy.facts.authority["source"] != facts.authority["source"]:
            raise SettingsError("conflicting marker and profile authority")
    if delivery and (
        marker is not None
        or doc["source"]["reference"] == ".govkit/migration-source.json"
        or (root / "migration.json").exists()
        or (root / "migration-source.json").exists()
    ):
        _check_migration(target, marker, profile)
    pdg = facts.authority["source"] == "pdg" or doc.get("integrations", {}).get("pdg", {}).get(
        "publishing"
    )
    lock = None
    if delivery or pdg or lock_path.exists() or has_pack_state(root):
        from .pack_store import verified_lock_document

        lock = verified_lock_document(target)
        if lock["profile_digest"] != profile.digest:
            raise SettingsError("profile changed during verification")
    if delivery:
        if not resolution_path.is_file():
            raise SettingsError("missing .govkit/resolution.json")
        resolution = load_resolution(resolution_path)
        if not resolution.ready or resolution.profile_digest != profile.digest:
            raise SettingsError("stale or incomplete profile resolution")
        if not lock.get("asset_rendering"):
            raise SettingsError("missing delivery resources")
    # A retained legacy installation still governs a partial migration.
    if marker is not None and not delivery:
        return legacy
    return ProjectSettings(facts, marker=marker, profile=profile, lock=lock)


def project_settings(
    target: Path, *, level: str | None = None, legacy_command: bool = False
) -> ProjectSettings:
    try:
        settings = _read(target)
        if legacy_command and settings.marker is not None:
            if not settings.marker.get("level"):
                raise SettingsError("missing legacy marker level")
            # Preserve flat-file migration and deprecation warnings only for
            # commands which already used the migrating reader.
            from .marker import read_govkit_marker

            if read_govkit_marker(target) != settings.marker:
                raise SettingsError("marker changed during inspection")
    except DocumentError as exc:
        # Schema/parser diagnostics can quote values from the checkout. In
        # particular an authority check must not copy those into a CI log.
        raise SettingsError(
            "Cannot verify project profile or resolution. Restore the accepted metadata "
            "and run govkit pack verify."
        ) from exc
    except (OSError, ValueError, AttributeError, TypeError, KeyError) as exc:
        raise SettingsError(
            f"Cannot verify project profile or marker: {exc}. Restore or reconcile .govkit metadata and run govkit pack verify."
        ) from exc
    if settings.delivery and level is not None:
        raise SettingsError("Cannot override a verified profile with --level")
    return settings


def command_settings(target: Path, *, level: str | None = None) -> ProjectSettings:
    try:
        return project_settings(target, level=level, legacy_command=True)
    except SettingsError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
