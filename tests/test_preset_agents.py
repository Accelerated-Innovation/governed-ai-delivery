"""Registration, schema and refusal contracts for agents sharing preset assets."""

import json

import pytest

from cli import paths
from cli.agent_layout import AGENTS, canonical_agent
from cli.manifest import read_manifest
from cli.schema_validation import validate_document
from tests.preset_reference import _run
from tests.test_capability_packs import profile
from tests.test_pack_store import write_profile
from tests.test_unapply import snapshot

AGENTS_WITH_SHARED_SOURCE = ("devin", "grok-build")


@pytest.mark.parametrize("agent", AGENTS_WITH_SHARED_SOURCE)
def test_shared_source_and_identity(agent):
    assert AGENTS[agent].layout is AGENTS["codex"].layout
    descriptor = read_manifest(agent)
    validate_document(descriptor, "agent-manifest")
    assert descriptor["agent"] == agent
    assert descriptor["preset_source"] == AGENTS[agent].preset_source == "codex"
    assert {p.name for p in (paths.AGENTS_DIR / agent).iterdir() if not p.name.startswith(".")} == {
        "manifest.json"
    }


@pytest.mark.parametrize(
    "name",
    ["profile", "resolution", "pack-lock", "installation", "capability-pack", "extension-manifest"],
)
def test_schema_agent_ids_match_registry(name):
    # Each contract has one agent enumeration, including the embedded profile.
    enums = []

    def collect(node):
        if "codex" in node.get("enum", ()):
            enums.append(node["enum"])
        return node

    path = paths.GOVERNANCE_DIR / "schemas" / f"{name}.schema.json"
    json.loads(path.read_bytes(), object_hook=collect)
    (allowed,) = enums
    expected = set(AGENTS)
    if name in {"profile", "resolution", "pack-lock"}:
        expected.add(None)
    assert set(allowed) == expected


@pytest.mark.parametrize("name", (*AGENTS_WITH_SHARED_SOURCE, "cursor"))
@pytest.mark.parametrize(
    "flags",
    [
        (),
        ("--detect",),
        ("--level", "4"),
        ("--level", "5", "--detect"),
        ("--level", "4", "--preset", "genai"),
    ],
)
def test_level_installer_is_never_selected(tmp_path, monkeypatch, name, flags):
    monkeypatch.setattr("builtins.input", lambda *args: pytest.fail("unexpected prompt"))
    before = snapshot(tmp_path)
    status, message = _run(tmp_path, "apply", "--agent", name, *flags)
    assert status and "--preset" in message
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("agent", AGENTS_WITH_SHARED_SOURCE)
@pytest.mark.parametrize("pack", ["loop-engineering", "skill-oriented-agent-architecture"])
def test_restricted_pack_refuses_unsupported_agent_without_writes(tmp_path, agent, pack):
    root = tmp_path / "orders"
    write_profile(root, profile([pack], agent=agent))
    before = snapshot(root)
    status, output = _run(root, "pack", "apply")
    assert status and pack in output and agent in output
    assert snapshot(root) == before


@pytest.mark.parametrize("name", (*AGENTS_WITH_SHARED_SOURCE, "cursor"))
@pytest.mark.parametrize("flags", [("--detect",), ()])
def test_unsupported_agent_architecture_explains_refusal(tmp_path, name, flags):
    before = snapshot(tmp_path)
    status, text = _run(
        tmp_path,
        "apply",
        "--agent",
        name,
        "--preset",
        "genai",
        "--type",
        "api",
        "--stack",
        "python-fastapi",
        "--ci",
        "github",
        "--agent-architecture",
        *flags,
    )
    assert status and "skill-oriented-agent-architecture" in text and canonical_agent(name) in text
    assert snapshot(tmp_path) == before
