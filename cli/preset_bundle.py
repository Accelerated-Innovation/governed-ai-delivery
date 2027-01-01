# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Adapt the bundled variant sources into ordered preset assets.

This is the only preset boundary that knows how the two level selections
combine. A descriptor chooses content, never the profile or pack identity.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from . import paths
from .agent_layout import AGENT_LAYOUTS, AGENTS
from .compat import UI_TYPES
from .install_common import resolve_path_scoped_dests
from .manifest import read_manifest, resolve_variant_files
from .overlay import apply_rule_overrides, list_overlays
from .pack_loading import PackError, contained_file, safe_relative
from .schema_validation import validate_document
from .starters import preset_starter

_AGENT = "agent-governance"
DELIVERY = "delivery-assurance"
MODEL = "genai-operations"
_PLANNING = {
    "govkit-architecture-preflight",
    "govkit-spec-planning",
    "govkit-implementation-plan",
    "govkit-ui-architecture-preflight",
    "govkit-ui-spec-planning",
    "govkit-ui-implementation-plan",
}


def tree(root: Path, folder: str):
    directory = root / safe_relative(folder.rstrip("/"))
    if not directory.is_dir() or directory.is_symlink():
        raise PackError(f"Missing or unsafe bundled directory: {folder}")
    for path in sorted(directory.rglob("*")):
        if path.is_symlink():
            raise PackError(f"Symlink in bundled directory: {folder}")
        if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store":
            yield (
                path.relative_to(directory).as_posix(),
                contained_file(root, path.relative_to(root).as_posix()).read_bytes(),
            )


def _agent_files(agent, files, overlay, target):
    files = apply_rule_overrides(files, overlay, agent)
    if target is not None:
        files = resolve_path_scoped_dests(files, target)
    for entry in files:
        root = Path(entry.get("src_root", paths.AGENTS_DIR / agent))
        dest, src = entry["dest"], entry["src"]
        if dest.startswith(AGENT_LAYOUTS[agent].skills_dir + "/"):
            name = PurePosixPath(dest).name
            if name not in _PLANNING:
                yield dest, (root, src, name)
        elif dest.endswith("/"):
            for suffix, data in tree(root, src):
                yield dest + suffix, data
        else:
            yield dest, contained_file(root, src).read_bytes()


@dataclass
class Selection:
    # Keep the first position of a destination when the model layer replaces it.
    files: dict[str, tuple[str, bytes | tuple[Path, str, str]]] = field(default_factory=dict)
    gates: dict[str, str] = field(default_factory=dict)
    starters: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class PresetBundle:
    source: str
    manifest: dict

    @property
    def options(self) -> dict:
        return {key: value for key, value in self.manifest["options"].items() if key != "level"}

    def select(self, kind, ci, stack, *, model: bool, target: Path | None) -> Selection:
        overlay = next((s for s in list_overlays() if s.id == stack), None)
        if kind in UI_TYPES:
            if stack is not None:
                raise PackError("Standalone UIs cannot select a stack")
        elif not overlay or kind not in overlay.supported_types:
            raise PackError(f"Choose a compatible stack for {kind}")
        options = {"type": kind, "ci": ci}
        if overlay:
            options["stack"] = overlay.id
        selection = Selection()
        for level in ("4", "5") if model else ("4",):
            files, _, governed = resolve_variant_files(self.manifest, {**options, "level": level})
            for dest, content in _agent_files(self.source, files, overlay, target):
                if dest not in selection.files or content != selection.files[dest][1]:
                    selection.files[dest] = (MODEL if level == "5" else _AGENT, content)
            owner = MODEL if level == "5" else DELIVERY
            for path in governed:
                if path.startswith("ci/"):
                    selection.gates.setdefault(path, owner)
            starter = preset_starter(kind, level == "5")
            selection.starters.setdefault(starter.name, owner)
        return selection


def preset_bundle(agent: str) -> PresetBundle:
    """Resolve exactly one registered source. Never follow a descriptor as a path."""
    spec = AGENTS[agent]
    manifest = read_manifest(agent)
    source = spec.preset_source or agent
    if spec.preset_source:
        validate_document(manifest, "agent-manifest")
        if manifest["agent"] != agent or manifest.get("preset_source") != source:
            raise PackError(f"Invalid preset source for {agent}")
        if (
            source not in AGENTS
            or AGENTS[source].preset_source
            or AGENTS[source].layout != spec.layout
        ):
            raise PackError(f"Incompatible preset source for {agent}")
        manifest = read_manifest(source)
    if (
        manifest.get("agent") != source
        or "preset_source" in manifest
        or "variants" not in manifest
        or not isinstance(manifest.get("options"), dict)
    ):
        raise PackError(f"Expected built-in variants for {source}")
    return PresetBundle(source, manifest)
