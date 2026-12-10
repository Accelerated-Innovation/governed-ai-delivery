# Copyright 2026 Accelerated Innovation
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""The identity of a working tree: its commit and a digest of what Git sees in it.

A test result counts only for the tree that produced it. Two observations of
the same repository are equal when the commit, the index and the content of
every modified, deleted or untracked file are the same, in the repository
and in each submodule checked out inside it. Files Git ignores are outside
the observation, and so are the paths the caller excludes, which is
how writing a result file avoids making its own results stale.

The whole repository is observed, also when the target is a directory below
its root, so a change in shared code outside the target is still seen.

It asks Git which files differ instead of reading every file, so the cost
follows the size of the change. It is read-only: no index refresh, no object
is written, and no hook, filter or network operation runs. An identity is an
observation, not proof of origin.
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .schema_validation import canonical_json

_TIMEOUT_SECONDS = 60


class Unavailable(Exception):
    """The tree cannot be identified. The message says why, without file content."""


@dataclass(frozen=True)
class Identity:
    commit: str
    tree_digest: str
    clean: bool  # nothing differs from the commit, apart from excluded paths


# Variables Git sets for hooks and that a shell may export. Left in place they
# would point every command below at another repository or index, whatever
# directory `-C` names.
_LOCATION_VARIABLES = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_NAMESPACE",
    "GIT_PREFIX",
)
_MAX_SUBMODULE_DEPTH = 16


def _git(directory: Path, *args: str) -> bytes:
    environment = {
        name: value for name, value in os.environ.items() if name not in _LOCATION_VARIABLES
    }
    environment.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    try:
        result = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-C", str(directory), *args],
            capture_output=True,
            timeout=_TIMEOUT_SECONDS,
            env=environment,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unavailable(f"Git could not be run: {type(exc).__name__}") from None
    if result.returncode:
        raise Unavailable(f"`git {args[0]}` failed")
    return result.stdout


def changed_paths(target: Path, base: str, under: str) -> list[str]:
    """Paths under `target`/`under` that differ between `base` and the working tree.

    Relative to `target`, sorted. Staged, unstaged and untracked files count;
    ignored files do not. A deleted file is listed. Raises `Unavailable` when
    `base` names no commit or Git cannot answer.
    """
    if not base or base.startswith("-"):
        raise Unavailable("the base is not a commit")
    try:
        _git(target, "rev-parse", "--verify", "--quiet", "--end-of-options", base + "^{commit}")
    except Unavailable:
        raise Unavailable(f"the base {base!r} names no commit in this repository") from None
    tracked = _git(
        target, "diff", "--name-only", "--relative", "--no-renames", "-z", base, "--", under
    )
    untracked = _git(target, "ls-files", "--others", "--exclude-standard", "-z", "--", under)
    return sorted(set(_names(tracked)) | set(_names(untracked)))


def _names(output: bytes) -> list[str]:
    return [name.decode("utf-8", "surrogateescape") for name in output.split(b"\0") if name]


def _state(path: Path) -> list[str]:
    """What is at `path` now: its kind and a digest of its content, never the content."""
    try:
        status = path.lstat()
    except FileNotFoundError:
        return ["absent", ""]
    try:
        if stat.S_ISLNK(status.st_mode):
            return [
                "link",
                hashlib.sha256(os.readlink(path).encode("utf-8", "replace")).hexdigest(),
            ]
        if not stat.S_ISREG(status.st_mode):
            return ["other", ""]
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
    except OSError as exc:
        raise Unavailable(f"a changed file could not be read: {type(exc).__name__}") from None
    executable = "x" if status.st_mode & stat.S_IXUSR else "-"
    return [f"file{executable}", digest.hexdigest()]


def _describe(root: Path, excluded: set[str], depth: int = 0) -> tuple[dict, bool]:
    """What one repository holds now, and whether it differs from its commit.

    A submodule is a repository checked out inside this one. The parent only
    says whether it is at the commit the parent recorded, so each submodule is
    described in its own right: its commit and its own changes.
    """
    if depth > _MAX_SUBMODULE_DEPTH:
        raise Unavailable("submodules are nested too deeply to identify")
    commit = _git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    staged_index = _git(root, "ls-files", "--stage", "-z")
    index, links = [], {}
    for entry in staged_index.split(b"\0"):
        if not entry:
            continue
        fields, _, raw_name = entry.partition(b"\t")
        name = raw_name.decode("utf-8", "surrogateescape")
        if name in excluded:
            continue
        index.append(entry)
        mode, recorded_commit = fields.split()[:2]
        if mode == b"160000":
            links[name] = recorded_commit.decode()
    staged = _names(_git(root, "diff", "--cached", "--name-only", "-z", "--no-renames", "HEAD"))
    listed = _git(
        root, "ls-files", "-z", "--modified", "--deleted", "--others", "--exclude-standard"
    )
    changed = sorted(set(_names(listed)) - excluded - set(links))
    dirty = bool(changed) or bool(set(staged) - excluded)
    submodules = []
    for name in sorted(links):
        if not (root / name / ".git").exists():
            # Not checked out: nothing of it can have been tested or edited.
            submodules.append([os.fsencode(name).hex(), "absent", ""])
            continue
        # Exclusions below this submodule still apply, relative to it.
        within = {path[len(name) + 1 :] for path in excluded if path.startswith(f"{name}/")}
        inner, inner_dirty = _describe(root / name, within, depth + 1)
        dirty = dirty or inner_dirty or inner["commit"] != links[name]
        digest = hashlib.sha256(canonical_json(inner).encode()).hexdigest()
        submodules.append([os.fsencode(name).hex(), inner["commit"], digest])
    # The calls above are separate. If something was staged between them, the
    # index read first no longer describes the files listed after it.
    if _git(root, "ls-files", "--stage", "-z") != staged_index:
        raise Unavailable("the index changed while the working tree was being observed")
    document = {
        "commit": commit,
        "index": hashlib.sha256(b"\0".join(sorted(index))).hexdigest(),
        # Names as bytes in hex: a file name need not be valid text.
        "changed": [[os.fsencode(name).hex(), *_state(root / name)] for name in changed],
        "submodules": submodules,
    }
    return document, dirty


def observe(target: Path, exclude: tuple[str, ...] = ()) -> Identity:
    """Identify the repository that holds `target`. Raises `Unavailable`.

    `exclude` lists paths relative to `target`, with forward slashes, that are
    left out of the observation.
    """
    target = Path(target).resolve()
    root = Path(_git(target, "rev-parse", "--show-toplevel").decode("utf-8", "replace").strip())
    try:
        prefix = target.relative_to(root.resolve()).as_posix()
    except ValueError:
        raise Unavailable("the target is not inside the repository Git reported") from None
    excluded = {f"{prefix}/{path}" if prefix != "." else path for path in exclude}
    document, dirty = _describe(root, excluded)
    return Identity(
        commit=document["commit"],
        tree_digest=hashlib.sha256(canonical_json(document).encode()).hexdigest(),
        clean=not dirty,
    )


def tag_commit(target: Path, tag: str) -> str:
    """The commit the tag `tag` names. Raises `Unavailable` when no tag has that name.

    Only `refs/tags/` is read, so a branch or a commit hash is not a baseline.
    """
    if not tag or tag.startswith("-") or any(c.isspace() or c == "\x00" for c in tag):
        raise Unavailable("the baseline is not a tag name")
    reference = f"refs/tags/{tag}"
    try:
        # The exact name, checked before any peeling: `v1~1` or `v1^{}` is
        # revision syntax that would resolve through the tag `v1`.
        _git(target, "check-ref-format", reference)
        _git(target, "show-ref", "--verify", "--quiet", reference)
        found = _git(
            target, "rev-parse", "--verify", "--quiet", "--end-of-options", reference + "^{commit}"
        )
    except Unavailable:
        raise Unavailable(f"no tag named {tag!r} is in this repository") from None
    return found.decode("ascii", "replace").strip()


def file_at(target: Path, commit: str, path: str, limit: int) -> bytes | None:
    """The bytes of `path`, relative to `target`, as `commit` holds it.

    None when the commit has no such path. Raises `Unavailable` when the path
    is not a regular file there, is larger than `limit`, or Git cannot answer.
    """
    listed = _git(target, "ls-tree", "-z", "-l", commit, "--", path)
    entries = [entry for entry in listed.split(b"\x00") if entry]
    if not entries:
        return None
    if len(entries) != 1:
        raise Unavailable(f"{path} is not one file in the baseline")
    mode, kind, name, size = entries[0].split(b"\t", 1)[0].split()
    if kind != b"blob" or mode not in (b"100644", b"100755"):
        raise Unavailable(f"{path} is not a regular file in the baseline")
    if int(size) > limit:
        raise Unavailable(f"{path} is too large in the baseline")
    return _git(target, "cat-file", "blob", name.decode("ascii"))


_TAG_PREFIX = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*(/[A-Za-z0-9][A-Za-z0-9._-]*)*/")
_HASH = re.compile(r"[0-9a-f]{40}([0-9a-f]{24})?")
_MAX_TAGS = 10_000


def tags_reaching(target: Path, prefix: str, commit: str = "HEAD") -> dict[str, str]:
    """Each tag under `prefix` whose commit `commit` descends from, with that commit.

    `prefix` is a folder of tag names, such as `baseline/`. Only `refs/tags/`
    is read, and a tag that names no commit is left out. Raises `Unavailable`
    when `commit` names no commit or Git cannot answer.
    """
    if not _TAG_PREFIX.fullmatch(prefix or "") or ".." in prefix:
        raise Unavailable("the tag prefix is not a plain folder of tag names")
    if not commit or commit.startswith("-"):
        raise Unavailable("the commit to judge is not a commit")
    try:
        _git(target, "rev-parse", "--verify", "--quiet", "--end-of-options", commit + "^{commit}")
    except Unavailable:
        raise Unavailable(f"{commit!r} names no commit in this repository") from None
    listed = _git(
        target,
        "for-each-ref",
        f"--merged={commit}",
        "--format=%(refname) %(objecttype) %(objectname) %(*objecttype) %(*objectname)",
        f"refs/tags/{prefix}",
    )
    lines = listed.decode("utf-8", "replace").splitlines()
    if len(lines) > _MAX_TAGS:
        raise Unavailable(f"more than {_MAX_TAGS} tags are under {prefix}")
    found = {}
    for line in lines:
        reference, *named = line.split(" ")
        peeled = _listed_commit(target, named)
        if peeled is not None:
            found[reference[len("refs/tags/") :]] = peeled
    return found


def _listed_commit(target: Path, named: list[str]) -> str | None:
    """The commit a listed tag names, from the objects listed with it, or None.

    The tag's name is not read again: a tag moved after the listing would
    name a commit that never passed the ancestry filter. A Git failure is
    raised, never read as a tag that names no commit.
    """
    kinds = dict(zip(named[0::2], named[1::2], strict=False))
    if "commit" in kinds:
        return kinds["commit"] if _HASH.fullmatch(kinds["commit"]) else None
    if len(named) < 4 or named[2] != "tag" or not _HASH.fullmatch(named[3]):
        return None
    # A tag of a tag, on a Git that lists only one step: follow the object, not the name.
    last = _git(target, "rev-parse", "--verify", "--quiet", "--end-of-options", named[3] + "^{}")
    last = last.decode("ascii", "replace").strip()
    kind = _git(target, "cat-file", "-t", last).decode("ascii", "replace").strip()
    return last if kind == "commit" and _HASH.fullmatch(last) else None


def tag_names(target: Path, prefix: str) -> set[str]:
    """Every tag under `prefix`, wherever it points. Only `refs/tags/` is read."""
    if not _TAG_PREFIX.fullmatch(prefix or "") or ".." in prefix:
        raise Unavailable("the tag prefix is not a plain folder of tag names")
    listed = _git(target, "for-each-ref", "--format=%(refname)", f"refs/tags/{prefix}")
    lines = listed.decode("utf-8", "replace").splitlines()
    if len(lines) > _MAX_TAGS:
        raise Unavailable(f"more than {_MAX_TAGS} tags are under {prefix}")
    return {line[len("refs/tags/") :] for line in lines if line.startswith("refs/tags/")}


def is_shallow(target: Path) -> bool:
    """Whether the repository at `target` holds only part of its history."""
    return _git(target, "rev-parse", "--is-shallow-repository").strip() == b"true"


def nearest(target: Path, commits: list[str]) -> list[str]:
    """Of `commits`, those that no other one of them descends from.

    One answer means the commits are in one line and it is the last. Several
    means they are on different sides of a merge. Each must be a full hash.
    """
    wanted = sorted(set(commits))
    if not wanted:
        return []
    if not all(_HASH.fullmatch(commit) for commit in wanted):
        raise Unavailable("a commit to compare is not a full hash")
    if len(wanted) == 1:
        return wanted
    answered = _git(target, "merge-base", "--independent", *wanted)
    return answered.decode("ascii", "replace").split()


def directories_at(target: Path, commit: str, path: str) -> list[str]:
    """The names of the directories `commit` holds directly under `path`, relative to `target`."""
    listed = _git(
        target, "ls-tree", "-z", "-d", "--name-only", commit, "--", path.rstrip("/") + "/"
    )
    return sorted(PurePosixPath(name).name for name in _names(listed))
