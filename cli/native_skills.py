# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Render native SKILL.md identities without changing pack source/provenance.

V4 adapts native guidance for agents sharing another agent's sources. Older
locks retain their original alias, prompt and invocation semantics.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

import yaml

from .agent_layout import AGENTS, Invocation

SKILL_RENDERING = "install-as-v3"
_NATIVE_RENDERING = "install-as-v4"
_FRONTMATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
_IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9-]*\Z")
_REFERENCE_DESTINATION = re.compile(
    r"^[ \t]*(?:(?:>|[-+*]|\d{1,9}[.)])[ \t]*)*"
    r"\[(?:\\[^\r\n]|[^\[\]\\]){1,999}\]:[ \t]*"
    r"(?:\r?\n[ \t]*(?:>[ \t]*)*)?"
    r"(?P<destination><(?:\\[^\r\n]|[^<>\\\r\n])*>|(?:\\[^\r\n]|[^\s<>\\])+)",
    re.MULTILINE,
)


def _document(content: bytes) -> tuple[str, re.Match[str], dict] | None:
    """Historical packs may lack valid frontmatter; retain those bytes as-is."""
    try:
        text = content.decode("utf-8")
        match = _FRONTMATTER.match(text)
        metadata = yaml.safe_load(match[1]) if match else None
    except (UnicodeError, yaml.YAMLError):
        return None
    if not isinstance(metadata, dict) or not isinstance(metadata.get("name"), str):
        return None
    if not _IDENTIFIER.fullmatch(metadata["name"]):
        return None
    return text, match, metadata


def skill_aliases(skills: Iterable[tuple[str, bytes]]) -> dict[str, str]:
    """Map unambiguous upstream identities to the manifest's native names."""
    candidates: dict[str, set[str]] = {}
    for install_as, content in skills:
        document = _document(content)
        if document:
            candidates.setdefault(document[2]["name"], set()).add(install_as)
    return {name: next(iter(names)) for name, names in candidates.items() if len(names) == 1}


def rendering_for(agent: str | None) -> str:
    spec = AGENTS.get(agent)
    return _NATIVE_RENDERING if spec and spec.invocation.adapt_guidance else SKILL_RENDERING


def supports_rendering(agent: str, rendering: str | None) -> bool:
    """Original agents may replay unversioned and v1–v3 native skills."""
    if AGENTS[agent].invocation.adapt_guidance:
        return rendering == _NATIVE_RENDERING
    return rendering in {None, "install-as-v1", "install-as-v2", SKILL_RENDERING}


def _references(text: str, aliases: dict[str, str], invocation: Invocation | None = None) -> str:
    """Keep the original substitution unless an invocation policy is supplied."""
    names = "|".join(re.escape(name) for name in sorted(aliases, key=len, reverse=True))
    if not names and invocation is None:
        return text
    # URLs and filesystem paths remain provenance/resource references. Only
    # standalone skill identifiers and native /name or $name invocations change.
    # A plugin command (/plugin:action) can start with a local skill alias.
    # Protect the whole command when translating away from slash syntax.
    plugin = r"|/[\w-]+:[\w-]+" if invocation and invocation.prefix != "/" else ""
    protected = (
        r"(?P<protected>\]\([^\n)]*\)|(?:[a-zA-Z][a-zA-Z0-9+.-]*://|mailto:)[^\s<>]+" + plugin + ")"
    )
    start, end = r"(?<![\w./\\:@%#-])", r"(?![\w/\\-]|\.[\w])"
    commands = ""
    if invocation:
        # Cross-pack commands need not be present in this pack's alias table.
        commands = (
            "|" + start + r"[$/](?P<command>govkit-[a-z0-9][a-z0-9-]*"
            r"|\{\{architecture_preflight_skill\}\})" + end
        )
    linked = "|" + start + r"(?P<sigil>[/\$]?)(?P<name>" + names + ")" + end if names else ""
    pattern = re.compile(protected + linked + commands)

    def replace(match):
        if match["protected"]:
            return match[0]
        if invocation and match["command"]:
            return invocation.command(match["command"])
        name, sigil = match["name"], match["sigil"]
        if invocation and name == "Codex":
            return match[0] if sigil else invocation.display_name
        if invocation and sigil:
            return invocation.command(aliases[name])
        # A one-word name may also be ordinary prose. Require explicit native
        # invocation or code formatting for these references (e.g. `help`).
        if "-" not in name and not sigil:
            before, after = text[: match.start()], text[match.end() :]
            if not (before.endswith("`") and after.startswith("`")):
                return match[0]
        return sigil + aliases[name]

    return pattern.sub(replace, text)


def _references_v2(text: str, aliases: dict[str, str], invocation: Invocation | None = None) -> str:
    """Leave reference-definition destinations literal, including shown examples.

    This conservatively recognizes resource syntax in block containers without
    parsing or reserializing Markdown. Surrounding instruction text and visible
    labels still use the original alias substitution.
    """
    parts = []
    previous = 0
    for match in _REFERENCE_DESTINATION.finditer(text):
        start, end = match.span("destination")
        parts.append(_references(text[previous:start], aliases, invocation))
        parts.append(text[start:end])
        previous = end
    parts.append(_references(text[previous:], aliases, invocation))
    return "".join(parts)


def render_rule(text: str, agent: str) -> str:
    """Specialize only first-party rule text before it enters the pinned pack."""
    policy = AGENTS[agent].invocation
    if not policy.adapt_guidance:
        return text
    return _references_v2(text, {"Codex": policy.display_name}, policy)


def render_skill(
    content: bytes,
    install_as: str,
    aliases: dict[str, str],
    *,
    rendering: str = SKILL_RENDERING,
    manual_metadata: dict | None = None,
    invocation: Invocation | None = None,
) -> bytes:
    """Render only native metadata/instructions; callers retain raw pinned bytes."""
    document = _document(content)
    if document is None:
        return content
    references = _references if rendering == "install-as-v1" else _references_v2
    text, match, metadata = document
    names = {**aliases, metadata["name"]: install_as}
    updated = {**metadata, "name": install_as}
    if manual_metadata:
        updated.update(manual_metadata)
    if isinstance(metadata.get("description"), str):
        updated["description"] = references(metadata["description"], names, invocation)
    body = references(text[match.end() :], names, invocation)
    if updated == metadata:
        if body == text[match.end() :]:
            return content
        if rendering == _NATIVE_RENDERING:
            # A command-only edit must preserve YAML formatting and comments.
            return (text[: match.end()] + body).encode("utf-8")
    header = yaml.safe_dump(updated, allow_unicode=True, sort_keys=False).rstrip()
    return f"---\n{header}\n---\n{body}".encode("utf-8")


def render_native_skill(
    files: dict[str, bytes],
    install_as: str,
    aliases: dict[str, str],
    agent: str,
    *,
    rendering: str | None = None,
) -> dict[str, bytes]:
    """Render native entrypoints only; supporting files and pinned sources stay raw.

    Read the documented Codex policy, never infer it from prose, names or truthy
    values. Older contracts ignore the sidecar entirely for exact lock replay.
    """
    output = dict(files)
    rendering = rendering or rendering_for(agent)
    policy = AGENTS[agent].invocation
    invocation = policy if rendering == _NATIVE_RENDERING else None
    config_path = "agents/openai.yaml"
    config = None
    if rendering in {SKILL_RENDERING, _NATIVE_RENDERING} and config_path in files:
        try:
            config = yaml.safe_load(files[config_path].decode("utf-8"))
        except (UnicodeError, yaml.YAMLError):
            pass  # Preserve unrecognized historical metadata byte-for-byte.
    flags = config.get("policy") if isinstance(config, dict) else None
    explicit_only = isinstance(flags, dict) and flags.get("allow_implicit_invocation") is False
    output["SKILL.md"] = render_skill(
        files["SKILL.md"],
        install_as,
        aliases,
        rendering=rendering,
        manual_metadata=policy.manual_metadata() if explicit_only else None,
        invocation=invocation,
    )
    interface = config.get("interface") if isinstance(config, dict) else None
    if isinstance(interface, dict) and isinstance(interface.get("default_prompt"), str):
        names = {**aliases, **skill_aliases([(install_as, files["SKILL.md"])])}
        prompt = _references_v2(interface["default_prompt"], names, invocation)
        if prompt != interface["default_prompt"]:
            updated = {**config, "interface": {**interface, "default_prompt": prompt}}
            output[config_path] = yaml.safe_dump(
                updated, allow_unicode=True, sort_keys=False
            ).encode("utf-8")
    return output
