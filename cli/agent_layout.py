#!/usr/bin/env python3
# Copyright 2026 Accelerated Innovation
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
"""Register canonical agents, their path layouts and native invocation policies.

Kernel leaf module (imports nothing internal, like cli/paths.py) so commands
and domain modules depend on it inward without cycles.

Agents may reuse one immutable layout. Only the CLI accepts aliases.
Consumers needing only paths and scoping use the AGENT_LAYOUTS view.

Codex has no glob-scoped rules dir (placement of nested AGENTS.md files IS its
rule scope), so its rules/glob fields are None — consumers skip on that rather
than dispatching on the agent name.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class AgentLayout:
    """One agent's file-layout facts. All paths are target-relative strings."""

    instruction_file: str
    rules_dir: str | None
    rules_glob: str | None
    frontmatter_glob_key: str | None
    glob_value_shape: Literal["list", "comma-string"] | None
    skills_dir: str | None = None


@dataclass(frozen=True)
class Invocation:
    """Native command spelling and manual-only metadata, independent of paths."""

    display_name: str
    prefix: str
    manual: Literal["sidecar", "disable", "user"]
    adapt_guidance: bool = False

    def command(self, name: str) -> str:
        return self.prefix + name

    def manual_metadata(self) -> dict:
        if self.manual == "user":
            return {"triggers": ["user"]}
        if self.manual == "disable":
            return {"disable-model-invocation": True}
        return {}


@dataclass(frozen=True)
class Agent:
    layout: AgentLayout
    invocation: Invocation
    # Only preset-only agents reference another built-in agent's assets.
    preset_source: str | None = None
    aliases: tuple[str, ...] = ()
    notice: str | None = None
    other_skill_dirs: tuple[str, ...] = ()


_AGENTS_MD = AgentLayout(
    instruction_file="AGENTS.md",
    rules_dir=None,
    rules_glob=None,
    frontmatter_glob_key=None,
    glob_value_shape=None,
    skills_dir=".agents/skills",
)

# The keys alone are persisted. A shared layout never grants pack eligibility.
AGENTS: dict[str, Agent] = {
    "claude-code": Agent(
        AgentLayout(
            instruction_file="CLAUDE.md",
            rules_dir=".claude/rules",
            rules_glob=".claude/rules/*.md",
            frontmatter_glob_key="paths",
            glob_value_shape="list",
            skills_dir=".claude/skills",
        ),
        Invocation("Claude Code", "/", "disable"),
    ),
    "copilot": Agent(
        AgentLayout(
            instruction_file=".github/copilot-instructions.md",
            rules_dir=".github/instructions",
            rules_glob=".github/instructions/*.instructions.md",
            frontmatter_glob_key="applyTo",
            glob_value_shape="comma-string",
            skills_dir=".github/skills",
        ),
        Invocation("GitHub Copilot", "/", "disable"),
    ),
    "codex": Agent(
        _AGENTS_MD,
        Invocation("Codex", "$", "sidecar"),
    ),
    "devin": Agent(
        _AGENTS_MD,
        Invocation("Devin", "@skills:", "user", adapt_guidance=True),
        preset_source="codex",
        notice="In a connected Devin session, type @skills: followed by the full skill name "
        "even if the picker has no match. Check the trace for the expected AGENTS.md rules "
        "before scripted edits.",
    ),
    "grok-build": Agent(
        _AGENTS_MD,
        Invocation("Grok Build", "/", "disable", adapt_guidance=True),
        preset_source="codex",
        aliases=("cursor",),
        notice="GovKit supports Grok Build on the desktop app only. The Terminal UI is not verified.",
        other_skill_dirs=(".claude/skills", ".codex/skills", ".cursor/skills"),
    ),
}


class _Layouts(Mapping[str, AgentLayout]):
    """Read-only layout view of the registry for path consumers."""

    def __getitem__(self, key: str) -> AgentLayout:
        return AGENTS[key].layout

    def __iter__(self) -> Iterator[str]:
        return iter(AGENTS)

    def __len__(self) -> int:
        return len(AGENTS)


AGENT_LAYOUTS = _Layouts()


def legacy_layouts() -> dict[str, AgentLayout]:
    """Only agents with inline variants participate in the bundled level installer."""
    return {name: spec.layout for name, spec in AGENTS.items() if spec.preset_source is None}


def canonical_agent(value: str) -> str:
    """Normalize only CLI input. Pass through custom legacy manifest names."""
    return next((name for name, spec in AGENTS.items() if value in spec.aliases), value)
