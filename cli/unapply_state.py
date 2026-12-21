# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Bounded local observations for removal previews. Never follow a repository link."""

from __future__ import annotations

import os
import stat
import unicodedata
from pathlib import Path, PureWindowsPath

from .pack_loading import safe_relative
from .schema_validation import canonical_json, content_digest


class Unsafe(Exception):
    """Only controlled messages and validated relative paths reach the report."""

    def __init__(self, path, message):
        super().__init__(message)
        self.path = path


def checked(path):
    try:
        safe_relative(path)
        if any(
            part.endswith((" ", "."))
            or part.casefold() == ".git"
            or PureWindowsPath(part).is_reserved()
            for part in path.split("/")
        ) or any(ord(c) < 32 or ord(c) == 127 for c in path):
            raise ValueError
    except (TypeError, ValueError):
        raise Unsafe(".", "Unsafe relative path. Reconcile the installation records.") from None
    return path


def _info(path: Path, name: str):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    except OSError:
        raise Unsafe(name, "Cannot inspect this path. Check its permissions.") from None
    if stat.S_ISLNK(info.st_mode) or (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise Unsafe(name, "Link or reparse point. Reconcile it before previewing again.")
    if not stat.S_ISDIR(info.st_mode) and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
        raise Unsafe(name, "Expected a regular file without hard links.")
    return info


def fingerprint(info):
    if info is None:
        return {"mode": None}
    result = {"mode": info.st_mode, "device": info.st_dev, "inode": info.st_ino}
    if stat.S_ISREG(info.st_mode):
        result["modified_ns"] = info.st_mtime_ns
    return result


class Snapshot:
    """Collect only evidence used by the planner, including absences and permission bits."""

    def __init__(self, root: Path):
        self.root = root.absolute()
        self.state = {}
        self._names = {}
        self._stats = {}
        self._contents = {}
        self._children = {}

    def validate_root(self):
        if ".." in self.root.parts:
            raise Unsafe(".", "Use an explicit target without parent traversal.")
        for path in (*reversed(self.root.parents), self.root):
            info = _info(path, ".")
            if not info or not stat.S_ISDIR(info.st_mode):
                raise Unsafe(".", "Choose an existing project directory.")
        self.state["."] = {"device": info.st_dev, "inode": info.st_ino}

    def register(self, path):
        parts = checked(path).split("/")
        for index in range(1, len(parts) + 1):
            name = "/".join(parts[:index])
            key = unicodedata.normalize("NFC", name).casefold()
            if self._names.setdefault(key, name) != name:
                raise Unsafe(name, "Ambiguous path alias in the installation. Reconcile the names.")

    def info(self, path):
        self.register(path)
        if path in self._stats:
            return self._stats[path]
        parent, _, leaf = path.rpartition("/")
        if parent:
            self.directory(parent)
        dest = self.root / path
        info = _info(dest, path)
        if info and leaf not in self._listing(parent):
            raise Unsafe(path, "Path spelling differs from the on-disk name. Reconcile the alias.")
        if info and stat.S_ISDIR(info.st_mode) and path != ".govkit":
            if any(_info(dest / marker, path) for marker in (".git", ".govkit")):
                raise Unsafe(
                    path, "Separate component detected. Preview that component independently."
                )
        self._stats[path] = info
        self.state[path] = fingerprint(info)
        return info

    def _listing(self, folder):
        if folder not in self._children:
            try:
                self._children[folder] = tuple(sorted(os.listdir(self.root / folder)))
            except OSError:
                raise Unsafe(
                    folder or ".", "Cannot enumerate directory. Check permissions."
                ) from None
        return self._children[folder]

    def directory(self, path):
        info = self.info(path)
        if info and not stat.S_ISDIR(info.st_mode):
            raise Unsafe(path, "Expected a directory. Reconcile this destination.")
        return bool(info)

    def children(self, folder):
        if folder and not self.directory(folder):
            return ()
        names = self._listing(folder)
        if folder:
            self.state[folder]["listing"] = content_digest(canonical_json(names).encode())
        return names

    def read(self, path):
        if path in self._contents:
            return self._contents[path]
        info = self.info(path)
        if not info:
            return None
        if not stat.S_ISREG(info.st_mode):
            raise Unsafe(path, "Expected a regular file. Reconcile this destination.")
        try:
            fd = os.open(
                self.root / path,
                os.O_RDONLY
                | getattr(os, "O_NOFOLLOW", 0)
                | getattr(os, "O_BINARY", 0)
                | getattr(os, "O_NONBLOCK", 0),
            )
            with os.fdopen(fd, "rb") as stream:
                current = os.fstat(fd)
                if not os.path.samestat(info, current) or current.st_nlink != 1:
                    raise Unsafe(path, "File changed during inspection. Preview again.")
                data = stream.read()
        except OSError:
            raise Unsafe(
                path, "Cannot read file. Check its permissions and preview again."
            ) from None
        self._contents[path] = data
        self.state[path]["digest"] = content_digest(data)
        return data

    def matches(self, path, entry):
        info = self.info(path)
        return bool(
            info
            and self.read(path) is not None
            and self.state[path]["digest"] == entry["installed_digest"]
            and stat.S_IMODE(info.st_mode) == entry["installed_mode"]
        )
