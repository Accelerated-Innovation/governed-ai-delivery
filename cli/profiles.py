# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Runtime profile contracts and deterministic records, separate from writes.

Accepted authority is an explicit project assertion, not authenticated approval.
Workflow and maintenance declarations do not execute routing, checks or lookups.
"""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import urlsplit

from packaging.version import InvalidVersion, Version

from . import version
from .resolution import resolve_repository
from .resolution_models import (
    AcceptedPolicy,
    ArchitectureTransition,
    Authority,
    CapabilityRequirement,
    CheckRequirement,
    ContractRef,
    InstallationPlan,
    Integrations,
    JSONValue,
    Observation,
    PolicyException,
    ProposedDecision,
    Provenance,
    Reason,
    RepositoryInput,
    SourceRef,
    UnresolvedDecision,
)
from .schema_validation import (
    DocumentError as ProfileError,
)
from .schema_validation import (
    canonical_json,
    content_digest,
)
from .schema_validation import (
    read_document as _read_document,
)
from .schema_validation import (
    validate_document as _validate,
)


def _source(data: dict) -> SourceRef:
    return SourceRef(data["reference"], Authority(data["authority"]))


def _contract(data: dict) -> ContractRef:
    return ContractRef(_source(data["source"]), tuple(data["scope"]))


def _transition(data: dict) -> ArchitectureTransition:
    exceptions = tuple(
        PolicyException(
            item["id"], _source(item["source"]), tuple(item["scope"]), item["expires_at"]
        )
        for item in data.get("exceptions", [])
    )
    return ArchitectureTransition(
        data["id"],
        _source(data["source"]),
        tuple(data["scope"]),
        data["mode"],
        tuple(_contract(item) for item in data["current"]),
        tuple(_contract(item) for item in data["target"]),
        data["applies_to"],
        exceptions,
    )


@dataclass(frozen=True)
class WorkflowRule:
    id: str
    source: SourceRef
    when: tuple[str, ...]
    required_capabilities: tuple[str, ...]
    additional_checks: tuple[str, ...]


@dataclass(frozen=True)
class ReleaseSource:
    id: str
    url: str
    channels: tuple[str, ...]


@dataclass(frozen=True)
class VersionConstraint:
    component: str
    source_id: str
    channel: str
    pin: str | None
    compatibility: str | None


@dataclass(frozen=True)
class MaintenancePolicy:
    sources: tuple[ReleaseSource, ...] = ()
    constraints: tuple[VersionConstraint, ...] = ()
    metadata_max_age_hours: int | None = None
    assessment_max_age_hours: int | None = None
    allow_refresh: bool = False


@dataclass(frozen=True)
class ProjectProfile:
    repository: RepositoryInput
    workflows: tuple[WorkflowRule, ...]
    maintenance: MaintenancePolicy
    required_capabilities: tuple[str, ...]
    context_requirements: tuple[tuple[str, tuple[str, ...]], ...]
    _document: dict[str, JSONValue]

    @property
    def document(self) -> dict[str, JSONValue]:
        return deepcopy(self._document)

    @property
    def digest(self) -> str:
        return content_digest(canonical_json(self._document).encode("utf-8"))


def _unique(items: list[dict], location: str, key: str = "id") -> None:
    seen = set()
    for item in items:
        if item[key] in seen:
            raise ProfileError(f"{location}: duplicate {key} {item[key]!r}")
        seen.add(item[key])


def _maintenance(data: dict) -> MaintenancePolicy:
    sources = tuple(
        ReleaseSource(s["id"], s["url"], tuple(s["channels"])) for s in data.get("sources", [])
    )
    constraints = tuple(
        VersionConstraint(
            c["component"], c["source_id"], c["channel"], c.get("pin"), c.get("compatibility")
        )
        for c in data.get("constraints", [])
    )
    by_id = {s.id: s for s in sources}
    for source in sources:
        parsed = urlsplit(source.url)
        if parsed.username is not None or parsed.password is not None:
            raise ProfileError("maintenance/sources: URLs must not contain embedded credentials")
    for constraint in constraints:
        source = by_id.get(constraint.source_id)
        if source is None or constraint.channel not in source.channels:
            raise ProfileError(
                f"maintenance: {constraint.component} must reference an approved source/channel"
            )
        if constraint.pin is None and constraint.compatibility is None:
            raise ProfileError(
                f"maintenance: {constraint.component} needs a pin or compatibility constraint"
            )
    return MaintenancePolicy(
        sources,
        constraints,
        data.get("metadata_max_age_hours"),
        data.get("assessment_max_age_hours"),
        data.get("allow_refresh", False),
    )


def parse_profile(document: dict, *, preview_pdg: bool = False) -> ProjectProfile:
    """Validate the complete desired configuration before constructing typed inputs."""
    document = deepcopy(document)
    _validate(document, "profile")
    integrations = document.get("integrations", {})
    publishing = integrations.get("pdg", {}).get("publishing", False)
    authority = document.get("authority", {}).get("source", "none")
    if publishing or authority == "pdg":
        if not integrations.get("ci") or not any(
            c["id"] == "pdg-integration" for c in document["capabilities"]
        ):
            raise ProfileError("PDG settings require integrations.ci and pdg-integration")
        # Never let an older runtime silently ignore requested enforcement.
        if not preview_pdg:
            raise ProfileError("PDG settings are only supported in the in-memory preset preview")
    policy_data = document["policy"]
    maintenance_data = document.get("maintenance", {})
    _unique(document["capabilities"], "capabilities")
    _unique(document.get("packs", []), "packs")
    for pin in document.get("packs", []):
        try:
            Version(pin["version"])
        except InvalidVersion as exc:
            raise ProfileError(f"Invalid pack version: {pin['version']}") from exc
    for name in ("required_checks", "workflows", "transitions"):
        _unique(policy_data.get(name, []), f"policy/{name}")
    for transition in policy_data.get("transitions", []):
        _unique(transition.get("exceptions", []), f"transition/{transition['id']}/exceptions")
    _unique(maintenance_data.get("sources", []), "maintenance/sources")
    _unique(maintenance_data.get("constraints", []), "maintenance/constraints", "component")

    source = _source(document["source"])
    policy_source = _source(policy_data["source"])
    reason = Reason("Explicit desired capability", source)
    policy_reason = Reason("Required by accepted project policy", policy_source)
    capabilities = tuple(
        CapabilityRequirement(
            c["id"], (reason,), tuple(c.get("requires", [])), tuple(c.get("conflicts", []))
        )
        for c in document["capabilities"]
    )
    policy = AcceptedPolicy(
        policy_source,
        tuple(
            CheckRequirement(c["id"], (policy_reason,), c.get("capability_id"))
            for c in policy_data.get("required_checks", [])
        ),
        tuple(_contract(c) for c in policy_data.get("contracts", [])),
        tuple(_transition(t) for t in policy_data.get("transitions", [])),
    )
    context = document["repository"]
    digest = content_digest(canonical_json(document).encode("utf-8"))
    repository = RepositoryInput(
        context["id"],
        capabilities=capabilities,
        integrations=Integrations(
            integrations.get("agent"),
            context.get("project_type"),
            integrations.get("ci"),
            context.get("stack"),
        ),
        policy=policy,
        provenance=(Provenance(source, digest, {"kind": "profile", "schema_version": 1}),),
    )
    workflows = tuple(
        WorkflowRule(
            w["id"],
            _source(w["source"]),
            tuple(w["when"]),
            tuple(w.get("required_capabilities", [])),
            tuple(w.get("additional_checks", [])),
        )
        for w in policy_data.get("workflows", [])
    )
    requirements = tuple(
        (c["id"], tuple(c.get("requires_context", []))) for c in document["capabilities"]
    )
    return ProjectProfile(
        repository,
        workflows,
        _maintenance(maintenance_data),
        tuple(policy_data.get("required_capabilities", [])),
        requirements,
        document,
    )


def load_profile(path: Path, *, preview_pdg: bool = False) -> ProjectProfile:
    return parse_profile(_read_document(path), preview_pdg=preview_pdg)


@dataclass(frozen=True)
class ProfileResolution:
    profile: ProjectProfile
    plan: InstallationPlan
    unknowns: tuple[str, ...]
    govkit_version: str
    release_metadata_status: str = "not-queried"

    @property
    def profile_digest(self) -> str:
        return self.profile.digest

    @property
    def ready(self) -> bool:
        return self.plan.ready

    def to_json(self) -> str:
        return canonical_json(
            {
                "schema_version": 1,
                "kind": "profile-resolution",
                "govkit_version": self.govkit_version,
                "profile_digest": self.profile_digest,
                "profile": self.profile.document,
                "plan": json.loads(self.plan.to_json()),
                "unknowns": list(self.unknowns),
                "release_metadata_status": self.release_metadata_status,
            }
        )


def resolve_profile(
    profile: ProjectProfile,
    *,
    observations: tuple[Observation, ...] = (),
    proposals: tuple[ProposedDecision, ...] = (),
    overrides: dict[str, str | None] | None = None,
) -> ProfileResolution:
    """Resolve declared requirements; do not infer a framework or query releases."""
    profile = deepcopy(profile)
    integrations = profile.repository.integrations
    for key, value in (overrides or {}).items():
        if value is None:
            continue
        field = "project_type" if key == "type" else key
        if field not in ("agent", "project_type", "ci", "stack"):
            raise ProfileError(
                f"Explicit {key} is not supported with a profile; edit the level-free profile"
            )
        if value != getattr(integrations, field):
            raise ProfileError(
                f"Explicit {key}={value!r} conflicts with profile value {getattr(integrations, field)!r}; edit the profile to accept a change"
            )
    repository = replace(profile.repository, observations=observations, proposals=proposals)
    plan = resolve_repository(repository)
    decisions = list(plan.selections.unresolved)
    reason = Reason("Required by accepted profile", profile.repository.policy.source)

    def missing(code: str, affected: tuple[str, ...], message: str) -> None:
        digest = content_digest(canonical_json(affected).encode("utf-8"))
        decisions.append(UnresolvedDecision(f"{code}:{digest}", code, affected, message, (reason,)))

    for capability, fields in profile.context_requirements:
        for field in fields:
            if getattr(integrations, field) is None:
                missing(
                    "missing-context",
                    (capability, field),
                    f"{capability} requires an accepted {field}; unrelated unknowns may remain unset.",
                )
    selected = {c.id for c in plan.selections.capabilities}
    for capability in profile.required_capabilities:
        if capability not in selected:
            missing(
                "missing-required-capability",
                (capability,),
                f"Accepted policy requires {capability}; reconcile the desired capabilities.",
            )
    transitions = profile.repository.policy.transitions
    for index, transition in enumerate(transitions):
        for prior in transitions[:index]:
            common_scopes = set(transition.scope) & set(prior.scope)
            constraints = (transition.mode, transition.current, transition.target)
            prior_constraints = (prior.mode, prior.current, prior.target)
            if common_scopes and constraints != prior_constraints:
                missing(
                    "conflicting-transition",
                    (prior.id, transition.id, *sorted(common_scopes)),
                    "Conflicting transitions name the same scope; reconcile current/target rules before applying.",
                )
    plan = replace(plan, selections=replace(plan.selections, unresolved=tuple(decisions)))
    unknowns = tuple(
        key
        for key in ("agent", "ci", "project_type", "stack")
        if getattr(integrations, key) is None
    )
    return ProfileResolution(profile, plan, unknowns, version.GOVKIT_VERSION)


def load_resolution(path: Path, *, preview_pdg: bool = False) -> ProfileResolution:
    """Validate and replay a record; serialized output cannot waive policy."""
    data = _read_document(path)
    _validate(data, "resolution")
    observations = tuple(
        Observation(_source(o["source"]), o["summary"], tuple(o["scope"]), o["confidence"])
        for o in data["plan"]["observations"]
    )
    proposals = tuple(
        ProposedDecision(_source(p["source"]), p["question"], tuple(p["scope"]))
        for p in data["plan"]["proposals"]
    )
    replay = resolve_profile(
        parse_profile(data["profile"], preview_pdg=preview_pdg),
        observations=observations,
        proposals=proposals,
    )
    replay = replace(replay, govkit_version=data["govkit_version"])
    if replay.to_json() != canonical_json(data):
        raise ProfileError(
            "Resolution does not match its profile/context; regenerate from accepted inputs"
        )
    return replay
