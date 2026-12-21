# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Read bounded, declared pack content from existing extension distribution."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path, PurePosixPath, PureWindowsPath

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.version import InvalidVersion, Version

from . import paths
from .agent_layout import AGENT_LAYOUTS
from .marker import TYPE_AREA
from .pack_models import PackCheck, PackDependency, PackFile, PackSkill, PackSnapshot
from .schema_validation import (
    DocumentError,
    canonical_json,
    content_digest,
    parse_document,
    validate_document,
)


class PackError(ValueError):
    """Invalid, unsafe or inconsistent pack input/operation."""


def safe_relative(value: str) -> str:
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise PackError(f"Unsafe relative resource path: {value!r}")
    parts = value.split("/")
    if (
        PurePosixPath(value).is_absolute()
        or PureWindowsPath(value).is_absolute()
        or any(p in ("", ".", "..") for p in parts)
    ):
        raise PackError(f"Unsafe relative resource path: {value!r}")
    return value


def contained_file(root: Path, relative: str) -> Path:
    relative = safe_relative(relative)
    current = root
    if root.is_symlink():
        raise PackError(f"Pack root is a symlink: {root}")
    for part in relative.split("/"):
        current = current / part
        if current.is_symlink():
            raise PackError(f"Refusing symlink resource: {relative}")
    if not current.is_file():
        raise PackError(f"Missing required resource: {relative}")
    return current


def _legacy_contract(manifest: dict) -> dict:
    """Levels survive only as provenance; actual references create dependencies."""
    provides = [manifest["id"]]
    dependencies = {}
    resources = []
    for contract in manifest.get("contract_sets", []):
        provides.extend(contract.get("capabilities", []))
        resources.extend({"path": p, "kind": "contract"} for p in contract.get("paths", []))
        for reference in contract.get("relates_to", {}).get("extends", []):
            parts = reference.split("/")
            if len(parts) > 2 and parts[0] == "extensions" and parts[1] != manifest["id"]:
                dependencies[parts[1]] = {
                    "capability": parts[1],
                    "version": "*",
                    "reason": f"Referenced contract {reference}",
                }
    resources.extend(
        {"path": p["path"], "kind": "defaults"} for p in manifest.get("implementation_profiles", [])
    )
    resources.extend({"path": p["path"], "kind": "example"} for p in manifest.get("templates", []))
    return {
        "schema_version": 1,
        "provides": list(dict.fromkeys(provides)),
        "requires": list(dependencies.values()),
        "resources": resources,
    }


def _skill(entry: dict) -> PackSkill:
    """One skill entry. The two optional keys are checked here as well as by
    the schema: a manifest pinned in a lock is read through this path too."""
    types = entry.get("project_types", [])
    if "project_types" in entry and (
        not isinstance(types, list)
        or not types
        or len(set(types)) != len(types)
        or any(t not in TYPE_AREA for t in types)
    ):
        raise PackError(f"Skill {entry['install_as']} names project types that cannot be used")
    level_install = entry.get("level_install", False)
    if not isinstance(level_install, bool):
        raise PackError(f"Skill {entry['install_as']}: level_install must be true or false")
    return PackSkill(entry["path"], entry["install_as"], tuple(types), level_install)


_STACK = re.compile(r"[a-z0-9][a-z0-9-]*")


def _project_file(resource: dict) -> tuple[str | None, tuple[str, ...], tuple[str, ...]]:
    """Where a resource is written as a project file, and for which project
    types and stacks (ADR 0047, ADR 0049). Checked here as well as by the
    schema: a manifest pinned in a lock is read through this path too."""
    destination = resource.get("install_to")
    types = resource.get("project_types", [])
    stacks = resource.get("stacks", [])
    if destination is None:
        if "project_types" in resource:
            raise PackError(f"Resource {resource['path']} names project types but no destination")
        if "stacks" in resource:
            raise PackError(f"Resource {resource['path']} names stacks but no destination")
        return None, (), ()
    if "stacks" in resource and (
        not isinstance(stacks, list)
        or not stacks
        or any(not isinstance(s, str) or not _STACK.fullmatch(s) for s in stacks)
        or len(set(stacks)) != len(stacks)
    ):
        raise PackError(f"Resource {resource['path']} names stacks that cannot be used")
    safe_relative(destination)
    if destination.split("/")[0] == ".govkit":
        raise PackError(f"A project file may not be written under .govkit/: {destination}")
    if "project_types" in resource and (
        not isinstance(types, list)
        or not types
        or len(set(types)) != len(types)
        or any(t not in TYPE_AREA for t in types)
    ):
        raise PackError(f"Resource {resource['path']} names project types that cannot be used")
    return destination, tuple(types), tuple(stacks)


def load_pack(
    root: Path, *, source_kind: str = "local", _payload: dict[str, bytes] | None = None
) -> PackSnapshot:
    """Read a pack or validate a bundled projection using the same manifest rules."""

    def read(relative: str) -> bytes:
        if _payload is not None:
            return _payload[safe_relative(relative)]
        return contained_file(root, relative).read_bytes()

    root = root.absolute()
    try:
        if source_kind not in ("bundled", "local"):
            raise PackError("Pack source must be bundled or local")
        manifest_bytes = read("manifest.yaml")
        manifest = parse_document(manifest_bytes)
        validate_document(manifest, "extension-manifest")
        block = (
            manifest["capability_pack"]
            if "capability_pack" in manifest
            else _legacy_contract(manifest)
        )
        validate_document(block, "capability-pack")
        identifier = manifest["id"]
        if "asset_set" in block and (
            source_kind != "bundled"
            or root != paths.EXTENSION_PACKS_DIR / identifier
            or block["asset_set"] != f"{identifier}-v1"
            or "renderer" in block
        ):
            raise PackError("Only a bundled provider may reference its own asset set")
        package_version = str(Version(manifest["version"]))
        minimum = str(Version(manifest.get("govkit_min_version", "0.0.0")))
        requires = tuple(
            PackDependency(d["capability"], d["version"], d["reason"])
            for d in block.get("requires", [])
        )
        for dependency in requires:
            SpecifierSet("" if dependency.version == "*" else dependency.version)
        skills = tuple(_skill(s) for s in manifest.get("skills", []))
        checks = tuple(
            PackCheck(c["id"], c["path"], c.get("required", False)) for c in block.get("checks", [])
        )
        for kind, identifiers in (
            ("skill", [s.install_as for s in skills]),
            ("check", [c.id for c in checks]),
        ):
            if len(set(identifiers)) != len(identifiers):
                raise PackError(f"Duplicate {kind} identifier in {identifier}")
        files = {}
        # Kept apart from `files`: a later entry for the same path, such as a
        # skill's own file, must not lose the destination.
        project_files = {}

        def include(relative: str, kind: str) -> None:
            files[relative] = PackFile(relative, read(relative), kind)

        files["manifest.yaml"] = PackFile("manifest.yaml", manifest_bytes, "manifest")
        for resource in block.get("resources", []):
            include(resource["path"], resource["kind"])
            destination, types, stacks = _project_file(resource)
            if destination is None:
                continue
            if resource["path"] in project_files:
                # The later entry would replace the earlier one without a word.
                raise PackError(
                    f"Resource {resource['path']} in {identifier} states more than one destination"
                )
            # One destination may be stated again only for other stacks: the
            # profile's one stack then selects at most one of them (ADR 0049).
            for other, _, others in project_files.values():
                if other == destination and (not stacks or not others or set(stacks) & set(others)):
                    raise PackError(
                        f"Duplicate project file destination in {identifier}: {destination}"
                    )
            project_files[resource["path"]] = (destination, types, stacks)
        for skill in skills:
            skill_path = safe_relative(skill.path)
            include(f"{skill_path}/SKILL.md", "skill")
            if _payload is not None:
                for name in _payload:
                    if name.startswith(skill_path + "/"):
                        include(name, "skill")
                continue
            for path in sorted((root / skill_path).rglob("*")):
                if path.is_symlink():
                    raise PackError(f"Refusing symlink skill resource: {path.relative_to(root)}")
                if path.is_file():
                    include(path.relative_to(root).as_posix(), "skill")
        for check in checks:
            if not check.path.endswith(".py"):
                raise PackError(f"Check {check.id} must name a Python entrypoint")
            include(check.path, "check")
        for license_file in manifest.get("origin", {}).get("license_files", []):
            include(license_file, "license")
        ordered = tuple(
            replace(
                files[key],
                install_to=project_files[key][0],
                project_types=project_files[key][1],
                stacks=project_files[key][2],
            )
            if key in project_files
            else files[key]
            for key in sorted(files)
        )
        digest = content_digest(
            canonical_json({f.path: content_digest(f.content) for f in ordered}).encode()
        )
        legacy = (
            {"supported_levels": manifest["supported_levels"]}
            if "supported_levels" in manifest
            else {}
        )
        return PackSnapshot(
            identifier,
            package_version,
            minimum,
            tuple(dict.fromkeys((identifier, *block["provides"]))),
            requires,
            tuple(block.get("conflicts", [])),
            tuple(manifest.get("supported_project_types", [])),
            tuple(block.get("agents", sorted(AGENT_LAYOUTS))),
            skills,
            checks,
            ordered,
            digest,
            source_kind,
            root,
            legacy,
            block.get("asset_set"),
            block.get("renderer"),
        )
    except (DocumentError, OSError, InvalidVersion, InvalidSpecifier, TypeError, KeyError) as exc:
        raise PackError(f"Invalid pack {root.name}: {exc}") from exc


def bundled_catalog() -> tuple[PackSnapshot, ...]:
    return tuple(
        load_pack(p.parent, source_kind="bundled")
        for p in sorted(paths.EXTENSION_PACKS_DIR.glob("*/manifest.yaml"))
    )
