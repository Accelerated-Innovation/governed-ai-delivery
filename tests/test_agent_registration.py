"""Exercise a shared layout through a private registration, never a new public ID."""

import argparse
import json
import shutil

import pytest

from cli import cmd_apply, cmd_list, cmd_profile, cmd_setup, paths
from cli.agent_layout import AGENT_LAYOUTS, AGENTS, Agent, Invocation, canonical_agent
from cli.cmd_init import _skill_invocation
from cli.manifest import load_manifest
from cli.pack_loading import bundled_catalog
from cli.schema_validation import validate_document
from tests.preset_reference import _run


def register_sample(monkeypatch, prefix="@skills:", manual="user"):
    spec = Agent(
        AGENT_LAYOUTS["codex"],
        Invocation("Sample Agent", prefix, manual, adapt_guidance=True),
        preset_source="codex",
        aliases=("shortcut",),
    )
    monkeypatch.setitem(AGENTS, "test-agent", spec)
    return spec


@pytest.fixture
def registered(monkeypatch):
    return register_sample(monkeypatch)


@pytest.mark.parametrize("command", ["setup", "apply", "profile preview", "profile apply"])
def test_alias_normalized_before_validation(registered, command):
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers()
    for module in (cmd_apply, cmd_profile, cmd_setup):
        module.register(commands)
    args = parser.parse_args([*command.split(), "--agent", "shortcut"])
    assert args.agent == "test-agent"
    assert "shortcut" not in AGENT_LAYOUTS
    assert canonical_agent("team-custom") == "team-custom"
    assert AGENT_LAYOUTS[args.agent] is AGENT_LAYOUTS["codex"]
    assert (
        _skill_invocation(args.agent, "govkit-adr-author", "orders")
        == "@skills:govkit-adr-author orders"
    )


def test_sharing_layout_does_not_waive_agent_restrictions(registered):
    packs = {pack.id: pack for pack in bundled_catalog()}
    assert "test-agent" in packs["application-governance"].agents
    for name in ("loop-engineering", "skill-oriented-agent-architecture"):
        assert "test-agent" not in packs[name].agents


DESCRIPTOR = {"agent": "test-agent", "description": "Test only", "preset_source": "codex"}


def sample_descriptor(tmp_path, monkeypatch):
    agents = tmp_path / "agents"
    shutil.copytree(paths.AGENTS_DIR / "codex", agents / "codex")
    folder = agents / "test-agent"
    folder.mkdir()
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps(DESCRIPTOR))
    monkeypatch.setattr(paths, "AGENTS_DIR", agents)
    return manifest


@pytest.fixture
def descriptor(registered, tmp_path, monkeypatch):
    return sample_descriptor(tmp_path, monkeypatch)


def test_preset_only_list_and_refusals(descriptor, tmp_path, capsys):
    validate_document(DESCRIPTOR, "agent-manifest")
    cmd_list.cmd_list(None)
    assert "preset-only" in capsys.readouterr().out.split("test-agent")[-1]
    with pytest.raises(SystemExit):
        load_manifest("test-agent")
    root = tmp_path / "empty"
    root.mkdir()
    for flags in [(), ("--detect",), ("--level", "4"), ("--preset", "spec-driven", "--level", "3")]:
        status, message = _run(root, "apply", "--agent", "shortcut", *flags)
        assert status and "--preset" in message
        assert not list(root.iterdir())


@pytest.mark.parametrize(
    "extra",
    [
        {"preset_source": "../codex"},
        {"agent": "codex"},
        {"preset_source": "test-agent"},
        {"preset_source": "https://example.invalid"},
        {"variants": {}},
        {"files": []},
        {"options": {}},
        {"ci_catalog": "builtin:legacy-ci-v1"},
    ],
)
def test_refuse_untrusted_and_mixed_sources(descriptor, extra):
    from cli.preset_bundle import preset_bundle

    invalid = {**DESCRIPTOR, **extra}
    descriptor.write_text(json.dumps(invalid))
    with pytest.raises(ValueError):
        validate_document(invalid, "agent-manifest")
    with pytest.raises(ValueError):
        preset_bundle("test-agent")
    with pytest.raises(SystemExit):
        load_manifest("test-agent")


def test_refuse_chained_or_mismatched_bundle(descriptor):
    from cli.preset_bundle import preset_bundle

    source = paths.AGENTS_DIR / "codex/manifest.json"
    for manifest in (
        dict(DESCRIPTOR, agent="codex"),
        dict(json.loads(source.read_bytes()), agent="other"),
    ):
        source.write_text(json.dumps(manifest))
        with pytest.raises(ValueError):
            preset_bundle("test-agent")


def test_shared_source_selects_overrides_and_scopes_nested_layers(descriptor, tmp_path):
    from cli.preset_bundle import preset_bundle

    bundle = preset_bundle("test-agent")
    assert "api" in bundle.options["type"]["choices"] and "level" not in bundle.options
    data = bundle.select("data", "github", "databricks-lakehouse", model=False, target=None)
    assert {
        f".agents/rules/{layer}.md" for layer in ("bronze", "silver", "gold")
    } <= data.files.keys()
    root = tmp_path / "service"
    for layer in ("services", "api", "adapters", "ports"):
        directory = root / "src/orders" / layer
        directory.mkdir(parents=True)
        (directory / "main.py").touch()
    (root / "src/orders/__init__.py").touch()
    service = bundle.select("api", "github", "python-fastapi", model=True, target=root)
    assert "src/orders/services/AGENTS.md" in service.files
    assert "services/AGENTS.md" not in service.files
    assert not any("govkit-spec-planning" in path for path in service.files)
    assert any("l5" in name for name in service.starters)
