# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Complete a behavior contract and compute the digest an approval binds (#382).

An approval carries the digest of a whole contract, and the contract carries a
digest of each Rule and scenario it selects. This fills the second kind and
computes the first, so nobody has to import GovKit's modules, or make up a hash
that no consumer can reproduce.

- **Everything is read from Git at each source's bound revision.** The working
  tree is never read: a contract names a commit, and what is sealed is that
  commit's text.
- **A digest already in the contract is checked, never replaced.** A different
  one means the contract and its revision disagree, and a person decides which
  is wrong.
- **A constraint's digest is not filled.** What it binds, an NFR or an
  evaluation, is not in the Gherkin this reads (`inspect_package` says the same).
  One that is there is checked as `contract_check` checks it.
- **All or nothing.** Any refusal means no digest and no change to the file.
- **It approves nothing.** Whether a contract authorizes work is the decision
  service's answer.
"""

from __future__ import annotations

import copy
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from jsonschema import Draft202012Validator

from . import contract_check, paths, spec_closure
from .behavior_contract import check_version, compute_digest, validate_contract

_FIELDS = ("selected_behavior", "constraints")
#: Stands in for a digest that is still to be filled, so the rest of the shape
#: can be checked before Git is asked anything. It is never written or printed.
_PENDING = "sha256:" + "0" * 64


@dataclass
class Sealed:
    contract: dict
    filled: int = 0
    refusals: list[str] = field(default_factory=list)

    @property
    def digest(self) -> str | None:
        return None if self.refusals else compute_digest(self.contract)


def schema() -> dict:
    path = paths.GOVERNANCE_DIR / "schemas" / "behavior_contract.schema.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _entries(contract: dict) -> list[tuple[str, dict]]:
    return [(name, entry) for name in _FIELDS for entry in contract.get(name) or ()]


def _shape_problems(contract: dict) -> list[str]:
    """What the schema refuses, missing digests aside."""
    probe = copy.deepcopy(contract)
    for name in _FIELDS:
        listed = probe.get(name)
        for entry in listed if isinstance(listed, list) else ():
            if isinstance(entry, dict):
                entry.setdefault("content_digest", _PENDING)
    errors = sorted(Draft202012Validator(schema()).iter_errors(probe), key=lambda e: e.json_path)
    return [f"{error.json_path}: {error.message}" for error in errors]


def _encoding_problems(contract: dict) -> list[str]:
    """JSON can escape half of a character pair. No UTF-8 file or digest can hold one."""
    try:
        json.dumps(contract, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:
        return ["the contract holds a character that cannot be written as UTF-8 (a lone surrogate)"]
    return []


def _git(root: Path, *args: str) -> bytes | None:
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)
    except OSError:
        return None
    return done.stdout if done.returncode == 0 else None


def _tree(root: Path, revision: str, path: str) -> list[tuple[str, str, str]]:
    """`(mode, object id, path)` of what the revision holds at a path, or in it when it ends in `/`."""
    listed = _git(root, "ls-tree", "-z", "--full-tree", revision, "--", path) or b""
    found = []
    for line in listed.decode("utf-8", "surrogateescape").split("\0"):
        if line:
            facts, _, name = line.partition("\t")
            mode, _, object_id = facts.split(" ")
            found.append((mode, object_id, name))
    return found


def _text_at(root: Path, revision: str, prefix: str, feature: str) -> tuple[str, str]:
    """`(text, "")` of the feature at the revision, or `("", why not)`.

    Found where `contract_check` finds it: `<feature>.feature`, or the first
    `.feature` file in the folder `<feature>/`. The folder is asked only when
    the flat file is absent: one that is there and unreadable is refused, never
    passed over. A committed link is refused too, as the baseline check does,
    rather than followed.
    """
    base = f"{prefix}/" if prefix else ""
    held = _tree(root, revision, f"{base}{feature}.feature") or sorted(
        (e for e in _tree(root, revision, f"{base}{feature}/") if e[2].endswith(".feature")),
        key=lambda e: e[2],
    )
    if not held:
        return "", f"no feature file for {feature!r} at the bound revision"
    mode, object_id, path = held[0]
    if mode == "120000":
        return "", f"{path} is a link at the bound revision; commit the file itself"
    raw = _git(root, "cat-file", "blob", object_id)
    if raw is None:
        return "", f"{path} cannot be read at the bound revision"
    try:
        return raw.decode("utf-8"), ""
    except UnicodeDecodeError:
        return "", f"{path} is not UTF-8 text at the bound revision"


def _digest(entry: dict, sources: dict[str, dict], roots: dict[str, Path]) -> tuple[str, str]:
    """`(digest, "")` for one entry at its bound revision, or `("", why not)`."""
    match = contract_check._REF.match(entry["ref"])
    if match is None:
        return "", "not a qualified reference"
    key = match["source"]
    source = sources[key]
    if source["kind"] != "repository":
        return "", f"{key!r} is a package source, and only a repository revision can be read"
    root = roots.get(key)
    if root is None:
        return "", f"no checkout given for source {key!r}; add --source {key}=PATH"
    revision = source["revision"]
    if _git(root, "cat-file", "-e", f"{revision}^{{commit}}") is None:
        return "", f"the bound revision {revision[:12]} is not reachable in the checkout of {key!r}"
    text, unreadable = _text_at(root, revision, source.get("path") or "", match["feature"])
    if unreadable:
        return "", unreadable
    closure, problem = contract_check._closure(text, match["kind"], match["slug"])
    if closure is None:
        return "", problem or "unresolvable"
    broken = spec_closure.structural_problems(closure)
    if broken:
        return "", "; ".join(broken)
    return spec_closure.content_digest(closure), ""


def seal(contract: dict, roots: dict[str, Path]) -> Sealed:
    """The contract with every selected digest filled, or why it cannot be sealed.

    `roots` maps a source key to a local checkout. The input is not changed.
    """
    out = Sealed(copy.deepcopy(contract))
    # Encoding, because no refusal could even be printed without it. Then the
    # version: field errors against a version this build does not know
    # would be confidently wrong. Then the shape, so that only a commit id and
    # a plain relative path ever reach Git.
    for problems in (_encoding_problems, check_version, _shape_problems, lambda c: validate_contract(c)[0]):
        out.refusals = problems(out.contract)
        if out.refusals:
            return out

    sources = {source["source_key"]: source for source in out.contract["sources"]}
    for name, entry in _entries(out.contract):
        recorded = entry.get("content_digest")
        if name == "constraints" and recorded is None:
            out.refusals.append(
                f"{entry['ref']}: this constraint has no content_digest, and what a constraint "
                f"binds is not in the Gherkin this command reads"
            )
            continue
        actual, problem = _digest(entry, sources, roots)
        if problem:
            out.refusals.append(f"{entry['ref']}: {problem}")
        elif recorded is None:
            entry["content_digest"] = actual
            out.filled += 1
        elif recorded != actual:
            out.refusals.append(
                f"{entry['ref']}: the content_digest in the contract differs from the one at the "
                f"bound revision. Remove it to have it filled, or correct the revision."
            )
    return out
