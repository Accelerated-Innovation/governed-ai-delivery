"""Frozen pre-refactor selections, including order and installer attributes."""

import copy
import hashlib
import json
from pathlib import Path

import pytest

from cli.headers import block_body_is_edited, extract_block_body, upsert_govkit_block
from cli.manifest import load_manifest, resolve_variant_files
from tests import preset_reference
from tests.preset_reference import expectations, observe
from tests.release_differences import without_first_baseline

BASELINE = json.loads(
    (Path(__file__).parent / "fixtures" / "legacy-resolution-baseline.json").read_text()
)


@pytest.mark.parametrize("case,expected", BASELINE["cases"].items())
def test_supported_legacy_selection_matches_before_refactor(case, expected):
    agent, kind, level, ci, stack = case.split("|")
    options = {"level": level, "type": kind, "ci": ci}
    if stack != "-":
        options["stack"] = stack
    manifest = load_manifest(agent)
    original = copy.deepcopy(manifest)
    result = resolve_variant_files(manifest, options)
    # The reviewed source-only renames preserve installed paths, ordering and
    # attributes. Keep the original pre-refactor digests; normalize only these
    # explicitly recorded aliases, not arbitrary future source changes.
    comparable = copy.deepcopy(result)
    aliases = {new: old for old, new in BASELINE["source_relocations"].items()}
    for entry in comparable[0]:
        entry["src"] = aliases.get(entry["src"], entry["src"])
        # Issue #188 deliberately selects corrected six-artifact UI sources.
        # Preserve original digests for destinations/order/attributes, with
        # only this type/level-bounded payload substitution normalized.
        variant = BASELINE["payload_source_variants"].get(entry["src"])
        if variant is not None:
            assert kind in {"ui-react", "ui-angular", "ui-nextjs"}
            assert level in {"4", "5"}
            entry["src"] = variant
    # ADR 0020 deliberately ships two schemas immediately after the fix-record
    # schema. Require exactly that placement, then remove them so every other
    # destination, order and attribute stays pinned to its original digest.
    additions = BASELINE["governed_additions"]
    governed = comparable[2]
    if additions["after"] in governed:
        start = governed.index(additions["after"]) + 1
        assert governed[start : start + len(additions["paths"])] == additions["paths"], case
        del governed[start : start + len(additions["paths"])]
    assert not set(additions["paths"]) & set(governed), case
    digest = hashlib.sha256(
        json.dumps(comparable, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    assert digest == expected, f"{case} changed its ordered install selection: {result!r}"
    assert manifest == original


def test_legacy_keeps_base_duplicates_and_first_entry_attributes():
    manifest = {
        "base_files": [
            {"src": "base", "dest": "AGENTS.md", "managed_block": True},
            {"src": "base", "dest": "AGENTS.md", "managed_block": False},
        ],
        "variants": {
            "type": {
                "api": {
                    "files": [
                        {"src": "base", "dest": "AGENTS.md", "path_scoped": True},
                        {"src": "rules/", "dest": "rules/", "custom": {"nested": [1, 2]}},
                    ]
                }
            }
        },
    }
    files, shared, governed = resolve_variant_files(manifest, {"type": "api"})
    assert files == manifest["base_files"] + [manifest["variants"]["type"]["api"]["files"][1]]
    assert shared == governed == []


def test_legacy_dimension_order_is_preserved():
    manifest = {
        "variants": {
            "type": {"api": {"files": [{"src": "type/", "dest": "rules/"}]}},
            "ci": {"github": {"files": [{"src": "ci/", "dest": "rules/"}]}},
        }
    }
    first = resolve_variant_files(manifest, {"type": "api", "ci": "github"})
    second = resolve_variant_files(manifest, {"ci": "github", "type": "api"})
    assert [entry["src"] for entry in first[0]] == ["type/", "ci/"]
    assert [entry["src"] for entry in second[0]] == ["ci/", "type/"]


# PR 370 added shared handoff comments to four starters after the release.
# Pin the reviewed replacements explicitly. All other bytes must still match.
_UPDATED_EVALUATIONS = {
    "starter_backend": "9da85d5caf9fe8d86b0d8a05dd23d103992e37fd13624c5bb92aac4f1e40e2cd",
    "starter_backend_l5": "66d93efe6c272fd509b3eca22d0be4499c2fc0ccd9165fd488c2c488e2cd4e3a",
    "starter_cli": "a187e2df8cd0dae62bbba89f541c7bc0b8f625c2a337e3ee3e565845b67e57fa",
    "starter_cli_l5": "047c3c83366db871050a29877d3c67a546f68492e51aec7a108cb6a442ed7e33",
}


def _released_hash(path):
    """Hash a rule as released: without the paragraph added since, all else unchanged."""
    installed = path.read_bytes().replace(b"\r\n", b"\n")
    content = without_first_baseline(installed)
    if content != installed and path.name == "AGENTS.md":
        # The managed block records its body's digest, so write the block again.
        assert block_body_is_edited(installed.decode()) is False
        text = content.decode()
        content = upsert_govkit_block(text, extract_block_body(text)).encode()
    return hashlib.sha256(content).hexdigest()


@pytest.mark.e2e
@pytest.mark.parametrize("case,expected", expectations().items())
def test_published_install_and_command_outcomes(case, expected, tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr(preset_reference, "_hash", _released_hash)
    expected = copy.deepcopy(expected)
    starter = expected["starter"]
    if starter["name"] in _UPDATED_EVALUATIONS:
        starter["files"]["eval_criteria.yaml"] = _UPDATED_EVALUATIONS[starter["name"]]
    assert observe(case, tmp_path) == expected
