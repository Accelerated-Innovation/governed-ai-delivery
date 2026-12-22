# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Private, same-volume recovery storage for one approved removal.

The on-disk index is for manual reconciliation only. No code path interprets a
previous run's file names or instructions. Caught failures use live objects.
"""

from __future__ import annotations

import os
import stat
import tempfile
from pathlib import Path

from .fs import stage_bytes
from .project_writer import RECOVERY
from .schema_validation import canonical_json
from .unapply_files import Destinations, _read
from .unapply_state import Snapshot, Unsafe


def _sync(folder):
    if os.name != "nt":
        fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _json(data):
    return (canonical_json(data) + "\n").encode()


class Journal:
    def __init__(self, plan, changes):
        self.plan = plan
        self.root = Path(plan.document["target"])
        self.files = Destinations(self.root, plan.observations)
        self.changes = changes
        self.backups = {}
        self.pending = {}
        self.after = {}
        self.touched = []
        self.moved = set()
        self.pruned = []
        self.times = {}
        self.private = set()
        self.committed = False
        self.marked = False
        self.path = None

    def _slot(self, name):
        p = self.path / name
        self.private.add(p)
        return p

    def _stage(self, relative, data, mode):
        staged = stage_bytes(self.path / "payload", data)
        self.private.add(staged)
        staged.chmod(mode)
        self.pending[relative] = staged
        self.after[relative] = _read(staged, relative)
        return staged

    def prepare(self):
        folder = Path(tempfile.gettempdir()).resolve()
        if (
            folder.is_relative_to(self.root)
            or any((ancestor / ".git").exists() for ancestor in (folder, *folder.parents))
            or folder.stat().st_dev != self.plan.observations["."]["device"]
        ):
            raise Unsafe(
                ".",
                "Set the system temporary directory to a private location outside version control on the project volume.",
            )
        device = folder.stat().st_dev
        self.path = Path(tempfile.mkdtemp(dir=folder, prefix="govkit-unapply-"))
        if os.name != "nt" and self.path.stat().st_mode & 0o077:
            raise Unsafe(".", "Recovery storage must be private to the current user.")
        view = Snapshot(self.root)
        view.validate_root()
        index = []
        for number, op in enumerate(self.changes):
            path = op["path"]
            before = self.plan.observations[path]
            if before.get("device", device) != device:
                raise Unsafe(path, "Removal across filesystem boundaries is unsafe.")
            item = {"path": path, "action": op["action"], "kind": op["kind"], "before": before}
            directory = op["kind"] == "directory"
            if not directory and before["mode"] is not None:
                backup = self.backups[path] = self._slot(f"original-{number}")
                item["backup"] = backup.name
            if op["action"] == "restore":
                mode = stat.S_IMODE(before["mode"]) if before["mode"] is not None else 0o600
                staged = self._stage(path, self.plan.replacements[path], mode)
                item["replacement"] = staged.name
                item["after"] = self.after[path]
            index.append(item)
            for name in (Path(path).parent.as_posix(), path if directory else "."):
                if name not in self.times:
                    info = view.info(name) if name != "." else self.root.lstat()
                    self.times[name] = (info.st_atime_ns, info.st_mtime_ns)
        intent = {
            "version": 1,
            "target": str(self.root),
            "digest": self.plan.document["digest"],
            "directory_times_ns": self.times,
            "changes": index,
        }
        os.rename(self._stage("index", _json(intent), 0o600), self._slot("index.json"))
        pointer = {
            "version": 1,
            "journal": str(self.path),
            "digest": intent["digest"],
            "instructions": "Inspect index.json and the project before restoring any originals. A COMMITTED file indicates final cleanup only.",
        }
        self._stage(RECOVERY, _json(pointer), 0o600)
        _sync(self.path)

    def mark(self):
        try:
            self.files.publish(RECOVERY, self.pending[RECOVERY], self.after[RECOVERY])
        finally:
            # An exception may be raised after exclusive publication.
            self.marked = self._published(RECOVERY)
        _sync(self.root)

    def _published(self, path):
        # On POSIX a signal can arrive between creating the exclusive link
        # and dropping the staging name. Finish that step on rollback.
        staged = self.pending[path]
        try:
            links = staged.lstat().st_nlink
        except FileNotFoundError:
            return True
        if links > 1:
            staged.unlink()
            return True
        return False

    def change(self, op):
        path = op["path"]
        if op["kind"] == "directory":
            try:
                self.files.prune(path)
                self.pruned.append(path)
            except KeyboardInterrupt:
                # A signal may be delivered as rmdir returns successfully.
                if path not in self.pruned and not Snapshot(self.root).directory(path):
                    self.pruned.append(path)
                raise
            return
        self.touched.append(path)
        if path in self.backups:
            self.files.take(path, self.backups[path], self.plan.observations[path])
            self.moved.add(path)
        if path in self.pending:
            self.files.publish(path, self.pending[path], self.after[path])

    def verify_backup(self, path):
        if _read(self.backups[path], path) != self.plan.observations[path]:
            raise Unsafe(path, "A recovery copy changed. Inspect the journal before continuing.")

    def commit(self):
        for path in self.backups:
            self.verify_backup(path)
        _sync(self.path)
        done = self._stage("done", b"Verified removal complete.\n", 0o600)
        committed = self._slot("COMMITTED")
        try:
            os.rename(done, committed)
        finally:
            # Even an interruption just after the rename is a committed removal.
            self.committed = committed.exists()
        _sync(self.path)

    def rollback(self):
        """Recover in reverse order. Do not remove or replace intervening work."""
        kept = []
        for path in reversed(self.pruned):
            try:
                self.files.recreate(path)
            except (OSError, Unsafe):
                kept.append(path)
        for path in reversed(self.touched):
            try:
                backup = self.backups.get(path)
                if backup is not None and not backup.exists():
                    # An untouched destination is not ours to undo. A missing backup
                    # after a successful move requires manual reconciliation.
                    if path in self.moved or Snapshot(self.root).read(path) is None:
                        kept.append(path)
                    continue
                if backup is not None:
                    # Do not take a published replacement away if the original
                    # was edited through an open file descriptor after its move.
                    self.verify_backup(path)
                if path in self.pending:
                    if self._published(path):
                        self.files.take(
                            path,
                            self._slot("reverted-" + self.pending[path].name),
                            self.after[path],
                        )
                    elif backup is None:
                        continue
                if backup is not None:
                    self.files.publish(path, backup, self.plan.observations[path])
            except (OSError, Unsafe):
                kept.append(path)
        return kept

    def finish(self):
        """Dispose only known private slots. Retire the marker after successful cleanup."""
        if self.path is None:
            return
        if self.marked and _read(self.root / RECOVERY, RECOVERY) != self.after[RECOVERY]:
            raise Unsafe(RECOVERY, "Recovery marker changed. Inspect the private journal.")
        for path, backup in self.backups.items():
            if self.committed:
                # A previous writer may still hold the old inode open.
                self.verify_backup(path)
                backup.unlink()
        for path in sorted(self.private - set(self.backups.values())):
            if path.name not in ("index.json", "COMMITTED"):
                path.unlink(missing_ok=True)
        if self.marked:
            self.files.take(RECOVERY, self._slot("marker"), self.after[RECOVERY])
            (self.path / "marker").unlink()
        for name in ("index.json", "COMMITTED"):
            if self.path / name in self.private:
                (self.path / name).unlink(missing_ok=True)
        self.path.rmdir()
        if self.marked and not self.committed:
            # Return touched directory timestamps on a clean rollback, as for files.
            for name, times in self.times.items():
                try:
                    self.files.restore_times(name, times)
                except (Unsafe, OSError):
                    # File recovery is complete. A missing, swapped or no longer
                    # writable directory must keep its own timestamps.
                    continue
