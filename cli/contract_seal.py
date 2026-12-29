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


def _git(root: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, encoding="utf-8", check=False
        )
    except (OSError, UnicodeDecodeError):
        return None
    return done.stdout if done.returncode == 0 else None


def _text_at(root: Path, revision: str, prefix: str, feature: str) -> str | None:
    """The feature's text at the revision, found where `contract_check` finds it:
    `<feature>.feature`, or the first `.feature` file in the folder `<feature>/`."""
    base = f"{prefix}/" if prefix else ""
    flat = _git(root, "show", f"{revision}:{base}{feature}.feature")
    if flat is not None:
        return flat
    folder = f"{base}{feature}/"
    listed = _git(root, "ls-tree", "-z", "--full-tree", "--name-only", revision, "--", folder)
    names = sorted(name for name in (listed or "").split("\0") if name.endswith(".feature"))
    return _git(root, "show", f"{revision}:{names[0]}") if names else None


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
    text = _text_at(root, revision, source.get("path") or "", match["feature"])
    if text is None:
        return "", f"no feature file for {match['feature']!r} at the bound revision"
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
    # Version first: field errors against a version this build does not know
    # would be confidently wrong. Then the shape, so that only a commit id and
    # a plain relative path ever reach Git.
    for problems in (check_version, _shape_problems, lambda c: validate_contract(c)[0]):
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
