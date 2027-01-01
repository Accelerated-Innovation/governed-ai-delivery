"""
Schema validation for agents/*/manifest.json files.

Originally added in Increment 1 of the L3/L4 maturity-model swap (plan §6.3).

These tests catch manifest/schema drift that previously slipped through:
the v0.6.x schema set additionalProperties: false on variant_config but
omitted the `governed` key, while every live manifest used `governed`.

The v0.7.0 schema:
  - Adds `governed` to variant_config and level_override (fixes the drift).
  - Replaces the transitional `level_3` property with `level_4`.
  - Adds an optional `mode` field on level_override ("merge" | "replace").

The transitional `level_3` key was removed in Increment 11; the schema now
rejects manifests that use it (locked in by test_schema_rejects_level_3).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cli.agent_layout import legacy_layouts

jsonschema = pytest.importorskip("jsonschema")
from jsonschema import Draft202012Validator  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = REPO_ROOT / "governance" / "schemas" / "agent-manifest.schema.json"
AGENTS_DIR = REPO_ROOT / "agents"


def _load_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def _load_manifest(agent: str) -> dict:
    return json.loads((AGENTS_DIR / agent / "manifest.json").read_text(encoding="utf-8"))


def _all_agents() -> list[str]:
    return sorted(
        d.name for d in AGENTS_DIR.iterdir()
        if d.is_dir() and (d / "manifest.json").exists()
    )


# ---------------------------------------------------------------------------
# Schema is itself a valid JSON Schema
# ---------------------------------------------------------------------------


def test_schema_is_a_valid_json_schema():
    """The manifest schema must itself conform to the meta-schema."""
    schema = _load_schema()
    Draft202012Validator.check_schema(schema)


# ---------------------------------------------------------------------------
# Every live agent manifest validates against the schema
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("agent", _all_agents())
def test_live_manifest_validates(agent: str):
    """Every agents/<agent>/manifest.json must validate against the v0.7.0 schema."""
    schema = _load_schema()
    manifest = _load_manifest(agent)
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(manifest), key=lambda e: e.path)
    assert not errors, (
        f"{agent}/manifest.json failed schema validation:\n"
        + "\n".join(f"  - at {list(e.absolute_path)}: {e.message}" for e in errors)
    )


# ---------------------------------------------------------------------------
# Structural assertions on the schema itself
# ---------------------------------------------------------------------------


class TestSchemaShape:
    """Lock in the v0.7.0 schema surface so accidental edits are caught."""

    def test_variant_config_allows_governed(self):
        schema = _load_schema()
        props = schema["$defs"]["variant_config"]["properties"]
        assert "governed" in props, (
            "variant_config must allow `governed` (was missing in v0.6.x — schema/manifest drift bug)"
        )

    def test_level_override_allows_governed(self):
        schema = _load_schema()
        props = schema["$defs"]["level_override"]["properties"]
        assert "governed" in props, "level_override must allow `governed`"

    def test_variant_config_has_level_4(self):
        schema = _load_schema()
        props = schema["$defs"]["variant_config"]["properties"]
        assert "level_4" in props, "v0.7.0 schema must define level_4 for the Spec-Driven Add-On"

    def test_schema_no_longer_allows_level_3(self):
        # Increment 11 cleanup: the transitional level_3 key is gone.
        schema = _load_schema()
        props = schema["$defs"]["variant_config"]["properties"]
        assert "level_3" not in props, (
            "level_3 must be removed from the schema in v0.7.0+ "
            "(L3 is now the default top-level base; no override key is used)"
        )

    def test_variant_config_has_level_5(self):
        schema = _load_schema()
        props = schema["$defs"]["variant_config"]["properties"]
        assert "level_5" in props

    def test_level_override_has_optional_mode(self):
        schema = _load_schema()
        props = schema["$defs"]["level_override"]["properties"]
        assert "mode" in props, "level_override must accept an optional `mode` field"
        required = schema["$defs"]["level_override"].get("required", [])
        assert "mode" not in required, "`mode` must be optional"
        assert set(props["mode"]["enum"]) == {"merge", "replace"}


# ---------------------------------------------------------------------------
# Negative tests — schema rejects what it should reject
# ---------------------------------------------------------------------------


class TestSchemaRejects:
    """Confirm the schema still enforces guardrails after the v0.7.0 changes."""

    def test_rejects_unknown_top_level_key(self):
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "variants": {},
            "rogue_top_level": True,  # additionalProperties: false should reject this
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert errors, "Unknown top-level keys must be rejected"

    def test_rejects_unknown_variant_config_key(self):
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "variants": {
                "type": {
                    "api": {
                        "files": [],
                        "rogue_field": True,  # not allowed
                    }
                }
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert errors, "Unknown variant_config keys must be rejected"

    def test_rejects_invalid_mode_value(self):
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "variants": {
                "type": {
                    "api": {
                        "level_4": {"mode": "additive"}  # only "merge" or "replace" allowed
                    }
                }
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert errors, "Invalid `mode` enum values must be rejected"

    def test_rejects_file_entry_missing_dest(self):
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "variants": {
                "type": {
                    "api": {
                        "files": [{"src": "only-src.md"}]  # missing dest
                    }
                }
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert errors, "file_entry must require both src and dest"

    def test_rejects_level_3_property(self):
        # Increment 11 cleanup: a manifest carrying a legacy `level_3` block
        # must fail schema validation under v0.7.0.
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "variants": {
                "type": {
                    "api": {
                        "level_3": {"files": []}  # legacy v0.6 key — no longer allowed
                    }
                }
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert errors, "Manifest with level_3 block must be rejected post-v0.7.0"

    def test_rejects_options_ui(self):
        # v0.8 project-shape refactor: the legacy `ui` option dimension was
        # removed. The schema must reject manifests that still declare it.
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "options": {
                "type": {"prompt": "Type?", "choices": ["api"]},
                "ui": {"prompt": "UI?", "choices": ["none", "react", "angular"]},
            },
            "variants": {"type": {"api": {"files": []}}},
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert errors, "Manifest with options.ui must be rejected after v0.8 shape refactor"
        assert any("ui" in str(e.message) or "propertyNames" in e.message for e in errors), (
            f"At least one error must reference the rejected `ui` key; got: {[e.message for e in errors]}"
        )

    def test_rejects_variants_ui(self):
        # Same v0.8 cleanup at the variants layer.
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "variants": {
                "type": {"api": {"files": []}},
                "ui": {"react": {"files": []}},
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert errors, "Manifest with variants.ui must be rejected after v0.8 shape refactor"


# ---------------------------------------------------------------------------
# Positive: example manifests showing the new shapes
# ---------------------------------------------------------------------------


class TestSchemaAcceptsNewShapes:
    """Confirm the v0.7.0 additions are accepted, not just permitted by accident."""

    def test_accepts_level_4_with_explicit_merge_mode(self):
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "variants": {
                "type": {
                    "api": {
                        "files": [{"src": "base.md", "dest": "BASE.md"}],
                        "governed": ["docs/architecture/"],
                        "level_4": {
                            "mode": "merge",
                            "files": [{"src": "addon.md", "dest": "ADDON.md"}],
                            "shared": ["features/starter_backend/"],
                            "governed": ["governance/backend/"]
                        }
                    }
                }
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert not errors, f"Should accept level_4 with mode=merge; got: {errors}"

    def test_accepts_level_5_with_explicit_replace_mode(self):
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "variants": {
                "type": {
                    "api": {
                        "files": [{"src": "base.md", "dest": "BASE.md"}],
                        "level_5": {
                            "mode": "replace",
                            "files": [{"src": "l5.md", "dest": "L5.md"}]
                        }
                    }
                }
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert not errors, f"Should accept level_5 with mode=replace; got: {errors}"

    def test_accepts_level_4_without_mode_field(self):
        # mode is optional — default semantics handled by the CLI, not the schema.
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "variants": {
                "type": {
                    "api": {
                        "level_4": {
                            "files": [{"src": "addon.md", "dest": "ADDON.md"}]
                        }
                    }
                }
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert not errors, f"mode must be optional on level_4; got: {errors}"

    def test_accepts_by_type_at_base_and_levels(self):
        # v0.8 by_type CI dispatch: schema must accept the by_type sub-block
        # in both base variant_config and level_override.
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "variants": {
                "ci": {
                    "github": {
                        "governed": ["common.yml"],
                        "by_type": {
                            "api":      {"governed": ["api.yml"]},
                            "ui-react": {"governed": ["ui.yml"]},
                        },
                        "level_4": {
                            "mode": "merge",
                            "governed": [],
                            "by_type": {
                                "api":      {"governed": ["api-l4.yml"]},
                                "ui-react": {"governed": ["ui-l4.yml"]},
                            },
                        },
                    }
                }
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert not errors, f"Schema must accept by_type sub-block; got: {errors}"

    def test_accepts_by_stack_inside_by_type_entries(self):
        # Data CI can dispatch first by type, then by stack, so stack-specific
        # gates stay scoped to data stacks.
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "options": {
                "type": {"prompt": "Type?", "choices": ["data"]},
                "ci": {"prompt": "CI?", "choices": ["github"]},
                "stack": {
                    "choices": ["python-dbt", "databricks-lakehouse"],
                    "default": "python-dbt",
                },
            },
            "variants": {
                "ci": {
                    "github": {
                        "governed": [],
                        "by_type": {
                            "data": {
                                "governed": ["ci/github/data-common-gate.yml"],
                                "by_stack": {
                                    "python-dbt": {"governed": ["ci/github/dbt-gate.yml"]},
                                    "databricks-lakehouse": {
                                        "governed": ["ci/github/databricks-gate.yml"],
                                    },
                                },
                            }
                        },
                        "level_4": {
                            "mode": "merge",
                            "by_type": {
                                "data": {
                                    "by_stack": {
                                        "python-dbt": {"governed": ["ci/github/dbt-gate.yml"]},
                                    }
                                }
                            },
                        },
                    }
                }
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert not errors, f"Schema must accept by_stack under by_type; got: {errors}"

    def test_rejects_unknown_key_in_by_type_entry(self):
        # by_type_entry has additionalProperties: false; rogue keys must error.
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "variants": {
                "ci": {
                    "github": {
                        "by_type": {
                            "api": {"governed": [], "rogue_field": True}
                        }
                    }
                }
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert errors, "Unknown keys inside by_type_entry must be rejected"

    def test_rejects_unknown_key_in_by_stack_entry(self):
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "variants": {
                "ci": {
                    "github": {
                        "by_type": {
                            "data": {
                                "by_stack": {
                                    "python-dbt": {
                                        "governed": [],
                                        "rogue_field": True,
                                    }
                                }
                            }
                        }
                    }
                }
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert errors, "Unknown keys inside by_stack_entry must be rejected"

    @pytest.mark.parametrize("ui_type", ["ui-react", "ui-angular", "ui-nextjs"])
    def test_accepts_new_ui_type_in_choices_and_variants(self, ui_type):
        # v0.8 introduces the flat ui-react / ui-angular type values. The
        # schema must accept them in type.choices and as variants.type keys.
        schema = _load_schema()
        manifest = {
            "agent": "x",
            "description": "y",
            "options": {
                "type": {"prompt": "Type?", "choices": ["api", "cli", "ui-react", "ui-angular", "ui-nextjs"]},
            },
            "variants": {
                "type": {
                    ui_type: {
                        "files": [{"src": f"claude-md/{ui_type}.md", "dest": "CLAUDE.md"}],
                    }
                }
            },
        }
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(manifest))
        assert not errors, f"Schema must accept --type {ui_type}; got: {errors}"


# ---------------------------------------------------------------------------
# Extension manifest schema (Increment 2)
# ---------------------------------------------------------------------------


# The generic extension-manifest schema is a framework asset shared by every
# extension; it lives under governance/schemas/ alongside the other schemas.
EXT_SCHEMA_PATH = REPO_ROOT / "governance" / "schemas" / "extension-manifest.schema.json"


def test_extension_manifest_schema_is_valid_json_schema():
    schema = json.loads(EXT_SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)


# ---------------------------------------------------------------------------
# Extension manifest schema — relates_to (Increment 3)
# ---------------------------------------------------------------------------


def _minimal_ext_manifest(**overrides) -> dict:
    base = {
        "id": "sample-ext",
        "name": "Sample",
        "version": "0.1.0",
        "extension_type": "architecture",
        "contract_sets": [
            {"id": "sample", "description": "x", "paths": ["docs/X.md"]}
        ],
    }
    base.update(overrides)
    return base


class TestSchemaRelatesTo:
    def _validate(self, manifest: dict) -> list:
        schema = json.loads(EXT_SCHEMA_PATH.read_text(encoding="utf-8"))
        return list(Draft202012Validator(schema).iter_errors(manifest))

    def test_schema_accepts_relates_to_with_extends(self):
        m = _minimal_ext_manifest()
        m["contract_sets"][0]["relates_to"] = {
            "extends": ["docs/backend/architecture/CORE.md"],
        }
        assert self._validate(m) == []

    def test_schema_accepts_relates_to_with_supersedes(self):
        m = _minimal_ext_manifest()
        m["contract_sets"][0]["relates_to"] = {
            "supersedes": ["docs/backend/architecture/CORE.md"],
        }
        assert self._validate(m) == []

    def test_schema_accepts_relates_to_with_both(self):
        m = _minimal_ext_manifest()
        m["contract_sets"][0]["relates_to"] = {
            "extends": ["docs/backend/architecture/A.md"],
            "supersedes": ["docs/backend/architecture/B.md"],
        }
        assert self._validate(m) == []

    def test_schema_accepts_omitted_relates_to(self):
        # relates_to is optional — existing manifests without it must still validate
        assert self._validate(_minimal_ext_manifest()) == []

    def test_schema_rejects_relates_to_as_string(self):
        m = _minimal_ext_manifest()
        m["contract_sets"][0]["relates_to"] = "not an object"
        assert self._validate(m) != []

    def test_schema_rejects_relates_to_extends_as_string(self):
        m = _minimal_ext_manifest()
        m["contract_sets"][0]["relates_to"] = {"extends": "should be array"}
        assert self._validate(m) != []


# ---------------------------------------------------------------------------
# Extension manifest schema — skills packs
# ---------------------------------------------------------------------------


class TestSchemaSkillsPack:
    def _validate(self, manifest: dict) -> list:
        schema = json.loads(EXT_SCHEMA_PATH.read_text(encoding="utf-8"))
        return list(Draft202012Validator(schema).iter_errors(manifest))

    def _skills_manifest(self, **overrides) -> dict:
        m = _minimal_ext_manifest(
            extension_type="skills",
            contract_sets=[],
            skills=[{"path": "skills/unit-testing", "install_as": "craft-unit-testing"}],
            origin={
                "upstream_url": "https://example.com/repo",
                "upstream_ref": "c" * 40,
                "license": "Apache-2.0",
            },
        )
        m.update(overrides)
        return m

    def test_schema_accepts_a_skills_pack(self):
        assert self._validate(self._skills_manifest()) == []

    def test_schema_accepts_extension_type_skills(self):
        assert self._validate(_minimal_ext_manifest(extension_type="skills")) == []

    def test_schema_rejects_traversal_install_as(self):
        m = self._skills_manifest()
        m["skills"][0]["install_as"] = "../evil"
        assert self._validate(m) != []

    def test_schema_rejects_skill_entry_missing_install_as(self):
        m = self._skills_manifest()
        del m["skills"][0]["install_as"]
        assert self._validate(m) != []

    def test_schema_rejects_origin_missing_ref(self):
        m = self._skills_manifest()
        del m["origin"]["upstream_ref"]
        assert self._validate(m) != []


# ---------------------------------------------------------------------------
# .govkit/marker.json schema (PR 1 / A11)
# ---------------------------------------------------------------------------


MARKER_SCHEMA_PATH = REPO_ROOT / "governance" / "schemas" / "govkit-marker.schema.json"


def _load_marker_schema() -> dict:
    return json.loads(MARKER_SCHEMA_PATH.read_text(encoding="utf-8"))


def test_marker_schema_is_a_valid_json_schema():
    """The marker schema must itself conform to the meta-schema."""
    Draft202012Validator.check_schema(_load_marker_schema())


class TestMarkerSchemaAcceptsFreshlyWrittenMarkers:
    """A marker written by write_govkit_marker() must validate against the
    shipped schema. Otherwise the schema and the writer have drifted."""

    def test_minimal_apply_marker_validates(self, tmp_path):
        from cli.marker import write_govkit_marker

        write_govkit_marker(tmp_path, "claude-code", "4", {"type": "api", "ci": "github", "level": "4"})
        marker = json.loads((tmp_path / ".govkit" / "marker.json").read_text(encoding="utf-8"))

        validator = Draft202012Validator(_load_marker_schema())
        errors = list(validator.iter_errors(marker))
        assert not errors, "freshly written marker failed schema validation: " + "; ".join(e.message for e in errors)

    def test_marker_with_populated_stack_validates(self, tmp_path):
        from cli.marker import write_govkit_marker

        stack = {
            "id": "dotnet-aspnet",
            "version": "0.10.0",
            "display_name": "C# 12 / .NET 8 / ASP.NET Core",
            "applied_at": "2026-05-27T15:00:00+00:00",
        }
        write_govkit_marker(
            tmp_path, "claude-code", "4",
            {"type": "api", "ci": "azure", "level": "4"},
            stack=stack,
        )
        marker = json.loads((tmp_path / ".govkit" / "marker.json").read_text(encoding="utf-8"))

        validator = Draft202012Validator(_load_marker_schema())
        errors = list(validator.iter_errors(marker))
        assert not errors, "; ".join(e.message for e in errors)

    def test_marker_with_assumptions_validates(self, tmp_path):
        from cli.marker import write_govkit_marker

        assumptions = [{
            "id": "architecture.style",
            "value": "hexagonal",
            "source": "default",
            "confidence": "low",
            "evidence": [],
            "files_affected": ["docs/backend/architecture/BOUNDARIES.md"],
            "review_required": True,
            "warning_message": "Hexagonal layout assumed; no ports/ or adapters/ folder detected.",
            "calibrated_at": None,
            "calibrated_against_overlay_version": None,
        }]
        write_govkit_marker(
            tmp_path, "claude-code", "4",
            {"type": "api", "ci": "github", "level": "4"},
            assumptions=assumptions,
        )
        marker = json.loads((tmp_path / ".govkit" / "marker.json").read_text(encoding="utf-8"))

        validator = Draft202012Validator(_load_marker_schema())
        errors = list(validator.iter_errors(marker))
        assert not errors, "; ".join(e.message for e in errors)


class TestMarkerSchemaRejectsInvalid:
    def _valid_marker(self) -> dict:
        return {
            "version": "0.10.0",
            "level": "4",
            "agent": "claude-code",
            "options": {"type": "api", "ci": "github"},
            "applied_at": "2026-05-27T15:00:00+00:00",
            "stack": None,
            "assumptions": [],
            "calibration": {"completed_at": None, "decisions": []},
        }

    def test_rejects_missing_agent(self):
        marker = self._valid_marker()
        del marker["agent"]
        errors = list(Draft202012Validator(_load_marker_schema()).iter_errors(marker))
        assert errors and any("agent" in e.message for e in errors)

    def test_rejects_unknown_level(self):
        marker = self._valid_marker()
        marker["level"] = "6"
        errors = list(Draft202012Validator(_load_marker_schema()).iter_errors(marker))
        assert errors

    def test_rejects_unknown_type(self):
        marker = self._valid_marker()
        marker["options"]["type"] = "fullstack"
        errors = list(Draft202012Validator(_load_marker_schema()).iter_errors(marker))
        assert errors

    def test_rejects_unknown_assumption_source(self):
        marker = self._valid_marker()
        marker["assumptions"] = [{
            "id": "stack.language", "value": "python",
            "source": "wishful-thinking",  # not in enum
            "confidence": "low", "evidence": [], "files_affected": [],
            "review_required": False,
        }]
        errors = list(Draft202012Validator(_load_marker_schema()).iter_errors(marker))
        assert errors

    def test_rejects_unknown_top_level_key(self):
        marker = self._valid_marker()
        marker["extra_field"] = "nope"
        errors = list(Draft202012Validator(_load_marker_schema()).iter_errors(marker))
        assert errors

    def test_accepts_marker_with_extension_sourced_assumption(self):
        """source='extension' is one of the new sources added per the
        Extensions Compatibility section."""
        marker = self._valid_marker()
        marker["assumptions"] = [{
            "id": "extension.skill-oriented-agent-architecture.agent-runtime",
            "value": "true",
            "source": "extension",
            "confidence": "high",
            "evidence": ["extensions/skill-oriented-agent-architecture/manifest.yaml"],
            "files_affected": [],
            "review_required": False,
            "warning_message": None,
            "calibrated_at": None,
            "calibrated_against_overlay_version": None,
        }]
        errors = list(Draft202012Validator(_load_marker_schema()).iter_errors(marker))
        assert not errors


# ---------------------------------------------------------------------------
# cli/stacks/<id>/overlay.yaml schema
# ---------------------------------------------------------------------------


STACK_OVERLAY_SCHEMA_PATH = REPO_ROOT / "governance" / "schemas" / "stack-overlay.schema.json"
STACKS_DIR = REPO_ROOT / "cli" / "stacks"


def _bundled_stack_ids() -> list[str]:
    return sorted(
        d.name for d in STACKS_DIR.iterdir()
        if d.is_dir() and (d / "overlay.yaml").is_file()
    )


def test_stack_overlay_schema_is_a_valid_json_schema():
    schema = json.loads(STACK_OVERLAY_SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize("ui_type", ["ui-react", "ui-angular", "ui-nextjs"])
def test_stack_overlay_schema_rejects_standalone_ui_types(ui_type):
    schema = json.loads(STACK_OVERLAY_SCHEMA_PATH.read_text(encoding="utf-8"))
    overlay = {
        "id": "invalid-ui-overlay",
        "version": "1.0.0",
        "display_name": "Invalid UI Overlay",
        "summary": "UI frameworks are standalone project types.",
        "supported_types": [ui_type],
        "docs": [{"src": "TECH_STACK.md", "dest": "docs/ui/TECH_STACK.md"}],
    }

    errors = list(Draft202012Validator(schema).iter_errors(overlay))
    assert errors
    assert any(list(error.absolute_path) == ["supported_types", 0] for error in errors)


@pytest.mark.parametrize("stack_id", _bundled_stack_ids())
def test_bundled_overlay_validates_against_schema(stack_id):
    """Every cli/stacks/<id>/overlay.yaml must validate against the shipped
    schema. Catches drift between an overlay author and the schema authors."""
    yaml_mod = pytest.importorskip("yaml")
    schema = json.loads(STACK_OVERLAY_SCHEMA_PATH.read_text(encoding="utf-8"))
    overlay_path = STACKS_DIR / stack_id / "overlay.yaml"
    overlay = yaml_mod.safe_load(overlay_path.read_text(encoding="utf-8"))

    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(overlay), key=lambda e: list(e.path))
    assert not errors, (
        f"{stack_id}/overlay.yaml failed schema validation:\n"
        + "\n".join(f"  - at {list(e.absolute_path)}: {e.message}" for e in errors)
    )


@pytest.mark.parametrize("stack_id", _bundled_stack_ids())
def test_overlay_has_yaml_language_server_modeline(stack_id):
    """The first line of every overlay.yaml must point VS Code's YAML
    extension at the right schema — otherwise it tries to validate against
    unrelated public schemas (e.g. the JSON Schema Overlay spec) and floods
    the Problems panel with false errors."""
    overlay_path = STACKS_DIR / stack_id / "overlay.yaml"
    first_line = overlay_path.read_text(encoding="utf-8").splitlines()[0]
    assert first_line.startswith("# yaml-language-server: $schema=")
    assert "stack-overlay.schema.json" in first_line


# ---------------------------------------------------------------------------
# Data eval_criteria schema (hardening plan Increment 7)
# ---------------------------------------------------------------------------

DATA_EVAL_SCHEMA_PATH = REPO_ROOT / "governance" / "data" / "schemas" / "eval_criteria.schema.json"
BACKEND_EVAL_SCHEMA_PATH = REPO_ROOT / "governance" / "backend" / "schemas" / "eval_criteria.schema.json"


class TestDataEvalCriteriaSchema:
    """Data eval criteria are checked by queries and CI outcomes, not
    evaluator tools — deliberately not the backend criterion shape."""

    def _schema(self) -> dict:
        return json.loads(DATA_EVAL_SCHEMA_PATH.read_text(encoding="utf-8"))

    def _valid_criterion(self) -> dict:
        return {
            "id": "pk-uniqueness",
            "description": "customer_id is unique",
            "measurement": "dbt schema test (unique)",
            "threshold": "zero rows with duplicate customer_id",
            "severity": "error",
        }

    def test_schema_is_valid_json_schema(self):
        Draft202012Validator.check_schema(self._schema())

    def test_data_starter_validates(self):
        import yaml

        instance = yaml.safe_load(
            (REPO_ROOT / "features" / "starter_data" / "eval_criteria.yaml")
            .read_text(encoding="utf-8"),
        )
        errors = list(Draft202012Validator(self._schema()).iter_errors(instance))
        assert not errors, "\n".join(e.message for e in errors)

    def test_backend_starter_still_validates_against_backend_schema(self):
        import yaml

        schema = json.loads(BACKEND_EVAL_SCHEMA_PATH.read_text(encoding="utf-8"))
        instance = yaml.safe_load(
            (REPO_ROOT / "features" / "starter_backend" / "eval_criteria.yaml")
            .read_text(encoding="utf-8"),
        )
        errors = list(Draft202012Validator(schema).iter_errors(instance))
        assert not errors, "\n".join(e.message for e in errors)

    def test_rejects_llm_mode(self):
        instance = {"version": 1, "mode": "llm", "criteria": [self._valid_criterion()]}
        assert list(Draft202012Validator(self._schema()).iter_errors(instance))

    def test_rejects_string_version(self):
        instance = {"version": "1", "mode": "deterministic", "criteria": [self._valid_criterion()]}
        assert list(Draft202012Validator(self._schema()).iter_errors(instance))

    def test_rejects_numeric_threshold(self):
        crit = self._valid_criterion()
        crit["threshold"] = 0.9
        instance = {"version": 1, "mode": "deterministic", "criteria": [crit]}
        assert list(Draft202012Validator(self._schema()).iter_errors(instance))

    def test_rejects_backend_criterion_shape(self):
        instance = {
            "version": 1, "mode": "deterministic",
            "criteria": [{
                "name": "output_structure", "eval_class": "structure_validator",
                "threshold": 0.9, "fail_on": "below_threshold",
            }],
        }
        assert list(Draft202012Validator(self._schema()).iter_errors(instance))

    def test_mode_none_requires_rationale(self):
        validator = Draft202012Validator(self._schema())
        assert list(validator.iter_errors({"version": 1, "mode": "none"}))
        assert not list(validator.iter_errors(
            {"version": 1, "mode": "none", "rationale": "no data outputs in this feature"},
        ))

    @pytest.mark.parametrize("agent", legacy_layouts())
    def test_data_variant_installs_schema_dir(self, agent):
        """The data L4 install must ship the schema so local validate goes
        from WARN to real instance validation."""
        manifest = _load_manifest(agent)
        governed = (
            manifest["variants"]["type"]["data"].get("level_4", {}).get("governed", [])
        )
        assert "governance/data/schemas/" in governed, agent


EXPERIMENT_SCHEMAS = (
    "governance/schemas/experiment-set.schema.json",
    "governance/schemas/preflight-outcome.schema.json",
)


def _governed_variants(manifest: dict):
    for project_type, levels in manifest["variants"]["type"].items():
        for level, variant in levels.items():
            if isinstance(variant, dict):
                yield f"{project_type}/{level}", variant.get("governed", [])


@pytest.mark.parametrize("agent", legacy_layouts())
def test_every_feature_variant_installs_experiment_schemas(agent):
    """Wherever a feature workflow is installed (the fix-record schema marks
    it), the experiment and preflight-outcome schemas ship beside it, so the
    consumer has the contracts its agents and reviewers are told to follow."""
    variants = list(_governed_variants(_load_manifest(agent)))
    feature_variants = [
        name for name, governed in variants
        if "governance/schemas/fix_record.schema.json" in governed
    ]
    assert len(feature_variants) >= 11, feature_variants
    missing = [
        f"{name}: {schema}"
        for name, governed in variants
        if "governance/schemas/fix_record.schema.json" in governed
        for schema in EXPERIMENT_SCHEMAS
        if schema not in governed
    ]
    assert not missing, missing
    for schema in EXPERIMENT_SCHEMAS:
        assert (REPO_ROOT / schema).is_file(), schema


class TestBackendEvalCriteriaMultiAgent:
    """`multi_agent: true` is the documented topology trigger read by
    `govkit validate` and both multi-agent CI gates. The quality gate
    validates every feature's eval_criteria.yaml against this schema, so the
    declaration must be schema-valid or following the documented route fails
    CI."""

    STARTER = REPO_ROOT / "features" / "starter_backend_l5" / "eval_criteria.yaml"

    def _validator(self) -> Draft202012Validator:
        schema = json.loads(BACKEND_EVAL_SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        return Draft202012Validator(schema)

    def _starter(self, *, uncomment_multi_agent: bool) -> dict:
        """Load the L5 starter, optionally enabling its commented multi-agent
        block exactly as its instructions say ("uncomment when ...")."""
        import yaml

        lines = self.STARTER.read_text(encoding="utf-8").splitlines()
        if uncomment_multi_agent:
            start = lines.index("# multi_agent: true")
            lines[start:] = [
                line[2:] if line.startswith("# ") else line.lstrip("#") for line in lines[start:]
            ]
        return yaml.safe_load("\n".join(lines))

    def _errors(self, instance: dict) -> list[str]:
        return [e.message for e in self._validator().iter_errors(instance)]

    def test_starter_validates_with_multi_agent_block_disabled(self):
        assert self._errors(self._starter(uncomment_multi_agent=False)) == []

    def test_starter_validates_with_documented_multi_agent_block_enabled(self):
        instance = self._starter(uncomment_multi_agent=True)
        assert instance["multi_agent"] is True
        assert "multi_agent_evaluation" in instance
        assert self._errors(instance) == []

    def test_completed_multi_agent_evaluation_validates(self):
        instance = self._starter(uncomment_multi_agent=True)
        instance["multi_agent_evaluation"] = {
            "topology_validated": True,
            "system_prompt_governed": True,
            "cross_agent_coherence": {"score": 4, "evidence": "eval run 12"},
            "orchestrator_routing_accuracy": {"score": 4.5, "evidence": "eval run 12"},
        }
        assert self._errors(instance) == []

    def test_multi_agent_false_without_evaluation_validates(self):
        instance = self._starter(uncomment_multi_agent=False)
        instance["multi_agent"] = False
        assert self._errors(instance) == []

    @pytest.mark.parametrize("value", ["true", "yes", 1, None])
    def test_rejects_non_boolean_multi_agent(self, value):
        instance = self._starter(uncomment_multi_agent=False)
        instance["multi_agent"] = value
        assert self._errors(instance)

    @pytest.mark.parametrize("flag", [None, False])
    def test_rejects_multi_agent_evaluation_without_multi_agent_true(self, flag):
        instance = self._starter(uncomment_multi_agent=True)
        if flag is None:
            del instance["multi_agent"]
        else:
            instance["multi_agent"] = flag
        assert self._errors(instance)

    @pytest.mark.parametrize("missing", ["topology_validated", "system_prompt_governed"])
    def test_rejects_multi_agent_evaluation_missing_required_flag(self, missing):
        instance = self._starter(uncomment_multi_agent=True)
        del instance["multi_agent_evaluation"][missing]
        assert self._errors(instance)

    def test_rejects_unknown_multi_agent_evaluation_key(self):
        instance = self._starter(uncomment_multi_agent=True)
        instance["multi_agent_evaluation"]["agent_count"] = 3
        assert self._errors(instance)

    @pytest.mark.parametrize(
        "entry",
        [
            {"score": 0, "evidence": ""},
            {"score": 6, "evidence": ""},
            {"score": "4", "evidence": ""},
            {"score": 4},
            {"score": 4, "evidence": "", "notes": "x"},
        ],
    )
    def test_rejects_malformed_score_entry(self, entry):
        instance = self._starter(uncomment_multi_agent=True)
        instance["multi_agent_evaluation"]["cross_agent_coherence"] = entry
        assert self._errors(instance)

    def test_still_rejects_unknown_top_level_keys(self):
        instance = self._starter(uncomment_multi_agent=True)
        instance["agent_skills_rung"] = 3
        assert self._errors(instance)


# ---------------------------------------------------------------------------
# Fix record schema (defect lane)
# ---------------------------------------------------------------------------

FIX_RECORD_SCHEMA_PATH = REPO_ROOT / "governance" / "schemas" / "fix_record.schema.json"


class TestFixRecordSchema:
    """The defect lane's single artifact. Area-agnostic, like
    evaluation_prediction.schema.json — a fix record has the same shape whether
    the repo is api, ui, or data, so it does not live under governance/<area>/."""

    def _schema(self) -> dict:
        return json.loads(FIX_RECORD_SCHEMA_PATH.read_text(encoding="utf-8"))

    def _valid_record(self) -> dict:
        return {
            "version": 1,
            "id": "task-filter-reset",
            "summary": "Task filter resets to All when navigating back from detail",
            "expectation": {
                "source": "features/ui_task_dashboard/acceptance.feature",
                "reference": "Scenario: Filter persists across navigation",
            },
            "failure": {
                "observed": "Filter state discarded on back-navigation",
                "reported_in": "issue #482",
            },
            "surface": {"paths": ["src/features/tasks/hooks/useTaskFilter.ts"]},
            "reproduction": {
                "test": "src/features/tasks/hooks/useTaskFilter.test.ts",
                "scenario": "restores persisted filter on remount",
            },
            "risk": {
                "architecture": False,
                "security_auth": False,
                "data_handling": False,
                "public_contract": False,
                "nfr": False,
                "cross_service": False,
            },
            "introduces_new_behavior": False,
        }

    def _errors(self, instance: dict) -> list:
        return list(Draft202012Validator(self._schema()).iter_errors(instance))

    def test_schema_is_valid_json_schema(self):
        Draft202012Validator.check_schema(self._schema())

    def test_valid_record_validates(self):
        errors = self._errors(self._valid_record())
        assert not errors, "\n".join(e.message for e in errors)

    def test_rejects_string_version(self):
        """House convention: version is an integer, never a string."""
        instance = self._valid_record() | {"version": "1"}
        assert self._errors(instance)

    def test_rejects_unknown_top_level_key(self):
        instance = self._valid_record() | {"lane": "fix"}
        assert self._errors(instance)

    def test_rejects_evaluation_prediction(self):
        """This lane deliberately carries no FIRST/Virtue prediction machinery —
        its self-attestation problem is a separate decision."""
        instance = self._valid_record() | {"evaluation_prediction": {"first": {}}}
        assert self._errors(instance)

    @pytest.mark.parametrize(
        "section", ["expectation", "failure", "surface", "reproduction", "risk"],
    )
    def test_every_section_is_required(self, section):
        instance = self._valid_record()
        del instance[section]
        assert self._errors(instance), f"{section} should be required"

    def test_expectation_requires_a_source(self):
        """Condition 1 is otherwise pure assertion — an unsourced claim that a
        fix restores established behavior is not reviewable."""
        instance = self._valid_record()
        del instance["expectation"]["source"]
        assert self._errors(instance)

    def test_reproduction_requires_a_test(self):
        """Condition 2: a fix without a regression test is not in this lane."""
        instance = self._valid_record()
        del instance["reproduction"]["test"]
        assert self._errors(instance)

    @pytest.mark.parametrize(
        "flag",
        ["architecture", "security_auth", "data_handling", "public_contract", "nfr", "cross_service"],
    )
    def test_every_risk_flag_is_required(self, flag):
        """Condition 4 is checked two ways against the diff, so a missing flag
        cannot be read as 'false'."""
        instance = self._valid_record()
        del instance["risk"][flag]
        assert self._errors(instance), f"risk.{flag} should be required"

    def test_surface_requires_at_least_one_path(self):
        instance = self._valid_record()
        instance["surface"]["paths"] = []
        assert self._errors(instance)

    def test_introduces_new_behavior_must_be_boolean(self):
        instance = self._valid_record() | {"introduces_new_behavior": "no"}
        assert self._errors(instance)


# ---------------------------------------------------------------------------
# Approval policy schema (ADR attestation)
# ---------------------------------------------------------------------------

APPROVAL_POLICY_SCHEMA_PATH = (
    REPO_ROOT / "governance" / "schemas" / "approval_policy.schema.json"
)


class TestApprovalPolicySchema:
    """The file that turns an authenticated review into an approval.

    `Accepted` on an ADR is meant to be a derived state — true because an
    authorised approver approved that decision at that commit. Nothing derives
    it unless something first says *which identities hold approval authority*,
    and AUTHORITY_AND_APPROVAL_CONTRACT.md is explicit that "a reviewer does not
    gain approval authority". So the Reviewer / Approver split has to live in
    the data, not only in the prose — hence a required `role` drawn from that
    contract's vocabulary.

    Area-agnostic like fix_record.schema.json: an ADR approval has the same
    shape whether the repo is api, ui, or data.
    """

    def _schema(self) -> dict:
        return json.loads(APPROVAL_POLICY_SCHEMA_PATH.read_text(encoding="utf-8"))

    def _valid_policy(self) -> dict:
        return {
            "version": 1,
            "approvers": [
                {"login": "octo-architect", "role": "approver"},
                {"login": "octo-security", "role": "reviewer"},
            ],
        }

    def _errors(self, instance: dict) -> list:
        return list(Draft202012Validator(self._schema()).iter_errors(instance))

    def test_schema_is_valid_json_schema(self):
        Draft202012Validator.check_schema(self._schema())

    def test_valid_policy_validates(self):
        errors = self._errors(self._valid_policy())
        assert not errors, "\n".join(e.message for e in errors)

    def test_rejects_string_version(self):
        """House convention: version is an integer, never a string."""
        assert self._errors(self._valid_policy() | {"version": "1"})

    def test_rejects_unknown_top_level_key(self):
        assert self._errors(self._valid_policy() | {"approved_by": "me"})

    def test_rejects_unknown_approver_key(self):
        instance = self._valid_policy()
        instance["approvers"][0]["email"] = "a@example.com"
        assert self._errors(instance)

    @pytest.mark.parametrize("field", ["version", "approvers"])
    def test_top_level_fields_are_required(self, field):
        instance = self._valid_policy()
        del instance[field]
        assert self._errors(instance), f"{field} should be required"

    @pytest.mark.parametrize("field", ["login", "role"])
    def test_every_approver_declares_a_login_and_a_role(self, field):
        """A login with no role is exactly the collapse the authority contract
        forbids — an identity in the file reads as authorised by being listed."""
        instance = self._valid_policy()
        del instance["approvers"][0][field]
        assert self._errors(instance), f"approvers[].{field} should be required"

    def test_rejects_a_role_outside_the_authority_contract_vocabulary(self):
        instance = self._valid_policy()
        instance["approvers"][0]["role"] = "owner"
        assert self._errors(instance)

    @pytest.mark.parametrize(
        "role",
        ["approver", "reviewer", "human-execution-owner", "accountable-principal"],
    )
    def test_accepts_every_role_the_authority_contract_names(self, role):
        instance = self._valid_policy()
        instance["approvers"][0]["role"] = role
        errors = self._errors(instance)
        assert not errors, "\n".join(e.message for e in errors)

    def test_rejects_an_empty_login(self):
        instance = self._valid_policy()
        instance["approvers"][0]["login"] = ""
        assert self._errors(instance)

    def test_accepts_an_empty_approver_list(self):
        """A policy naming nobody is well-formed but authorises nobody. The
        gate fails closed on it rather than the schema rejecting it, so the
        message a team sees names the real problem."""
        errors = self._errors(self._valid_policy() | {"approvers": []})
        assert not errors, "\n".join(e.message for e in errors)

    def test_scope_is_optional_and_constrains_which_adrs_a_login_may_approve(self):
        instance = self._valid_policy()
        instance["approvers"][0]["scope"] = ["docs/backend/architecture/ADR/"]
        errors = self._errors(instance)
        assert not errors, "\n".join(e.message for e in errors)
