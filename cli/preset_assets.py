# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Bind shared distribution assets to a profile at the catalog I/O boundary.

The pinned pack is self-contained. Replay never looks up a selector, an agent
manifest, a stack or CI templates in a newer distribution.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from . import paths
from .agent_layout import AGENT_LAYOUTS
from .native_skills import render_rule
from .pack_loading import PackError, contained_file, load_pack, safe_relative
from .pack_models import PackSnapshot
from .preset_bundle import DELIVERY, MODEL, preset_bundle, tree
from .profiles import ProjectProfile
from .rule_templating import expand_rule_template
from .schema_validation import canonical_json, parse_document
from .skill_context import _DEFAULT_PII_KEYWORDS, build_skill_context_from_facts, facts_from_profile
from .skill_templating import expand_pii_keywords

RENDERER = "preset-v1"
_PDG = "pdg-integration"


def _profile_guidance(data: bytes) -> bytes:
    """Bind bundled agent instructions to the same authority source as the CLI."""
    if b".govkit/marker.json" not in data:
        return data
    return (
        data.replace(b".govkit/marker.json", b".govkit/profile.yaml")
        .replace(b"or the file is missing or has no", b"or the verified profile has no")
        .replace(
            b"Read `authority.source`",
            b"Stop if `govkit pack verify --target .` fails. Read `authority.source`",
        )
        .replace(
            b"> **This applies only if",
            b"> Stop if `govkit pack verify --target .` fails.\n> **This applies only if",
        )
        .replace(
            b"`level`, `options.type`, and `options.ci`",
            b"`capabilities`, `repository.project_type`, and `integrations.ci`",
        )
        .replace(b"`type: ui-nextjs`", b"`repository.project_type: ui-nextjs`")
    )


class _Projection:
    """Build an ordinary manifest with explicit destinations and typed native skills."""

    def __init__(self, pack):
        self.root = pack.root
        self.manifest = parse_document(next(f.content for f in pack.files if f.kind == "manifest"))
        block = self.manifest["capability_pack"]
        del block["asset_set"]
        block["renderer"] = RENDERER
        self.resources = block["resources"] = []
        self.payload = {}

    def add(self, path, content, *, project=False):
        if path in self.payload:
            raise PackError(f"Duplicate preset resource {path}")
        entry = {"path": path, "kind": "reference"}
        if project:
            entry["install_to"] = path
        self.resources.append(entry)
        self.payload[path] = content

    def skill(self, root, src, name, kind):
        folder = f"skills/{name}"
        self.manifest.setdefault("skills", []).append(
            {"path": folder, "install_as": name, "project_types": [kind]}
        )
        for suffix, data in tree(root, src):
            self.payload[f"{folder}/{suffix}"] = (
                _profile_guidance(data) if suffix == "SKILL.md" else data
            )

    def compile(self):
        self.payload["manifest.yaml"] = (canonical_json(self.manifest) + "\n").encode()
        return load_pack(self.root, source_kind="bundled", _payload=self.payload)


def _delivery_assets(groups, context, target, layers, keywords):
    """Bind the selected distribution assets to the accepted profile."""
    agent, kind, ci = context.agent, context.project_type, context.ci
    if agent not in AGENT_LAYOUTS or ci not in ("github", "azure"):
        raise PackError("Preset resources require a supported agent and CI provider")
    selected = preset_bundle(agent).select(
        kind, ci, context.stack, model=MODEL in groups, target=target
    )
    for path, owner in selected.gates.items():
        if owner in groups:
            _template(groups[owner], path)
    for name, owner in selected.starters.items():
        if owner in groups:
            for suffix, data in tree(paths.REPO_ROOT / "features", name):
                groups[owner].add(f"features/{name}/{suffix}", data)
    for dest, (owner, content) in selected.files.items():
        if owner not in groups:
            continue
        if isinstance(content, tuple):
            groups[owner].skill(*content, kind)
        else:
            text = render_rule(_profile_guidance(content).decode("utf-8"), agent)
            text = expand_rule_template(text, layers)
            groups[owner].add("rules/" + dest, expand_pii_keywords(text, keywords).encode())
    if DELIVERY in groups:
        policy = "governance/approval_policy.yaml"
        groups[DELIVERY].add(
            policy, contained_file(paths.REPO_ROOT, policy).read_bytes(), project=True
        )


def template_bytes(path):
    """The exact CI template bytes distributed for pack-based installation."""
    data = contained_file(paths.REPO_ROOT, path).read_bytes()
    if path.endswith("/pdg-authority-gate.yml"):
        data = data.replace(b".govkit/marker.json", b".govkit/profile.yaml")
        data = data.replace(b"leaves `authority` absent", b"sets `authority.source` to `none`")
    return data


def _template(group, path):
    group.add(path, template_bytes(path), project=True)


def _optional_evaluator(pack):
    payload = {f.path: f.content for f in pack.files}
    payload["manifest.yaml"] = contained_file(pack.root, "manifest-1.1.0.yaml").read_bytes()
    return load_pack(pack.root, source_kind="bundled", _payload=payload)


def bind_catalog(
    profile: ProjectProfile,
    catalog: tuple[PackSnapshot, ...],
    *,
    target: Path | None = None,
    rule_context: dict | None = None,
) -> tuple[PackSnapshot, ...]:
    """Expand only selected bundled providers. Local packs cannot request bundle reads."""
    desired = {c.id for c in profile.repository.capabilities}
    groups = {p.id: _Projection(p) for p in catalog if p.asset_set and p.id in desired}
    context = profile.repository.integrations
    if groups.keys() - {_PDG}:
        if target is not None and rule_context is None:
            rule_context = build_skill_context_from_facts(target, facts_from_profile(profile))
        layers = rule_context["architecture"]["layers"] if rule_context else {}
        keywords = rule_context["pii"]["keyword_list"] if rule_context else _DEFAULT_PII_KEYWORDS
        _delivery_assets(groups, context, target, layers, keywords)
    doc = profile.document
    if _PDG in groups:
        if context.ci not in {"github", "azure"}:
            raise PackError("PDG templates require a supported CI provider")
        chosen = []
        if doc.get("integrations", {}).get("pdg", {}).get("publishing", False):
            chosen.extend(["baseline", "verification-run"])
        if doc.get("authority", {}).get("source") == "pdg":
            chosen.append("pdg-authority-gate")
        for name in chosen:
            _template(groups[_PDG], f"ci/{context.ci}/{name}.yml")

    pins = {p["id"]: p["version"] for p in doc.get("packs", [])}
    use_optional = pins.get("llm-evaluation", "1.1.0" if MODEL in groups else None) == "1.1.0"
    result = []
    for pack in catalog:
        if pack.asset_set and pack.id in groups:
            pack = groups[pack.id].compile()
        elif (
            DELIVERY in groups
            and pack.id == "gherkin-delivery"
            and pack.root == paths.EXTENSION_PACKS_DIR / pack.id
        ):
            # Pin the adapted instructions themselves, so a future renderer
            # cannot reinterpret an existing lock or a manual selection.
            payload = {
                f.path: _profile_guidance(f.content) if f.path.endswith("/SKILL.md") else f.content
                for f in pack.files
            }
            pack = load_pack(pack.root, source_kind="bundled", _payload=payload)
        elif (
            use_optional
            and pack.id == "llm-evaluation"
            and pack.root == paths.EXTENSION_PACKS_DIR / pack.id
        ):
            pack = _optional_evaluator(pack)
        result.append(pack)
    return tuple(result)


def rendered_rules(pack, agent):
    """Replay only the versioned, pinned rules in the selected native namespace."""
    from .headers import upsert_govkit_block

    if pack.asset_set:
        raise PackError(f"Cannot install an unbound asset set: {pack.id}")
    if not pack.renderer:
        return
    if pack.renderer != RENDERER:
        raise PackError(f"Unsupported asset renderer: {pack.renderer}")
    for item in pack.files:
        if not item.path.startswith("rules/"):
            continue
        if agent not in AGENT_LAYOUTS:
            raise PackError("Native rules require a supported agent")
        dest = safe_relative(item.path.removeprefix("rules/"))
        if (
            AGENT_LAYOUTS[agent].instruction_file == "AGENTS.md"
            and PurePosixPath(dest).name == "AGENTS.md"
        ):
            if any(part.startswith(".") for part in dest.split("/")):
                raise PackError(f"Invalid managed block destination: {dest}")
            yield dest, upsert_govkit_block(None, item.content.decode("utf-8")).encode()
        else:
            folder = AGENT_LAYOUTS[agent].rules_dir or ".agents/rules"
            if not dest.startswith(folder + "/") or not dest.endswith(".md"):
                raise PackError(f"Invalid rule destination: {dest}")
            yield dest, item.content
