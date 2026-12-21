# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Trusted template destinations, selected independently of the consumer's records."""

from __future__ import annotations

from . import paths
from .installation import _template_type
from .pack_loading import load_pack
from .preset_assets import template_bytes
from .schema_validation import content_digest

# Catalog v1. Keep each provider version explicit. A different resource, destination,
# version or bundled digest requires review before it can enter a cleanup plan.
_CI = {
    ("delivery-assurance", "1.0.0"): (
        "adr-approval-gate",
        "boundary-gate-dotnet",
        "boundary-gate-go",
        "boundary-gate-jvm",
        "boundary-gate-node",
        "boundary-gate-python",
        "data-common-gate",
        "databricks-gate",
        "dbt-gate",
        "eval-gate",
        "evidence-gate",
        "fix-lane-gate",
        "l3-quality-gate",
        "l3-ui-nextjs-quality-gate",
        "l3-ui-quality-gate",
        "quality-gate",
        "repo-scope-check",
        "ui-eval-gate",
        "ui-nextjs-eval-gate",
        "ui-nextjs-quality-gate",
        "ui-quality-gate",
    ),
    ("genai-operations", "1.0.0"): (
        "deepeval-gate",
        "guardrails-check",
        "multi-agent-gate",
        "promptfoo-gate",
    ),
    ("pdg-integration", "1.0.0"): ("baseline", "verification-run", "pdg-authority-gate"),
}


def template_catalog():
    """Use only assets shipped in the running distribution, including stack overlays."""
    pack = load_pack(paths.EXTENSION_PACKS_DIR / "architecture-contracts", source_kind="bundled")
    catalog = {}
    if (pack.id, pack.version) == ("architecture-contracts", "1.1.0"):
        for item in pack.files:
            if item.install_to and (kind := _template_type(pack, item.install_to)):
                catalog[(pack.id, pack.version, item.path)] = (
                    item.install_to,
                    kind,
                    content_digest(item.content),
                )
    for (provider, version), names in _CI.items():
        for ci in ("github", "azure"):
            for name in names:
                path = f"ci/{ci}/{name}.yml"
                catalog[(provider, version, path)] = (
                    path,
                    "ci",
                    content_digest(template_bytes(path)),
                )
    return catalog


def catalog_match(catalog, path, source):
    key = source["pack"], source["version"], source["resource"]
    return catalog.get(key) == (path, source["template"], source["digest"])


def retained_record(active, candidates, directories):
    """Project a minimal inactive record. No team content, active policy or operations."""
    return {
        "schema_version": 1,
        "kind": "retained-templates",
        "installation_id": active["installation_id"],
        "component": active["component"],
        "directories": sorted(directories),
        "files": {
            path: {
                key: entry[key]
                for key in (
                    "source",
                    "origin",
                    "observed_edit",
                    "installed_digest",
                    "installed_mode",
                )
            }
            for path, entry in candidates.items()
        },
    }
