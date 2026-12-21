# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""A feature's definition compared with its baseline, by identifier.

A baseline is the Git tag that marks the definitions a team agreed to build
(`baseline_tag.py`). A definition that changed after the tag has drifted:
results for it would be recorded against a definition the feature has left.

- **Pure.** A caller supplies the bytes of each file, from the tree and from
  the tag. Nothing here reads a file, runs Git or opens a connection.
- **By identifier.** A scenario or criterion is `added`, `revised` or
  `removed`. The identifiers and revision digests are the Product Definition
  Graph's, through `scenario_identity.py` and `criterion_identity.py`, which
  this module does not change.
- **Under a stated revision digest contract version.** Version 2 puts a
  governing `Background` in each scenario's digest; version 1 does not.
- **A criterion's digest is its whole file's,** as the graph holds it. Any
  change to `eval_criteria.yaml` revises every criterion in it.
- **It does not judge.** Whether an edit weakens or strengthens is a person's
  call. Any difference is drift.
- **Messages hold identifiers and codes.** Never a step, a title or a value.

Known limit: criteria in the data form have no identifiers, so a change to
them is not seen here.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from . import evidence_report, scenario_identity

ADDED = "added"
REVISED = "revised"
REMOVED = "removed"
UNREADABLE = "unreadable"
BASELINE_UNREADABLE = "baseline-unreadable"
#: A public contract: add, never rename. Also the order differences are listed in.
CODES = (ADDED, REVISED, REMOVED, UNREADABLE, BASELINE_UNREADABLE)

_LISTED = 50  # identifiers named for one feature before the rest are counted


@dataclass(frozen=True)
class Files:
    """One feature's definition files, from the tree or from the baseline.

    None is a file that is not there. `unreadable` is a file the caller found
    and would not read: a link, a file that is too large, or one Git could
    not give.
    """

    definition: bytes | None
    criteria: bytes | None
    unreadable: bool = False


@dataclass(frozen=True)
class Difference:
    feature: str
    code: str  # one of CODES
    requirement_id: str | None  # None when the feature could not be read
    kind: str | None  # "test" or "evaluation"


@dataclass(frozen=True)
class Assessment:
    digest_version: int
    features: tuple[str, ...]  # every feature compared, sorted
    differences: tuple[Difference, ...]

    @property
    def drifted(self) -> tuple[str, ...]:
        return tuple(sorted({difference.feature for difference in self.differences}))

    @property
    def equal(self) -> bool:
        return not self.differences

    def of(self, feature: str) -> tuple[Difference, ...]:
        return tuple(d for d in self.differences if d.feature == feature)


def index(
    feature: str,
    definition: bytes | None,
    criteria: bytes | None,
    digest_version: int = scenario_identity.CONTRACT_VERSION,
) -> dict[str, tuple[str, str]] | None:
    """One feature's requirements as its files state them.

    Each identifier maps to its kind and revision digest. None when a file is
    present and cannot be identified or has not passed the version 2
    handoff checks. A draft is never a verification baseline.
    A feature with neither file has no requirements.
    """
    held: dict[str, tuple[str, str]] = {}
    if definition is not None:
        try:
            scenarios = scenario_identity.read_scenarios(
                feature, definition, version=digest_version
            )
        except scenario_identity.IdentityError:
            return None
        held.update({s.id: ("test", s.revision_digest) for s in scenarios})
    if criteria is not None:
        listed = evidence_report.criteria_in(criteria, feature)
        if listed is None:
            return None
        held.update({c.id: ("evaluation", c.revision_digest) for c in listed})
    return held


def compare(
    feature: str,
    tree: Files,
    baseline: Files,
    digest_version: int = scenario_identity.CONTRACT_VERSION,
) -> tuple[Difference, ...]:
    """How `feature` in the tree differs from its baseline. Empty when it does not."""
    now = (
        None if tree.unreadable else index(feature, tree.definition, tree.criteria, digest_version)
    )
    was = (
        None
        if baseline.unreadable
        else index(feature, baseline.definition, baseline.criteria, digest_version)
    )
    if now is None:
        return (Difference(feature, UNREADABLE, None, None),)
    if was is None:
        return (Difference(feature, BASELINE_UNREADABLE, None, None),)
    found = []
    for identifier in sorted(set(now) | set(was)):
        if identifier not in was:
            found.append(Difference(feature, ADDED, identifier, now[identifier][0]))
        elif identifier not in now:
            found.append(Difference(feature, REMOVED, identifier, was[identifier][0]))
        elif now[identifier] != was[identifier]:
            found.append(Difference(feature, REVISED, identifier, now[identifier][0]))
    return tuple(sorted(found, key=lambda d: (CODES.index(d.code), d.requirement_id)))


def assess(
    features: Mapping[str, tuple[Files, Files]],
    digest_version: int = scenario_identity.CONTRACT_VERSION,
) -> Assessment:
    """Compare each feature's tree files with its baseline files.

    `features` maps a feature's name to its files in the tree and at the
    baseline, in that order.
    """
    names = tuple(sorted(features))
    differences = tuple(
        difference
        for name in names
        for difference in compare(name, *features[name], digest_version)
    )
    return Assessment(digest_version, names, differences)


def render(assessment: Assessment, tag: str, commit: str) -> str:
    """An account for a person. Identifiers and codes only."""
    drifted = assessment.drifted
    differs = (
        "none differs"
        if not drifted
        else f"{len(drifted)} differ{'s' if len(drifted) == 1 else ''}"
    )
    lines = [
        f"Baseline {tag} (commit {commit[:12]}): "
        f"{len(assessment.features)} feature(s) compared, {differs}."
    ]
    if not drifted:
        return lines[0]
    for feature in drifted:
        found = assessment.of(feature)
        counts = [
            f"{sum(1 for d in found if d.code == code)} {code}"
            for code in (ADDED, REVISED, REMOVED)
            if any(d.code == code for d in found)
        ]
        unread = [d.code for d in found if d.requirement_id is None]
        lines.append(f"  {feature}: {', '.join(counts + unread)}")
        named = [d for d in found if d.requirement_id is not None]
        lines += [f"    {d.code:<8} {d.requirement_id}" for d in named[:_LISTED]]
        if len(named) > _LISTED:
            lines.append(f"    and {len(named) - _LISTED} more")
    lines.append(f"Compared under revision digest contract version {assessment.digest_version}.")
    lines.append(
        "A definition that changed after the baseline needs a new baseline. "
        "A person tags it; GovKit creates no tag."
    )
    return "\n".join(lines)
