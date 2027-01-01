# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Install the standalone setup skill before any profile or pack lock exists."""

from __future__ import annotations

import stat
from pathlib import Path

import yaml

from .agent_layout import AGENT_LAYOUTS, AGENTS
from .installation import Installation, preview_history
from .native_skills import render_native_skill
from .pack_store import PackOperation, write_operations

NAME = "govkit-setup"
_SOURCE = Path(__file__).parent / "bootstrap" / NAME / "SKILL.md"


def _mode(path: Path) -> int | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(info.st_mode) or (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise ValueError(f"Refusing linked setup path: {path}")
    return info.st_mode


def _content(agent: str) -> bytes:
    if not stat.S_ISDIR(_mode(_SOURCE.parent) or 0) or not stat.S_ISREG(_mode(_SOURCE) or 0):
        raise ValueError(f"Missing setup skill: {_SOURCE}")
    raw = _SOURCE.read_bytes()
    try:
        start, header, body = raw.decode("utf-8").split("---", 2)
        meta = yaml.safe_load(header)
        if (
            start
            or not isinstance(meta, dict)
            or meta.get("name") != NAME
            or not isinstance(meta.get("description"), str)
            or not meta["description"].strip()
            or not body.strip()
        ):
            raise ValueError
    except (ValueError, yaml.YAMLError) as exc:
        raise ValueError(f"Invalid bundled setup skill: {_SOURCE}") from exc
    spec = AGENTS[agent]
    policy = spec.invocation
    if policy.adapt_guidance:
        # The original setup bytes still verify existing installation receipts.
        original = (
            "The skill location identifies the agent\n"
            "(`.agents` → `codex`, `.claude` → `claude-code`, `.github` → `copilot`)."
        )
        text = raw.decode("utf-8").replace("\r\n", "\n")
        offer = "Offer `--agent-architecture` only if the application"
        if text.count(original) != 1 or text.count(offer) != 1:
            raise ValueError("Missing or ambiguous agent guidance in bundled setup skill")
        guidance = (
            f"This setup is for {policy.display_name} (`{agent}`). "
            "Confirm this choice with the developer. The skills directory is shared."
        )
        if spec.notice:
            guidance += " " + spec.notice
        eligibility = (
            "Run `govkit pack list --json`. Offer `--agent-architecture` only if\n"
            f"  `skill-oriented-agent-architecture` lists `{agent}` as supported and the application"
        )
        raw = (
            text.replace(original, guidance)
            .replace(offer, eligibility)
            .replace("--agent AGENT", f"--agent {agent}")
            .replace("--agent codex", f"--agent {agent}")
            .replace("agent: codex", f"agent: {agent}")
            .encode()
        )
    return render_native_skill({"SKILL.md": raw}, NAME, {}, agent)["SKILL.md"]


def _check_directories(root: Path, skills_dir: str) -> None:
    if not stat.S_ISDIR(_mode(root) or 0):
        raise ValueError(f"Choose an existing project directory: {root}")
    path = root
    for component in Path(skills_dir).parts:
        path /= component
        mode = _mode(path)
        if mode is not None and not stat.S_ISDIR(mode):
            raise ValueError(f"Expected a skill directory at {path}")


def _installed(dest: Path, content: bytes) -> bool:
    mode = _mode(dest.parent)
    if mode is None:
        return False
    if (
        stat.S_ISDIR(mode)
        and list(dest.parent.iterdir()) == [dest]
        and stat.S_ISREG(_mode(dest) or 0)
        and dest.read_bytes() == content
    ):
        return True
    raise ValueError(
        f"Conflict at {dest.parent}. Review the existing copy and move it outside "
        "the skills directory before retrying. No files were replaced."
    )


def setup_skill(target: Path, agent: str, *, preview: bool) -> tuple[str, Path]:
    root = target.absolute()
    skills = AGENT_LAYOUTS[agent].skills_dir
    if not skills:
        raise ValueError(f"No skill directory for {agent}")
    content = _content(agent)
    dest = root / skills / NAME / "SKILL.md"
    # Check every component before reading an existing skill, even in preview.
    _check_directories(root, skills)
    installed = _installed(dest, content)
    history = preview_history(root, agent)
    if preview:
        return ("already installed" if installed else "would install"), dest

    def recheck():
        _check_directories(root, skills)
        if _installed(dest, content) != installed:
            raise ValueError(f"Setup skill changed while installing: {dest}")

    op = PackOperation(
        dest.relative_to(root).as_posix(),
        "preserve" if installed else "create",
        content if installed else None,
        content,
        NAME,
    )

    def verify():
        _check_directories(root, skills)
        if not _installed(dest, content):
            raise ValueError(f"Setup skill verification failed: {dest}")

    write_operations(
        root,
        [op],
        recheck=recheck,
        verify=verify,
        tracking=Installation(setup_agent=agent, expected=history),
    )
    return ("already installed" if installed else "installed"), dest
