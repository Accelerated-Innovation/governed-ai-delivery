#!/usr/bin/env python3
# Copyright 2026 Accelerated Innovation
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
"""Skill context — what skills read to adapt to the team's repo.

PR 5 shipped the writer. PR 6a adds the typed loader and wires apply /
stack apply / calibrate to all keep the file fresh. Skill consumers
(PR 6b/c) read via `load_skill_context(target) -> SkillContext`.

The file lives at .govkit/skill_context.yaml beside the profile or legacy marker.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import yaml

from .marker import TYPE_AREA

if TYPE_CHECKING:
    from .detect import RepoProfile
    from .profiles import ProjectProfile


# Architecture-signal → style id mapping. Order matters when multiple signals
# fire (a mixed repo); first match wins.
_STYLE_PRIORITY = ("dbt-shape", "hexagonal-shape", "clean-shape", "layered-shape")
_STYLE_NAME = {
    "hexagonal-shape": "hexagonal",
    "clean-shape": "clean",
    "layered-shape": "layered",
    "dbt-shape": "dbt-layered",
}

# Default layer-name hints per style. Skills read this to scope guidance to
# the right folders without hardcoding architecture vocabulary themselves.
#
# For data types (dbt-layered), the inbound/outbound/domain mapping is:
#   inbound  = source-shaped layer (staging — where data enters cleaned)
#   domain   = business-logic layer (intermediate — transformations live here)
#   outbound = serving layer        (marts — what downstream consumers read)
# Teams using medallion (bronze/silver/gold) edit `architecture.layers` in
# skill_context.yaml directly during calibrate.
_STYLE_LAYERS = {
    "hexagonal": {
        "inbound":  ["api/", "ports/inbound/"],
        "outbound": ["adapters/", "ports/outbound/"],
        # The domain is behaviour (services/) plus state (models/) — see
        # docs/backend/architecture/ARCH_CONTRACT.md section 2. There is
        # no `domain/` wrapper package.
        "domain":   ["services/", "models/"],
    },
    "clean": {
        "inbound":  ["Presentation/", "Api/"],
        "outbound": ["Infrastructure/"],
        "domain":   ["Application/", "Domain/"],
    },
    "layered": {
        "inbound":  ["Controllers/"],
        "outbound": ["Repositories/"],
        "domain":   ["Services/"],
    },
    "dbt-layered": {
        "inbound":  ["models/staging/", "staging/"],
        "outbound": ["models/marts/", "marts/"],
        "domain":   ["models/intermediate/", "intermediate/"],
    },
    "unknown": {"inbound": [], "outbound": [], "domain": []},
}

# CI option in marker → friendlier CI id used in skill_context.
_CI_NAME = {"github": "github-actions", "azure": "azure-pipelines"}

# Default PII keyword list — the single source the data rules and the
# dbt-gate's PII regex are seeded from. Teams tune it by editing
# pii.keyword_list in .govkit/skill_context.yaml; the edited list survives
# re-writes (see _pii_facts).
_DEFAULT_PII_KEYWORDS = ["email", "phone", "ssn", "dob", "birth", "address", "name"]


@dataclass(frozen=True)
class ServiceRef:
    """One service package in a multi-service repo.

    `root` is POSIX-relative to the target, so a consumer can join it onto
    a layer hint (`src/orders` + `services/`) without knowing the layout.
    """
    name: str
    root: str


@dataclass
class SkillContext:
    """Typed view of .govkit/skill_context.yaml for skill consumers (PR 6b/c).

    Flat field shape (rather than nested dicts) so skill code that reads it
    can stay short and obvious. `layers` and `extensions` keep their dict /
    list shape because consumers need to iterate them.
    """
    architecture_style: str
    source_root: str
    detected_signals: list[str]
    layers: dict[str, list[str]]
    stack_id: str | None
    stack_version: str | None
    language: str | None
    framework: str | None
    api_framework: str | None
    deployment: str | None
    orchestration: str | None
    unit_test: str | None
    bdd_test: str | None
    ci: str | None
    docs_area: str
    llm: bool
    pii_keywords: list[str] = field(default_factory=list)
    extensions: list[dict] = field(default_factory=list)
    # Empty for a single-service repo, so `if ctx.services:` reads as "is
    # this a multi-service repo".
    services: list[ServiceRef] = field(default_factory=list)


def _infer_architecture_style(profile) -> str:
    """Pick the dominant architecture style from detected signals.

    If multiple signals fire (which can happen in mixed repos), prefer in
    the order: hexagonal → clean → layered. Returns "unknown" when no
    signal is present so skills know to ask the team rather than guess.
    """
    signals = set(profile.detected_architecture_signals)
    for candidate in _STYLE_PRIORITY:
        if candidate in signals:
            return _STYLE_NAME[candidate]
    return "unknown"


def _extract_contract_paths(manifest: dict) -> list[str]:
    """Flatten every contract_sets[].paths[] string from an extension manifest."""
    paths: list[str] = []
    for cs in manifest.get("contract_sets") or []:
        if not isinstance(cs, dict):
            continue
        for p in cs.get("paths") or []:
            if isinstance(p, str):
                paths.append(p)
    return paths


def _extract_capabilities(manifest: dict) -> list[str]:
    """Collect capability tokens in declaration order, without duplicates.

    The manifest schema declares tokens under contract_sets[].capabilities.
    A top-level `capabilities` list is outside the schema but was the only
    location read before; it is still honored so such manifests keep working.
    """
    tokens: list[str] = []
    sources = [
        cs.get("capabilities") for cs in manifest.get("contract_sets") or [] if isinstance(cs, dict)
    ]
    sources.append(manifest.get("capabilities"))
    for source in sources:
        for token in source if isinstance(source, list) else []:
            if isinstance(token, str) and token not in tokens:
                tokens.append(token)
    return tokens


def _extension_facts(target: Path) -> list[dict]:
    """Project installed extensions into a flat list for skill consumers.

    Each entry carries id, version, capabilities and contract_paths (relative
    to the extension root), plus where it is installed: `source` (legacy or
    declarative), the repository-relative `root`, `status`, and the kinds of
    any conflicting copies. Declarative packs appear only when the pack lock
    verifies.
    """
    from .extension_inventory import installed_extensions
    from .extensions import discover_extensions

    inventory = installed_extensions(target)
    status = {(e.id, e.source): e.status for e in inventory.extensions}
    out: list[dict] = []
    for ext in discover_extensions(target):
        if ext.errors:
            # Skip ext with discovery errors — doctor's D013 surfaces those.
            continue
        manifest = ext.manifest or {}
        out.append({
            "id": ext.id,
            "version": ext.version,
            "capabilities": _extract_capabilities(manifest),
            "contract_paths": _extract_contract_paths(manifest),
            "source": "legacy",
            "root": ext.root.relative_to(target).as_posix(),
            "status": status.get((ext.id, "legacy"), "invalid"),
            "conflicts": inventory.conflicts_for(ext.id),
        })
    for entry in inventory.extensions:
        if entry.source != "declarative" or entry.status != "verified":
            continue
        prefix = entry.root + "/"
        out.append({
            "id": entry.id,
            "version": entry.version,
            "capabilities": list(dict.fromkeys(
                token for cs in entry.contract_sets for token in cs["capabilities"]
            )),
            "contract_paths": [
                path[len(prefix):] for cs in entry.contract_sets for path in cs["paths"]
            ],
            "source": "declarative",
            "root": entry.root,
            "status": entry.status,
            "conflicts": inventory.conflicts_for(entry.id),
        })
    return out


# Architecture fields govkit only *seeds*. A team may correct any of them
# when detection guesses wrong, and that correction has to survive the
# rewrite every apply / upgrade / stack apply / calibrate performs.
#
# `detected_signals` is deliberately absent: it is an observation of the
# repo, never a preference, so it always refreshes.
#
# `services` differs from the other three in one way that matters: govkit
# writes it only for a multi-service repo, so a live `services` with no
# record entry is a list the team added themselves. See _preserve_team_edits.
_TEAM_TUNABLE_ARCHITECTURE = ("style", "source_root", "layers", "services")

# Where govkit records what it derived, so a later run can tell a team's
# edit from a value it wrote itself. Leading underscore marks it as
# bookkeeping — `load_skill_context` does not expose it.
_PROVENANCE_KEY = "_govkit_generated"


def _read_existing_context(target: Path) -> dict:
    """Parse the installed skill_context.yaml, or `{}` when absent/unreadable."""
    path = target / ".govkit" / "skill_context.yaml"
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def _preserve_team_edits(existing: dict, architecture: dict) -> dict:
    """Overlay a team's architecture edits onto freshly derived values.

    Provenance, not "non-empty wins": govkit records what it derived under
    `_govkit_generated`, so a field differing from that record was edited by
    hand and is kept, while a field still matching it refreshes normally.
    That distinction is what lets an untouched install pick up new hints
    when the repo is restructured or a stack is swapped, instead of freezing
    whatever was written first.

    Files from before this record existed have nothing to compare against,
    so they rewrite as they always did — the edit is lost once, then
    protected from the next run onward.

    A record that exists but does not mention a key is a third case, and it
    reads the same way: govkit did not write that key, so a live value for
    it came from somewhere else and is kept. `services` needs this — govkit
    emits it only for a multi-service repo, so a team listing services in a
    repo govkit reads as single-service has no record entry to differ from.
    Without it their list would be dropped on the next write.

    `layers` describes `style`, so the two are kept coherent: a team that
    corrects only the style gets hints reseeded from the style they chose.
    Without that, the file would claim one architecture while scoping rules
    to another's folders — and since `rule_templating` expands these hints
    into the concrete globs on every backend rule, the rules would target
    packages the repo does not have.
    """
    recorded = existing.get(_PROVENANCE_KEY)
    live = existing.get("architecture")
    if not isinstance(recorded, dict) or not isinstance(live, dict):
        return architecture

    preserved: set[str] = set()
    for key in _TEAM_TUNABLE_ARCHITECTURE:
        if key not in live:
            continue
        if key not in recorded or live[key] != recorded[key]:
            architecture[key] = live[key]
            preserved.add(key)

    # Only fills in for hints the team left alone — layers they chose
    # deliberately are already preserved above and must win.
    if "style" in preserved and "layers" not in preserved:
        architecture["layers"] = deepcopy(
            _STYLE_LAYERS.get(architecture.get("style"), _STYLE_LAYERS["unknown"]),
        )
    return architecture


def _pii_facts(target: Path) -> dict:
    """Seed the tunable PII keyword list, preserving a team's edited list.

    write_skill_context regenerates the file on every apply/upgrade/stack
    apply; a non-empty keyword_list the team tuned must survive that, so the
    existing value wins over the default seed.
    """
    path = target / ".govkit" / "skill_context.yaml"
    if path.is_file():
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, yaml.YAMLError):
            data = None
        if isinstance(data, dict) and isinstance(data.get("pii"), dict):
            keywords = data["pii"].get("keyword_list")
            if isinstance(keywords, list):
                cleaned = [k for k in keywords if isinstance(k, str) and k]
                if cleaned:
                    return {"keyword_list": cleaned}
    return {"keyword_list": list(_DEFAULT_PII_KEYWORDS)}


@dataclass(frozen=True)
class ContextFacts:
    """What the skill context takes from the project's configuration.

    Two adapters fill it (ADR 0050): `facts_from_marker` for a level install
    and `facts_from_profile` for a project set up with `govkit profile`.
    Everything else in the file is read from the target: detection, the
    team's kept edits, the PII keywords and the installed extensions.
    """

    project_type: str | None
    ci: str | None
    stack_id: str | None
    stack_version: str | None
    stack_display_name: str | None
    llm: bool
    authority: dict = field(default_factory=lambda: {"source": "none"})


def facts_from_marker(marker: dict) -> ContextFacts:
    """The facts a level install's marker records."""
    options = marker.get("options") or {}
    stack = marker.get("stack") or {}
    return ContextFacts(
        project_type=options.get("type"),
        ci=options.get("ci"),
        stack_id=stack.get("id"),
        stack_version=stack.get("version"),
        stack_display_name=stack.get("display_name"),
        llm=marker.get("level") == "5",
        authority=_authority_facts(marker),
    )


def facts_from_profile(profile: ProjectProfile) -> ContextFacts:
    """The facts an accepted profile states.

    The stack's version and display name are the bundled overlay's, when
    GovKit bundles that stack; another stack is recorded by identifier only.
    LLM checks follow the selected capability. Only explicit authority
    enables enforcement. Publishing never implies authority.
    """
    integrations = profile.repository.integrations
    version = display_name = None
    if integrations.stack:
        from .overlay import load_overlay

        overlay = load_overlay(integrations.stack)
        if overlay is not None:
            version, display_name = overlay.version, overlay.display_name
    selected = {c.get("id") for c in profile.document.get("capabilities", [])}
    return ContextFacts(
        project_type=integrations.project_type,
        ci=integrations.ci,
        stack_id=integrations.stack,
        stack_version=version,
        stack_display_name=display_name,
        llm="llm-evaluation" in selected,
        authority={"source": profile.document.get("authority", {}).get("source", "none")},
    )


def _stack_facts(given: ContextFacts) -> dict:
    """Merge the stack's metadata with the overlay's skill_context block.

    The facts say which overlay is active; the overlay's own
    skill_context (cli/stacks/<id>/overlay.yaml) supplies the language,
    framework, and test-framework facts skills need.
    """
    stack_id = given.stack_id
    facts: dict = {
        "id": stack_id,
        "version": given.stack_version,
        "display_name": given.stack_display_name,
    }
    if stack_id:
        from .overlay import load_overlay
        overlay = load_overlay(stack_id)
        if overlay is not None:
            for k, v in (overlay.skill_context or {}).items():
                facts.setdefault(k, v)
    return facts


# The two modes a project can be in. Anything else — a hand-edited marker, a
# value from a newer govkit — reads as `none`, because the safe default is
# the one that asks agents for nothing. Claiming a contract that is not
# there would have them refuse work nobody asked them to refuse.
_AUTHORITY_SOURCES = ("none", "pdg")


def _authority_facts(marker: dict) -> dict:
    """Whether this project's behavior is under a PDG contract.

    Derived from the marker rather than recorded separately: a second switch
    could disagree with the first, and a project would then enforce at merge
    while its agents planned as though nothing applied.

    The endpoint and the credential are deliberately not here. The marker
    schema refuses to hold them — an endpoint read from the repository,
    paired with a credential from the environment, is how a pull request
    collects the token — and this file is committed too, so it must not
    reintroduce what the source refused.
    """
    block = marker.get("authority")
    if not isinstance(block, dict):
        return {"source": "none"}
    source = block.get("source")
    if source not in _AUTHORITY_SOURCES:
        return {"source": "none"}
    facts = {"source": source}
    contract_version = block.get("contract_version")
    if isinstance(contract_version, int) and not isinstance(contract_version, bool):
        facts["contract_version"] = contract_version
    return facts


def authority_source(marker: dict) -> str:
    """The authority opt-in a marker records: `none` or `pdg`.

    D021 checks the derived copy against the verified project settings
    or the legacy marker. Publication does not imply authority.
    """
    return _authority_facts(marker)["source"]


def build_skill_context(target: Path, marker: dict, profile: RepoProfile | None = None) -> dict:
    """Build the skill-context dict that gets serialized to YAML.

    Reads the target tree (build_profile, discover_extensions) and the
    installed skill_context.yaml, so a team's hand-edits to the architecture
    block and the PII keyword list survive the rewrite.

    Callers that already built a `RepoProfile` for this target (cmd_apply
    builds one during stack-overlay selection) can pass it in to skip a
    second walk of the target tree.
    """
    return build_skill_context_from_facts(target, facts_from_marker(marker), profile=profile)


def build_skill_context_from_facts(
    target: Path, facts: ContextFacts, profile: RepoProfile | None = None
) -> dict:
    """The same dict, from facts either adapter filled (ADR 0050)."""
    from .detect import build_profile

    if profile is None:
        profile = build_profile(target)

    style = _infer_architecture_style(profile)
    derived = {
        "style": style,
        # The same answer codex rule placement already uses, rather than a
        # second notion of where the source lives. `""` means "no single
        # root" — layers at the target root, several sibling service
        # packages, or a layout govkit cannot read. It is not a directory.
        #
        # Read off the profile, never re-derived from `target`: cmd_apply
        # builds the profile before it writes anything, and codex's
        # path-scoped rules create a folder per layer. Re-deriving here
        # would describe govkit's own output instead of the team's repo.
        "source_root": profile.detected_source_root,
        # deepcopy, not a reference: handing out the module-level dict lets a
        # caller mutating the result corrupt _STYLE_LAYERS for every later
        # install in the process.
        "layers": deepcopy(_STYLE_LAYERS.get(style, _STYLE_LAYERS["unknown"])),
    }
    # Only for the case the flat fields cannot express. Absent — not an
    # empty list — for a single-service repo, so every file written before
    # #86 stays valid and `source_root: ""` with no `services` still reads
    # as "govkit could not tell" rather than "there are zero services".
    services = profile.detected_services
    if services:
        derived["services"] = [{"name": name, "root": root} for name, root in services]
    existing = _read_existing_context(target)
    # Independent copies. Sharing one object between the live block and the
    # provenance record makes yaml.safe_dump emit an anchor and an alias, so
    # on reload they are the same object again — a team's hand-edit would
    # rewrite the very record it is compared against, silently disabling
    # preservation.
    architecture = _preserve_team_edits(existing, deepcopy(derived))
    # Observation of the repo, not a preference — never preserved.
    architecture["detected_signals"] = list(profile.detected_architecture_signals)

    return {
        "architecture": architecture,
        "stack": _stack_facts(facts),
        "ci": _CI_NAME.get(facts.ci, facts.ci),
        # The docs tree this install's type reads (docs/<area>/architecture/).
        # Empty when the type is missing/unknown — skill templating then
        # leaves its tokens unexpanded and doctor flags them.
        "docs_area": TYPE_AREA.get(facts.project_type, ""),
        "llm": facts.llm,
        # A derived copy for skills. Authority checks read the source settings.
        "authority": facts.authority,
        "pii": _pii_facts(target),
        "extensions": _extension_facts(target),
        # What govkit derived this run, regardless of what the live fields
        # hold. Comparing the two is how the next write tells a team's edit
        # from a value govkit wrote itself.
        _PROVENANCE_KEY: derived,
    }


def write_skill_context(target: Path, marker: dict, profile: RepoProfile | None = None) -> Path:
    """Write .govkit/skill_context.yaml under target.

    Returns the path written. The .govkit directory must already exist (it
    is created by write_govkit_marker before any skill_context write).

    Optional `profile` is forwarded to `build_skill_context` so cmd_apply
    can avoid a second filesystem walk per install.
    """
    return _write(target, build_skill_context(target, marker, profile=profile))


def write_skill_context_from_profile(target: Path, accepted: ProjectProfile) -> Path:
    """Refresh context and its installation record without rendering agent files."""
    from .installation import Installation
    from .pack_store import PackOperation, _existing, write_operations
    from .profiles import load_profile

    path = ".govkit/skill_context.yaml"
    before = _existing(target, path)
    data = build_skill_context_from_facts(target, facts_from_profile(accepted))
    content = yaml.safe_dump(data, sort_keys=False, default_flow_style=False).encode()
    action = "create" if before is None else "preserve" if before == content else "update"

    def recheck():
        if load_profile(target / ".govkit/profile.yaml") != accepted:
            raise ValueError("Profile changed during calibration")

    write_operations(
        target,
        [PackOperation(path, action, before, content, "govkit")],
        recheck=recheck,
        tracking=Installation(accepted),
    )
    return target / path


def _write(target: Path, data: dict) -> Path:
    out_path = target / ".govkit" / "skill_context.yaml"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        yaml.safe_dump(data, sort_keys=False, default_flow_style=False),
        encoding="utf-8",
    )
    return out_path


def _safe_dict(value: object) -> dict:
    """Return value if it's a dict, else an empty dict. Used so a hand-edit
    that accidentally flattens `architecture:` or `stack:` to a scalar
    doesn't crash the loader on a downstream `.get(...)` call."""
    return value if isinstance(value, dict) else {}


def _safe_str_list(value: object) -> list[str]:
    """Coerce value to a list[str] without splatting a scalar string into
    characters. `list("hexagonal-shape")` would give `['h','e','x',...]` —
    almost never what the user meant. Scalars become empty lists; only
    iterables-of-strings are preserved."""
    if isinstance(value, list):
        return [v for v in value if isinstance(v, str)]
    return []


def _safe_layers(value: object) -> dict[str, list[str]]:
    """Normalize layers to dict[str, list[str]] so downstream consumers
    (rule_templating) can iterate hints without worrying about scalar
    values being splatted into characters.

    Fallback: the unknown-style skeleton (empty list per inbound/outbound/domain)
    so consumers always see the expected keys."""
    if not isinstance(value, dict):
        return dict(_STYLE_LAYERS["unknown"])
    normalized: dict[str, list[str]] = {}
    for key, hints in value.items():
        if not isinstance(key, str):
            continue
        if isinstance(hints, list):
            normalized[key] = [h for h in hints if isinstance(h, str)]
        elif isinstance(hints, str):
            # `inbound: api/` (forgot the list dashes) → `["api/"]`.
            normalized[key] = [hints]
        else:
            normalized[key] = []
    return normalized


def _safe_services(value: object) -> list[ServiceRef]:
    """Normalize `architecture.services` to a list of ServiceRef.

    Every hand-edit that is not a list of two-string mappings degrades to
    fewer services rather than raising: `services: orders` would splat into
    characters under `list()`, a mapping iterates its keys, and an entry
    missing `root` is a reference a consumer cannot act on. Half an entry is
    worse than none — a skill would scope work to a service with no path.
    """
    if not isinstance(value, list):
        return []
    refs: list[ServiceRef] = []
    for entry in value:
        if not isinstance(entry, dict):
            continue
        name, root = entry.get("name"), entry.get("root")
        if isinstance(name, str) and name and isinstance(root, str) and root:
            refs.append(ServiceRef(name=name, root=root))
    return refs


def load_skill_context(target: Path) -> SkillContext | None:
    """Read .govkit/skill_context.yaml and return a typed SkillContext.

    Returns None when the file is missing or unparseable so skills can
    degrade gracefully at agent runtime (no exceptions propagating into
    user-facing skill output).

    Hand-edits that flatten `architecture:` / `stack:` / `layers:` to a
    scalar or wrong-typed value are absorbed silently — the loader returns
    a SkillContext with safe defaults rather than crashing _post_install_finalize.
    """
    path = target / ".govkit" / "skill_context.yaml"
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8")
        data = yaml.safe_load(text)
    except (OSError, UnicodeDecodeError, yaml.YAMLError):
        return None
    if not isinstance(data, dict):
        return None

    arch = _safe_dict(data.get("architecture"))
    stack = _safe_dict(data.get("stack"))
    extensions = data.get("extensions")
    return SkillContext(
        architecture_style=arch.get("style", "unknown") if isinstance(arch.get("style"), str) else "unknown",
        # Absent or malformed reads as "govkit cannot tell", the same thing
        # the derivation's `""` means. Defaulting to a directory would have
        # the loader invent a source root for a file that never named one.
        source_root=arch.get("source_root") if isinstance(arch.get("source_root"), str) else "",
        detected_signals=_safe_str_list(arch.get("detected_signals")),
        layers=_safe_layers(arch.get("layers")),
        stack_id=stack.get("id") if isinstance(stack.get("id"), str) else None,
        stack_version=stack.get("version") if isinstance(stack.get("version"), str) else None,
        language=stack.get("language") if isinstance(stack.get("language"), str) else None,
        framework=stack.get("framework") if isinstance(stack.get("framework"), str) else None,
        api_framework=stack.get("api_framework") if isinstance(stack.get("api_framework"), str) else None,
        deployment=stack.get("deployment") if isinstance(stack.get("deployment"), str) else None,
        orchestration=stack.get("orchestration") if isinstance(stack.get("orchestration"), str) else None,
        unit_test=stack.get("unit_test") if isinstance(stack.get("unit_test"), str) else None,
        bdd_test=stack.get("bdd_test") if isinstance(stack.get("bdd_test"), str) else None,
        ci=data.get("ci") if isinstance(data.get("ci"), str) else None,
        docs_area=data.get("docs_area") if isinstance(data.get("docs_area"), str) else "",
        llm=bool(data.get("llm")),
        pii_keywords=_safe_str_list(_safe_dict(data.get("pii")).get("keyword_list")),
        extensions=[e for e in extensions if isinstance(e, dict)] if isinstance(extensions, list) else [],
        services=_safe_services(arch.get("services")),
    )
