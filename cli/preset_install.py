# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""One reviewable, offline operation for a preset."""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path

import yaml

from . import pack_store, skill_context, version
from .extension_inventory import installed_extensions
from .installation import Installation
from .pack_loading import PackError, bundled_catalog
from .pack_store import PackOperation, PackPreview, _destination, _existing
from .preset_selection import PresetPreview, preview_selection
from .profile_store import preview_materialization
from .profiles import parse_profile
from .project_settings import project_settings, stack_record
from .schema_validation import DocumentError, canonical_json, parse_document

_PROFILE = ".govkit/profile.yaml"
_CONTEXT = ".govkit/skill_context.yaml"
_REVIEW = "GOVKIT_SETUP_REVIEW.md"


@dataclass(frozen=True)
class SetupPreview:
    target: Path
    selection: PresetPreview
    packs: PackPreview
    operations: tuple[PackOperation, ...]
    directories: tuple[str, ...]
    refresh_digest: str | None = None
    change_digest: str | None = None

    @property
    def requires_review(self):
        return (
            self.selection.requires_review
            or bool(self.packs.notices)
            or any(op.action in {"protected", "left"} for op in self.operations)
        )

    @property
    def pending(self):
        return self.directories + tuple(
            op.path for op in self.operations if op.action not in pack_store._UNWRITTEN
        )

    def to_json(self):
        return canonical_json(
            {
                "kind": "preset-preview",
                "installation": self.packs.history,
                "preset": self.selection.revision,
                "starter_policy": self.selection.starter_policy,
                "profile": self.selection.profile.document,
                "required_checks": sorted(self.selection.required_checks),
                "advisory_checks": sorted(self.selection.advisory_checks),
                "requires_review": self.requires_review,
                "resolution": json.loads(self.packs.resolution.to_json()),
                "directories": list(self.directories),
                "operations": [op.summary() for op in self.operations],
                "notices": list(self.packs.notices),
            }
        )


def _generated(target, path, content):
    before = _existing(target, path)
    action = "create" if before is None else "current" if before == content else "left"
    return PackOperation(path, action, before, content, "govkit")


def _review(selection, paths, kept=()):
    profile = selection.profile
    ci = profile.repository.integrations.ci
    settings = profile.document
    publishing = settings["integrations"].get("pdg", {}).get("publishing", False)
    authority = settings.get("authority", {}).get("source") == "pdg"
    lines = [
        "# GovKit setup review",
        "",
        f"Preset {selection.revision}",
        "",
        selection.starter_policy,
        "",
        "## Feature checks",
        "",
        *[f"- {check}" for check in sorted(selection.required_checks)],
        *[f"- {check} (advisory)" for check in sorted(selection.advisory_checks)],
        "",
        f"## CI templates for {ci}",
        "",
        "These templates are inactive. Review the test commands and required gates before connecting CI.",
        "",
        *[f"- {path}" for path in paths if path.startswith("ci/") and path not in kept],
        "",
        "## Product Definition Graph",
        "",
        f"Reporting {'selected' if publishing else 'off'}. Authority {'selected' if authority else 'off'}.",
    ]
    if publishing or authority:
        lines.append("Set GOVKIT_GRAPH_REPOSITORY and GOVKIT_PDG_URL in your CI configuration.")
    if publishing:
        identity = (
            "GitHub job identity or a service client" if ci == "github" else "a service client"
        )
        lines.append(
            f"Configure {identity}. Confirm the default branch, test command and result paths. "
            "Push an accepted baseline/* tag manually before reporting verification runs."
        )
    if authority:
        lines.append(
            "Configure the read-only GOVKIT_PDG_TOKEN in trusted CI and require the protected "
            "PDG authority gate. Keep the trusted base definition and enforce authority."
        )
    if kept:
        lines += ["", "## Files preserved for review", "", *[f"- {p}" for p in kept]]
    lines += [
        "",
        "## Next steps",
        "",
        "Run govkit pack verify --target . to check installed resources. "
        "Review project settings and evidence separately before enabling delivery.",
        "",
    ]
    return "\n".join(lines).encode()


def _project_extensions(context, resolution):
    # The generated context is committed together with the lock. Verify the real
    # inventory before completing the operation, or roll the entire operation back.
    legacy = [e for e in context["extensions"] if e["source"] == "legacy"]
    context["extensions"] = legacy
    for pack in resolution.packs:
        if any(e["id"] == pack.id for e in legacy):
            raise PackError(f"Reconcile the existing legacy extension {pack.id} before setup")
        manifest = parse_document(next(f.content for f in pack.files if f.kind == "manifest"))
        context["extensions"].append(
            {
                "id": pack.id,
                "version": pack.version,
                "capabilities": skill_context._extract_capabilities(manifest),
                "contract_paths": skill_context._extract_contract_paths(manifest),
                "source": "declarative",
                "root": f".govkit/packs/{pack.id}/{pack.digest}",
                "status": "verified",
                "conflicts": [],
            }
        )


def _approve_additions(target, operations, profile, digest):
    """Allow only a reviewed extension of the exact verified profile."""
    prior = project_settings(target)
    if not prior.delivery or prior.profile.digest != digest:
        raise PackError("The accepted profile changed. Review the project again.")
    previous, updated = prior.profile.document, profile.document
    expected = prior.profile.document
    if any(item not in updated["capabilities"] for item in previous["capabilities"]):
        raise PackError("Cannot remove or replace approved capabilities")
    expected["capabilities"] = updated["capabilities"]
    if updated.get("authority") == {"source": "pdg"}:
        expected["authority"] = updated["authority"]
    if updated["integrations"].get("pdg") == {"publishing": True}:
        expected["integrations"]["pdg"] = {"publishing": True}
    if expected != updated:
        raise PackError("Review policy, integration or pin changes with govkit profile preview")
    if operations[0].before != yaml.safe_dump(previous, sort_keys=False).encode():
        raise PackError(
            "Review the hand-edited profile with govkit profile preview before changing it"
        )
    operations[0] = replace(operations[0], action="update")

    # Reconstruct the previous generated report from the accepted template
    # paths. A later edit to a CI file must not make an untouched report stale.
    selection = preview_selection(
        prior.profile,
        "genai@1" if "genai-operations" in prior.capabilities else "spec-driven@1",
        bundled_catalog(),
        tuple(prior.lock["required_checks"]),
        review=False,
    )
    return _review(selection, sorted(prior.lock.get("project_files", {})))


def preview_setup(
    target: Path,
    selection: PresetPreview,
    *,
    refresh_digest: str | None = None,
    change_digest: str | None = None,
) -> SetupPreview:
    """Compose the profile and pack previews without staging even a temporary profile."""
    target = target.absolute()
    if not selection.resolution.ready:
        reasons = " ".join(item.message for item in selection.resolution.decisions)
        raise PackError(f"Resolve the preset requirements before setup. {reasons}")
    if (
        _existing(target, ".govkit/marker.json") is not None
        or (target / ".govkit.legacy.bak").exists()
        or (target / ".govkit.legacy.bak").is_symlink()
    ):
        raise PackError("Review govkit migrate preview before applying a preset")
    features = target / "features"
    if features.is_symlink() or (features.exists() and not features.is_dir()):
        raise PackError("Expected features/ to be a directory inside the target")
    directories = () if features.exists() else ("features",)
    for path in (_CONTEXT, _REVIEW, ".govkit/pack-lock.json", ".govkit/packs/.check"):
        _destination(target, path)
    if not (target / _PROFILE).exists() and any(
        (target / path).exists() for path in (".govkit/pack-lock.json", ".govkit/resolution.json")
    ):
        raise PackError("Restore the missing accepted profile before setup")
    if (target / ".govkit/packs").exists() and not (target / ".govkit/pack-lock.json").exists():
        if any((target / ".govkit/packs").iterdir()):
            raise PackError("Recover the interrupted installation before creating another lock")
    profile = selection.profile
    metadata = preview_materialization(target / _PROFILE, target, candidate=profile)
    if not metadata.resolution.ready:
        raise PackError("Profile requires reconciliation")
    operations = [
        PackOperation(op.path, op.action, op.before, op.content, "profile")
        for op in metadata.operations
    ]
    previous_review = None
    if change_digest is not None:
        if refresh_digest is not None:
            raise PackError("Review a preset change separately from a pack refresh")
        previous_review = _approve_additions(target, operations, profile, change_digest)
    if refresh_digest is not None:
        prior = project_settings(target)
        if not prior.delivery or prior.profile.digest != refresh_digest:
            raise PackError("The installed profile changed. Review the project again.")
        expected = prior.profile.document
        if prior.facts.stack_id != profile.repository.integrations.stack:
            expected["repository"]["stack"] = profile.repository.integrations.stack
        if expected != profile.document:
            raise PackError("Refreshing packs cannot change other approved settings")
        if operations[0].action == "protected":
            operations[0] = _stack_update(operations[0], profile)
    context = skill_context.build_skill_context_from_facts(
        target, skill_context.facts_from_profile(profile)
    )
    packs = pack_store.preview_install(
        target / _PROFILE,
        target,
        bundled_catalog(),
        govkit_version=version.GOVKIT_VERSION,
        candidate=profile,
        rule_context=context,
    )
    if not packs.resolution.ready:
        raise PackError(f"Unresolved preset requirements: {packs.resolution.decisions}")
    if {p.id for p in packs.resolution.packs} != {p.id for p in selection.resolution.packs}:
        raise PackError("The selected pack providers changed. Review the preset again.")
    if packs.resolution.required_checks != selection.resolution.required_checks:
        raise PackError("The selected requirements changed. Review the preset again.")
    for op in packs.operations:
        # Presets refuse unsafe destinations even for editable project files.
        _destination(target, op.path)
    operations.extend(packs.operations[:-1])
    _project_extensions(context, packs.resolution)
    generated = _generated(target, _CONTEXT, yaml.safe_dump(context, sort_keys=False).encode())
    if (refresh_digest or change_digest) and generated.action == "left":
        existing = parse_document(generated.before)
        if not isinstance(existing, dict):
            raise PackError("Reconcile skill_context.yaml before refreshing")
        content = yaml.safe_dump({**existing, **context}, sort_keys=False).encode()
        generated = replace(
            generated,
            action="update" if content != generated.before else "current",
            content=content,
        )
    operations.append(generated)
    kept = [op.path for op in operations if op.action == "left"]
    review = _generated(target, _REVIEW, _review(selection, (op.path for op in operations), kept))
    if review.action == "left" and review.before == previous_review:
        review = replace(review, action="update")
    operations.append(review)
    operations.append(packs.operations[-1])  # Commit the lock last.
    if len({op.path for op in operations}) != len(operations):
        raise PackError("Multiple outputs target the same preset destination")
    return SetupPreview(
        target, selection, packs, tuple(operations), directories, refresh_digest, change_digest
    )


def apply_setup(preview: SetupPreview) -> None:
    """Apply an explicitly reviewed proposal. No prompting or implicit migration."""

    def recheck():
        if (
            preview_setup(
                preview.target,
                preview.selection,
                refresh_digest=preview.refresh_digest,
                change_digest=preview.change_digest,
            )
            != preview
        ):
            raise PackError("Stale setup preview. Review sources and destinations again.")

    def verify():
        if not pack_store.verify_lock(preview.target).ready:
            raise PackError("Preset resource verification failed")
        if not installed_extensions(preview.target).ready:
            raise PackError("Reconcile conflicting extension roots before setup")

    try:
        recheck()
        pack_store.write_operations(
            preview.target,
            preview.operations,
            recheck=recheck,
            directories=preview.directories,
            verify=verify,
            tracking=Installation(
                preview.selection.profile, preview.packs.resolution, expected=preview.packs.history
            ),
        )
    except (OSError, DocumentError) as exc:
        raise PackError(f"Setup failed. Review the target and preview again: {exc}") from exc


def _stack_update(operation, profile):
    """Replace just the approved scalar so profile comments and formatting survive."""
    text = operation.before.decode()
    document = yaml.compose(text, Loader=yaml.SafeLoader)
    repo = next(value for key, value in document.value if key.value == "repository")
    node = next((value for key, value in repo.value if key.value == "stack"), None)
    if not isinstance(node, yaml.ScalarNode):
        raise PackError("Review the missing repository.stack before changing stacks")
    updated = (
        text[: node.start_mark.index]
        + json.dumps(profile.repository.integrations.stack)
        + text[node.end_mark.index :]
    ).encode()
    if parse_profile(parse_document(updated)).digest != profile.digest:
        raise PackError("Cannot safely update repository.stack")
    return replace(operation, action="update", content=updated)


def refresh_delivery(target, settings, *, stack=None):
    """Refresh verified packs without reselecting a preset or dropping obligations."""
    from .calibrate import stale_decisions
    from .overlay import list_overlays

    profile = settings.profile
    if stack is not None:
        if not any(
            o.id == stack and settings.facts.project_type in o.supported_types
            for o in list_overlays()
        ):
            raise PackError(f"Choose a compatible stack for {settings.facts.project_type}")
        doc = profile.document
        doc["repository"]["stack"] = stack
        profile = parse_profile(doc)
    selection = preview_selection(
        profile,
        "genai@1" if "genai-operations" in settings.capabilities else "spec-driven@1",
        bundled_catalog(),
        tuple(settings.lock["required_checks"]),
        review=False,
    )
    preview = preview_setup(target, selection, refresh_digest=settings.profile.digest)
    facts = skill_context.facts_from_profile(profile)
    stale = stale_decisions(target, stack_record(facts))
    apply_setup(preview)
    print(f"Verified delivery packs for {facts.project_type} ({facts.stack_id or 'no stack'}).")
    for op in preview.operations:
        if op.action == "left":
            print(f"Preserved {op.path} for review.")
    if stale:
        print("Run govkit calibrate to review stale decisions — " + ", ".join(stale))
