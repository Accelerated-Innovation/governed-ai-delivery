# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Install the standalone setup skill before any profile or pack lock exists."""

from __future__ import annotations

import os
import stat
from contextlib import suppress
from pathlib import Path

import yaml

from .agent_layout import AGENT_LAYOUTS
from .fs import stage_bytes
from .native_skills import render_native_skill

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
    if not stat.S_ISDIR(_mode(_SOURCE.parent) or 0) or not stat.S_ISREG(
        _mode(_SOURCE) or 0
    ):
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
    return render_native_skill({"SKILL.md": raw}, NAME, {}, agent)["SKILL.md"]


def _check_directories(root: Path, skills_dir: str) -> list[Path]:
    if not stat.S_ISDIR(_mode(root) or 0):
        raise ValueError(f"Choose an existing project directory: {root}")
    parents = []
    path = root
    for component in Path(skills_dir).parts:
        path /= component
        mode = _mode(path)
        if mode is not None and not stat.S_ISDIR(mode):
            raise ValueError(f"Expected a skill directory at {path}")
        parents.append(path)
    return parents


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
    parents = _check_directories(root, skills)
    if _installed(dest, content):
        return "already installed", dest
    if preview:
        return "would install", dest

    created = []
    try:
        for path in parents:
            if _mode(path) is None:
                path.mkdir()
                created.append(path)
        # Reserve a fresh directory. Publish the complete file with an exclusive
        # link so a competing creator can never have its entry overwritten.
        dest.parent.mkdir()
        created.append(dest.parent)
        staged = stage_bytes(dest, content)
        try:
            _check_directories(root, skills)
            if not stat.S_ISDIR(_mode(dest.parent) or 0) or list(
                dest.parent.iterdir()
            ) != [staged]:
                raise ValueError(f"Setup directory changed: {dest.parent}")
            os.link(staged, dest)
        finally:
            staged.unlink(missing_ok=True)
    except BaseException:
        for path in reversed(created):
            with suppress(OSError):
                path.rmdir()  # Only empty directories we created.
        raise
    return "installed", dest
