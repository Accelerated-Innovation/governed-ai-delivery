# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Directory-bound moves for the removal journal. Never overwrite a live file."""

from __future__ import annotations

import os
import stat
from contextlib import ExitStack, contextmanager
from pathlib import Path

from .schema_validation import content_digest
from .unapply_state import Unsafe, checked, fingerprint


def _changed(path):
    return Unsafe(path, "Destination changed during removal. Reconcile it and preview again.")


def _identity(info):
    return info.st_dev, info.st_ino


def _read(name, path, fd=None):
    """Read a regular file without following the final name, including in quarantine."""
    try:
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return {"mode": None}
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_nlink != 1
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise _changed(path)
    flags = (
        os.O_RDONLY
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_BINARY", 0)
        | getattr(os, "O_NONBLOCK", 0)
    )
    with os.fdopen(os.open(name, flags, dir_fd=fd), "rb") as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise _changed(path)
        data = stream.read()
        if fingerprint(os.fstat(stream.fileno())) != fingerprint(info):
            raise _changed(path)
    return {**fingerprint(info), "digest": content_digest(data)}


@contextmanager
def _windows_directory(path):
    """Pin a Windows directory against renames/deletion, opening the reparse point itself."""
    import ctypes
    from ctypes import wintypes

    api = ctypes.WinDLL("kernel32", use_last_error=True)
    open_dir = api.CreateFileW
    open_dir.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    open_dir.restype = wintypes.HANDLE
    # FILE_SHARE_READ | FILE_SHARE_WRITE, OPEN_EXISTING, BACKUP_SEMANTICS | OPEN_REPARSE_POINT.
    handle = open_dir(str(path), 0, 3, None, 3, 0x02200000, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield path.lstat()
    finally:
        api.CloseHandle(wintypes.HANDLE(handle))


class Destinations:
    def __init__(self, root, observations):
        self.root = root
        self.expected = observations
        self.restored = {}

    @contextmanager
    def _directory(self, directory, path):
        """Bind from the filesystem anchor down. Refuse swaps or new nested projects."""
        with ExitStack() as stack:
            fd = None
            for folder in (*reversed(directory.parents), directory):
                if os.name == "nt":
                    info = stack.enter_context(_windows_directory(folder))
                else:
                    fd = os.open(
                        folder.name or folder.anchor,
                        os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW,
                        dir_fd=fd,
                    )
                    stack.callback(os.close, fd)
                    info = os.fstat(fd)
                if (
                    not stat.S_ISDIR(info.st_mode)
                    or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                ):
                    raise _changed(path)
                if not folder.is_relative_to(self.root):
                    continue
                key = folder.relative_to(self.root).as_posix()
                expected = self.restored.get(key, self.expected.get(key))
                if not expected or _identity(info) != (
                    expected.get("device"),
                    expected.get("inode"),
                ):
                    raise _changed(path)
                if key not in (".", ".govkit"):
                    for marker in (".git", ".govkit"):
                        try:
                            os.stat(
                                marker if fd is not None else folder / marker,
                                dir_fd=fd,
                                follow_symlinks=False,
                            )
                        except FileNotFoundError:
                            continue
                        raise _changed(path)
            yield fd

    @contextmanager
    def parent(self, path):
        relative = Path(checked(path))
        with self._directory(self.root / relative.parent, path) as fd:
            yield relative.name if fd is not None else self.root / relative, fd

    def restore_times(self, path, times):
        dest = self.root if path == "." else self.root / checked(path)
        with self._directory(dest, path) as fd:
            if fd is None:
                os.utime(dest, ns=times, follow_symlinks=False)
            else:
                os.utime(fd, ns=times)

    def take(self, path, backup, expected):
        """Move first, then validate the actual object that left the repository."""
        with self.parent(path) as (name, fd):
            if _read(name, path, fd) != expected or backup.exists():
                raise _changed(path)
            os.rename(name, backup, src_dir_fd=fd)
        if _read(backup, path) != expected:
            raise _changed(path)

    def publish(self, path, staged, expected):
        """Exclusive publication. Keep an intervening creator's file intact."""
        with self.parent(path) as (name, fd):
            if _read(staged, path) != expected:
                raise _changed(path)
            if os.name == "nt":
                os.rename(staged, name)  # Win32 rename fails on an existing name.
            else:
                os.link(staged, name, dst_dir_fd=fd, follow_symlinks=False)
                staged.unlink()
            if _read(name, path, fd) != expected:
                raise _changed(path)

    def prune(self, path):
        with self.parent(path) as (name, fd):
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if not stat.S_ISDIR(info.st_mode) or any(
                self.expected[path].get(k) != v for k, v in fingerprint(info).items()
            ):
                raise _changed(path)
            os.rmdir(name, dir_fd=fd)  # Fails if anything remains, including hidden files.

    def recreate(self, path):
        with self.parent(path) as (name, fd):
            mode = stat.S_IMODE(self.expected[path]["mode"])
            os.mkdir(name, mode, dir_fd=fd)
            current = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if not stat.S_ISDIR(current.st_mode):
                raise _changed(path)
            self.restored[path] = fingerprint(current)
            if stat.S_IMODE(current.st_mode) != mode:
                os.chmod(name, mode, dir_fd=fd, follow_symlinks=False)
