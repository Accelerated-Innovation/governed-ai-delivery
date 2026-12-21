# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Versioned preset proposals. No target, installed state or network access."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from . import feature_artifacts, paths, version
from .agent_layout import AGENT_LAYOUTS
from .cmd_init import _default_starter_type, _resolve_starter_dir
from .compat import UI_TYPES, is_ui_type
from .manifest import load_manifest, resolve_variant_files
from .overlay import apply_rule_overrides, list_overlays
from .pack_models import PackResolution, PackSnapshot
from .pack_resolution import resolve_packs
from .profiles import ProjectProfile, parse_profile

_BASE = (
    "application-governance",
    "architecture-contracts",
    "gherkin-delivery",
    "agent-governance",
    "delivery-assurance",
)
_MODEL = ("llm-evaluation", "genai-operations")
_SERVICES = {"api", "cli"}
_AGENT_ARCHITECTURE = "skill-oriented-agent-architecture"
_POLICY = (
    "Review behavior, Gherkin scenarios, non-functional requirements and architecture "
    "before implementation. Plan the work, test it and record evidence. Obtain team "
    "approval for decisions. Forecasts are advisory. CI templates stay inactive. "
    "No external checks, publishing or credentials are enabled by default."
)
_MODEL_POLICY = " Review GenAI preflight and model evaluation evidence where applicable."


@dataclass(frozen=True)
class PresetPreview:
    """Requirements describe the intended outcome, even for an incomplete catalog."""

    revision: str
    starter_policy: str
    profile: ProjectProfile
    resolution: PackResolution
    capabilities: frozenset[str]
    required_checks: frozenset[str]
    advisory_checks: frozenset[str]
    skills: frozenset[str]
    rules: frozenset[str]
    gates: frozenset[str]
    starter: str
    requires_review: bool

    @property
    def missing_providers(self) -> frozenset[str]:
        return self.capabilities.difference(self.resolution.available)


def _resources(agent, kind, overlay, ci, genai):
    """Read the existing asset selectors as obligations until pack renderers own them.

    The higher legacy selection sometimes *replaces* whole groups. Keep both
    sets of destinations. Never run apply, produce a marker or read a project.
    """
    manifest = load_manifest(agent)
    options = {"type": kind, "ci": ci}
    if overlay:
        options["stack"] = overlay.id
    skills, rules, gates = set(), set(), set()
    for level in ("4", "5") if genai else ("4",):
        files, _, governed = resolve_variant_files(manifest, {**options, "level": level})
        gates.update(p for p in governed if p.startswith("ci/"))
        for entry in apply_rule_overrides(files, overlay, agent):
            dest = entry["dest"]
            if dest.startswith(AGENT_LAYOUTS[agent].skills_dir + "/"):
                skills.add(PurePosixPath(dest).name)
            elif dest.endswith("/"):
                source = paths.AGENTS_DIR / agent / entry["src"]
                rules.update(dest + p.relative_to(source).as_posix() for p in source.rglob("*.md"))
            else:
                rules.add(dest)
    starter = _resolve_starter_dir(_default_starter_type(kind), "5" if genai else "4")
    return skills, rules, gates, starter.name


def _candidate(revision, project, integrations, desired, current, pdg, pdg_authority):
    """Model the profile *if* accepted. Never infer consent or rewrite an accepted source."""
    if current is None:
        source = {"reference": f"govkit:preset/{revision}", "authority": "accepted"}
        doc = {
            "schema_version": 1,
            "source": source,
            "repository": project,
            "integrations": {**integrations, "pdg": {"publishing": False}},
            "authority": {"source": "none"},
            "capabilities": [],
            "policy": {
                "source": {**source, "reference": f"govkit:policy/{revision}"},
                "required_capabilities": list(desired),
            },
        }
    else:
        doc = current.document
        for group, choices in (("repository", project), ("integrations", integrations)):
            accepted = doc.setdefault(group, {})
            for key, value in choices.items():
                if accepted.get(key) is not None and accepted[key] != value:
                    raise ValueError(f"Review conflicting profile value for {group}.{key}")
                if value is not None:
                    accepted[key] = value
    settings = doc["integrations"]
    if pdg:
        settings["pdg"] = {"publishing": True}
    if pdg_authority:
        doc["authority"] = {"source": "pdg"}
    publishing = settings.get("pdg", {}).get("publishing", False)
    authority = doc.get("authority", {}).get("source") == "pdg"
    if publishing or authority:
        desired += ("pdg-integration",)
    existing = {item["id"] for item in doc["capabilities"]}
    doc["capabilities"].extend({"id": name} for name in desired if name not in existing)
    return parse_profile(doc, preview_pdg=True), publishing, authority


def preview_preset(
    name: str,
    *,
    repository: str,
    agent: str,
    project_type: str,
    ci: str,
    catalog: tuple[PackSnapshot, ...],
    stack: str | None = None,
    pdg: bool = False,
    pdg_authority: bool = False,
    agent_architecture: bool = False,
    current: ProjectProfile | None = None,
    explicit: bool = True,
    conflicts: tuple[str, ...] = (),
    marker_authority: str | None = None,
    prior_required_checks: tuple[str, ...] = (),
) -> PresetPreview:
    """Propose v1 from complete choices. Omitted flags never disable accepted settings."""
    if name not in {"spec-driven", "genai"}:
        raise ValueError(f"Unsupported preset {name!r}")
    genai = name == "genai"
    if agent not in AGENT_LAYOUTS or ci not in {"github", "azure"}:
        raise ValueError("Choose a supported agent and CI provider")
    if project_type not in _SERVICES | UI_TYPES | (set() if genai else {"data"}):
        raise ValueError(f"Unsupported project type {project_type!r} for {name}")
    if agent_architecture and project_type not in _SERVICES:
        raise ValueError("Agent architecture requires an API or CLI project")
    if not all(type(flag) is bool for flag in (pdg, pdg_authority, agent_architecture, explicit)):
        raise ValueError("Preset flags must be booleans")
    if marker_authority not in {None, "none", "pdg"}:
        raise ValueError("Unknown marker authority")
    if current and marker_authority is not None:
        if current.document.get("authority", {}).get("source", "none") != marker_authority:
            raise ValueError("Reconcile conflicting marker and profile authority")
    overlay = next((item for item in list_overlays() if item.id == stack), None) if stack else None
    if is_ui_type(project_type):
        if stack is not None:
            raise ValueError("Omit --stack for standalone UI projects")
    elif not overlay or project_type not in overlay.supported_types:
        raise ValueError(f"Choose a compatible --stack for {project_type}")

    revision = f"{name}@1"
    desired = _BASE
    if genai:
        desired += _MODEL
        if project_type in _SERVICES:
            desired += ("llm-application",)
    if agent_architecture:
        desired += (_AGENT_ARCHITECTURE,)
    profile, publishing, authority = _candidate(
        revision,
        {"id": repository, "project_type": project_type, "stack": stack},
        {"agent": agent, "ci": ci},
        desired,
        current,
        pdg,
        pdg_authority or marker_authority == "pdg",
    )
    resolution = resolve_packs(profile, catalog, govkit_version=version.GOVKIT_VERSION)
    capabilities = frozenset(c.id for c in profile.repository.capabilities)
    if resolution.ready and (
        lost := set(prior_required_checks).difference(resolution.required_checks)
    ):
        raise ValueError(f"Review removal of required pack checks: {', '.join(sorted(lost))}")
    checks = feature_artifacts.selected_checks(capabilities, project_type)
    forecast = feature_artifacts.FORECAST
    required = {feature_artifacts.PREFIX + key for key, _ in checks if key != forecast}
    advisory = {feature_artifacts.PREFIX + key for key, _ in checks if key == forecast}
    # Reapplying a smaller preset must retain previously selected operations.
    operations = "genai-operations" in capabilities
    skills, rules, gates, starter = _resources(agent, project_type, overlay, ci, operations)
    for pack in resolution.packs:
        skills.update(
            s.install_as
            for s in pack.skills
            if not s.project_types or project_type in s.project_types
        )
    if publishing:
        gates.update({f"ci/{ci}/baseline.yml", f"ci/{ci}/verification-run.yml"})
    if authority:
        gates.add(f"ci/{ci}/pdg-authority-gate.yml")
    return PresetPreview(
        revision=revision,
        starter_policy=_POLICY + (_MODEL_POLICY if genai else ""),
        profile=profile,
        resolution=resolution,
        capabilities=capabilities,
        required_checks=frozenset(required.union(resolution.required_checks)),
        advisory_checks=frozenset(advisory),
        skills=frozenset(skills),
        rules=frozenset(rules),
        gates=frozenset(gates),
        starter=starter,
        requires_review=(
            not explicit
            or bool(conflicts)
            or marker_authority is not None
            or (
                current is not None
                and (
                    profile.digest != current.digest
                    or current.document["source"]["reference"] != f"govkit:preset/{revision}"
                )
            )
            or not resolution.ready
            or bool(resolution.required_checks)
        ),
    )
