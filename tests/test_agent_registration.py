"""Exercise a shared layout through a private registration, never a new public ID."""

import argparse

import pytest

from cli import cmd_apply, cmd_profile, cmd_setup
from cli.agent_layout import AGENT_LAYOUTS, AGENTS, Agent, Invocation, canonical_agent
from cli.cmd_init import _skill_invocation
from cli.pack_loading import bundled_catalog


@pytest.fixture
def registered(monkeypatch):
    spec = Agent(
        AGENT_LAYOUTS["codex"],
        Invocation("Sample Agent", "@skills:", "user"),
        preset_source="codex",
        aliases=("shortcut",),
    )
    monkeypatch.setitem(AGENTS, "test-agent", spec)
    return spec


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
