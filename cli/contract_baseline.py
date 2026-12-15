# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""The baseline a commitment binds, compared with the tree (#314, ADR 0043).

Since engine package 41 a commitment binds, in each repository, a baseline
tag and the commit that tag names, and the graph derives from its index
whether the commitment authorizes work there. That answer is about the
graph's index. This is the local half: the features a contract selects in
this repository must still say what that tag holds.

- **The comparer is `baseline_drift`,** through `baseline_tree`, exactly as
  `govkit baseline check` uses it. A whole feature is compared: the graph's
  answer does not list the selected identifiers, and any difference from the
  baseline is drift. It does not judge whether an edit weakens.
- **The tag is read from this checkout and must name the bound commit.** Only
  `refs/tags/` is read. A tag that is not here, or that names another commit
  here, is not the bound baseline.
- **A baseline holds `features/<name>/acceptance.feature`.** Selected behavior
  anywhere else is in no baseline and cannot be compared, which is not equal.
- **Another checkout is not this repository's to compare.** It has its own
  binding, and its own gate reads it.
- **No connection.** Nothing here contacts the graph or a Git host.
- **Messages hold identifiers, counts and codes.** Never a step, a title, a
  path or a commit.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import baseline_drift, baseline_tree, contract_check, evidence_report, tree_identity

EQUAL = "equal"
DRIFTED = "drifted"
TAG_NOT_HERE = "tag-not-here"
TAG_DIFFERS = "tag-differs"
OUTSIDE = "outside-baseline"
NOTHING_HERE = "nothing-here"
UNAVAILABLE = "unavailable"  # the comparison itself failed; the caller states it
#: A public contract: add, never rename.
CODES = (EQUAL, DRIFTED, TAG_NOT_HERE, TAG_DIFFERS, OUTSIDE, NOTHING_HERE, UNAVAILABLE)

_FEATURES = "features"
_LISTED = 10  # features named before the rest are counted


@dataclass(frozen=True)
class Comparison:
    code: str  # one of CODES
    detail: str

    @property
    def ok(self) -> bool:
        return self.code == EQUAL


def selected(contract: dict, target: Path, roots: dict[str, Path]) -> tuple[list[str], int]:
    """The features the contract selects in `target`, and how many of its
    references there lie outside what a baseline holds.

    A reference into a source checked out somewhere else is skipped.
    """
    here = Path(target).resolve()
    sources = {
        source.get("source_key"): source
        for source in contract.get("sources") or ()
        if isinstance(source, dict)
    }
    entries = list(contract.get("selected_behavior") or ())
    entries += list(contract.get("constraints") or ())
    names: set[str] = set()
    outside = 0
    for entry in entries:
        ref = entry.get("ref", "") if isinstance(entry, dict) else ""
        match = contract_check._REF.match(ref) if isinstance(ref, str) else None
        source = sources.get(match["source"]) if match else None
        root = roots.get(match["source"]) if match else None
        if source is None or root is None or Path(root).resolve() != here:
            continue
        path = contract_check._feature_file(here, source.get("path") or "", match["feature"])
        try:
            parts = path.relative_to(here).parts if path is not None else ()
        except ValueError:
            parts = ()
        if len(parts) == 3 and parts[0] == _FEATURES and parts[2] == evidence_report.DEFINITION:
            names.add(parts[1])
        else:
            outside += 1
    return sorted(names), outside


def compare(
    contract: dict, target: Path, roots: dict[str, Path], tag: str, commit: str
) -> Comparison:
    """Compare what the contract selects in `target` with the baseline `tag`,
    which the commitment binds at `commit`."""
    target = Path(target).resolve()
    names, outside = selected(contract, target, roots)
    if outside:
        return Comparison(
            OUTSIDE,
            f"{outside} selected reference(s) are not in "
            f"{_FEATURES}/<name>/{evidence_report.DEFINITION}, where a baseline holds a "
            f"definition, so baseline {tag} cannot vouch for them",
        )
    if not names:
        return Comparison(
            NOTHING_HERE,
            f"the contract selects no behavior in this checkout to compare with baseline {tag}",
        )
    try:
        held = tree_identity.tag_commit(target, tag)
    except tree_identity.Unavailable:
        return Comparison(
            TAG_NOT_HERE,
            f"baseline tag {tag} is not in this checkout, so the tree cannot be compared "
            f"with it; fetch the repository's tags",
        )
    if held != commit:
        return Comparison(
            TAG_DIFFERS,
            f"baseline tag {tag} names another commit in this checkout than the commitment binds",
        )
    assessment = baseline_drift.assess(
        {
            name: (
                baseline_tree.tree_files(target, name),
                baseline_tree.tag_files(target, held, name),
            )
            for name in names
        }
    )
    if assessment.equal:
        return Comparison(EQUAL, f"{len(names)} feature(s) equal baseline {tag}")
    drifted = assessment.drifted
    named = []
    for feature in drifted[:_LISTED]:
        found = assessment.of(feature)
        counts = [
            f"{sum(1 for d in found if d.code == code)} {code}"
            for code in baseline_drift.CODES
            if any(d.code == code for d in found)
        ]
        named.append(f"{feature} ({', '.join(counts)})")
    more = f" and {len(drifted) - _LISTED} more" if len(drifted) > _LISTED else ""
    return Comparison(
        DRIFTED,
        f"{len(drifted)} of {len(names)} feature(s) differ from baseline {tag}: "
        f"{'; '.join(named)}{more}. `govkit baseline check --baseline {tag}` names each "
        f"requirement",
    )
