# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""A verification run for the Product Definition Graph, built offline.

The graph records what one build's tests and evaluations found, each result
bound to the exact revision it ran. `govkit evidence --feature` already holds
the same identifiers, digests and outcomes. This module projects those reports
into the request the graph accepts, and says what it left out and why.

Nothing here sends anything. The document's `request` is the only part that a
later step may send, and it holds identifiers, digests, kinds, outcomes, the
run's facts and, for an evaluation, the one measured score. It holds no title,
path or message.

The request also states the definition the build held: for each feature it
reports, every scenario and criterion by identifier, kind and revision digest,
with or without a result, and the revision digest contract version they were
computed under. The graph compares that statement with its baseline and
refuses the whole run when they differ, so a statement that is not the
baseline's is never built: its feature sends nothing.

The graph refuses a whole run when one result names a requirement its tagged
baseline does not hold, or holds at another revision. So each result is
compared with the baseline tag in this checkout first, and one that would be
refused is left out and listed. The graph still decides: what it indexed is
its own record, and this comparison is not that record.

A baseline keeps the revision digest contract version it was indexed under, so
the caller states it and every digest, the working tree's and the tag's, is
computed under that version. GovKit cannot observe it: only the graph knows.

An evaluation result that passed or failed carries its measurement when the
results files hold exactly one for it and the graph's bounds accept it. Any
other score travels as an outcome only and is listed with a reason: the graph
refuses a whole run for one measurement it does not accept, and accepts a
result without one.

A caller may give run records: what an agent reported about its own rounds of
work (`agent_runs.py`). For each feature a record names that the run sends a
result for, the request carries one agent run of codes and counts. It is
self-reported and never evidence: no result, reason or exit status here depends
on one. Without a record the document is what it was.

The constants below are copied from `discovery-engine`
(`src/engine/domain/verification.py` and `findings.py`). `CONTRACT_VERSION` is
the highest verification run contract this module follows: version 1 holds
outcomes only, version 2 accepts a measurement and version 3 requires the
stated definition. A document states the lowest version that accepts its
request. It is a different number from the
revision digest contract version.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from . import (
    agent_runs,
    baseline_drift,
    baseline_tree,
    evidence_record,
    evidence_report,
    scenario_identity,
    tree_identity,
)
from .evidence import Outcome
from .features import list_user_features
from .schema_validation import validate_document

KIND = "govkit.verification-run"
SCHEMA = "verification-run"
CONTRACT_VERSION = 3
MEASUREMENT_VERSION = 2  # the first contract version that accepts a measurement
DEFINITION_VERSION = 3  # the first contract version that takes, and requires, the definition
RESULT_BUDGET = 5000
DEFINITION_BUDGET = 5000  # requirements stated across every feature of one run
_NAMED = 50  # features named in the account before the rest are counted
ARTIFACT_REFERENCE_MAX = 2048
BUILD_REFERENCE_MAX = 2048
TAG_MAX = 255
RUN_REFERENCE = re.compile(r"[a-z][a-z0-9-]{0,31}:[A-Za-z0-9][A-Za-z0-9._/-]{0,127}")
COMMIT = re.compile(r"[0-9a-f]{40}")
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}")
OUTCOMES = ("passed", "failed", "skipped", "error")
KINDS = ("test", "evaluation")
METRIC = re.compile(r"[a-z][a-z0-9_]{2,63}")
# Units whose value the graph refuses below zero. A count must also be whole.
NON_NEGATIVE_UNITS = ("seconds", "minutes", "hours", "days", "count")
MEASURED_OUTCOMES = ("passed", "failed")

NOT_IN_BASELINE = "not-in-baseline"
REVISION_CHANGED = "revision-changed"
NO_RESULT = "no-result"
RESULTS_NOT_CURRENT = "results-not-current"
TREE_NOT_CLEAN = "tree-not-clean"
FEATURE_UNREADABLE = "feature-unreadable"
BASELINE_UNREADABLE = "baseline-unreadable"
SKIPS_UNMARKED = "skips-unmarked"
DEFINITION_CHANGED = "definition-changed"
# A public contract: add, never rename.
CODES = (
    NOT_IN_BASELINE,
    REVISION_CHANGED,
    NO_RESULT,
    RESULTS_NOT_CURRENT,
    TREE_NOT_CLEAN,
    FEATURE_UNREADABLE,
    BASELINE_UNREADABLE,
    SKIPS_UNMARKED,
    DEFINITION_CHANGED,
)
# How a requirement differs from its baseline. A public contract: add, never rename.
DRIFT_CODES = (baseline_drift.ADDED, baseline_drift.REVISED, baseline_drift.REMOVED)
SEVERAL_MEASUREMENTS = "several-measurements"
METRIC_OR_UNIT_NOT_STATED = "metric-or-unit-not-stated"
METRIC_NOT_ACCEPTED = "metric-not-accepted"
CURRENCY_NOT_STATED = "currency-not-stated"
VALUE_NOT_ACCEPTED = "value-not-accepted"
# Why a result is sent without its score. A public contract: add, never rename.
SCORE_CODES = (
    SEVERAL_MEASUREMENTS,
    METRIC_OR_UNIT_NOT_STATED,
    METRIC_NOT_ACCEPTED,
    CURRENCY_NOT_STATED,
    VALUE_NOT_ACCEPTED,
)
# 3 comes first: a feature drifted, whether or not another feature's results were built.
EXIT_BUILT, EXIT_NOTHING, EXIT_REFUSED, EXIT_DRIFTED = 0, 1, 2, 3

LIMITATIONS = (
    "The request is a projection of local result files. It is not proof that tests ran.",
    "The baseline was read from the tag in this checkout. The graph decides what it "
    "indexed and may still refuse the run.",
    "A feature whose scenarios or criteria differ from the baseline tag is left out whole. "
    "The comparison is by identifier and revision digest; it does not judge the change.",
    "The stated definition is what this checkout held when the results were recorded. "
    "The graph compares it with what it indexed and is not shown that the build held it.",
    "The baseline's revision digest contract version was stated by the caller, not read "
    "from the graph. A graph on verification run contract version 3 refuses a wrong one; "
    "an older graph refuses it only where it changes a digest that is sent.",
    "A score is included only for an evaluation result with exactly one measurement the "
    "graph accepts. A score that is left out is listed, and its outcome is still sent.",
    "A graph that reports verification run contract version 1 accepts no score, and one "
    "before version 3 takes no stated definition. What this one accepts is asked when the "
    "run is posted, not here.",
)
# Stated only in a document built with a run record.
AGENT_RUN_LIMITATION = (
    "An agent run is what an agent reported about its own rounds of work. GovKit did not "
    "check it, and it is not evidence that a test or a check ran."
)


class RunError(ValueError):
    """The run could not be built at all. The message holds no file content."""


@dataclass(frozen=True)
class Facts:
    """What the caller states about the run. GovKit cannot observe any of it."""

    run_reference: str
    repository: str
    baseline_tag: str
    build_reference: str
    artifact_reference: str
    digest_version: int = scenario_identity.CONTRACT_VERSION


def check_facts(
    *,
    run_reference: str,
    repository: str,
    baseline_tag: str,
    build_reference: str,
    artifact_reference: str,
    digest_version: int = scenario_identity.CONTRACT_VERSION,
) -> Facts:
    """The caller's facts, held to the rules the graph applies. Raises `RunError`."""
    build_reference = (build_reference or "").strip()
    artifact_reference = (artifact_reference or "").strip()
    if type(digest_version) is not int or digest_version not in scenario_identity.CONTRACT_VERSIONS:
        raise RunError(
            "the revision digest contract version must be one of "
            + ", ".join(str(v) for v in scenario_identity.CONTRACT_VERSIONS)
        )
    if not RUN_REFERENCE.fullmatch(run_reference or ""):
        raise RunError(
            "the run reference must be `<system>:<run-id>`, such as `github:1234567890-1`"
        )
    if not REPOSITORY.fullmatch(repository or ""):
        raise RunError("the repository must be `owner/name`")
    if not baseline_tag or len(baseline_tag) > TAG_MAX:
        raise RunError("the baseline must be a tag name")
    if not build_reference or len(build_reference) > BUILD_REFERENCE_MAX:
        raise RunError("the build reference must name the CI run, by identifier or address")
    if not artifact_reference.startswith("https://") or (
        len(artifact_reference) > ARTIFACT_REFERENCE_MAX
        or any(c.isspace() for c in artifact_reference)
    ):
        raise RunError(
            f"the artifact link must be an https:// address of at most "
            f"{ARTIFACT_REFERENCE_MAX} characters"
        )
    # The graph registers a repository in lower case and matches it exactly, while
    # a Git host compares the name without case.
    return Facts(
        run_reference,
        repository.lower(),
        baseline_tag,
        build_reference,
        artifact_reference,
        digest_version,
    )


def baseline_of(
    feature: str,
    definition: bytes | None,
    criteria: bytes | None,
    digest_version: int = scenario_identity.CONTRACT_VERSION,
) -> dict | None:
    """One feature's requirements as its baseline files state them.

    Each identifier maps to its kind and revision digest, computed under the
    contract version the baseline was indexed with. None when a file is
    present and cannot be identified, where the graph would not have indexed
    the feature. A feature the baseline lacks has no requirements.

    The index is `baseline_drift.index`, so a run and `govkit baseline check`
    read a baseline the same way.
    """
    return baseline_drift.index(feature, definition, criteria, digest_version)


def _feature_reason(report: Mapping, record: Mapping | None) -> str | None:
    """Why none of a feature's results can be sent, or None when each is judged alone."""
    state = report["provenance"]["state"]
    if state == evidence_record.NOT_CHECKED:
        # The report stopped before its results were checked against the record,
        # or no result file was read and there is nothing that could be sent.
        return FEATURE_UNREADABLE if report["outcome"] == Outcome.ERROR.value else None
    if state != evidence_record.CURRENT or record is None:
        return RESULTS_NOT_CURRENT
    if not record.get("clean"):
        return TREE_NOT_CLEAN
    return None


def project(
    reports: Sequence[Mapping],
    baselines: Mapping[str, dict | None],
    facts: Facts,
    record: Mapping | None,
    drift: Sequence[baseline_drift.Difference] = (),
    run_records: Sequence[Mapping] | None = None,
) -> dict:
    """The verification-run document for these evidence reports. Raises `RunError`.

    Pure. `baselines` maps a feature's name to `baseline_of` for it; `record`
    is the evidence record the reports were checked against, or None. `drift`
    is every requirement added, revised or removed since the baseline: a
    feature it names sends nothing.

    Each feature that sends a result is stated whole, from its report: every
    requirement, with or without a result. A statement that is not the
    baseline's would have the graph refuse the run, so its feature sends
    nothing, whether or not `drift` names it.

    `run_records` are validated run records, or None when the caller gave
    none. They add agent runs for the features that send a result and change
    nothing else in the request.
    """
    drift = [d for d in drift if d.code in DRIFT_CODES]
    drifted = {d.feature for d in drift}
    results: list[dict] = []
    left_out: list[dict] = []
    scores_left_out: list[dict] = []
    features: list[dict] = []
    definition: list[dict] = []

    def leave(feature: str, reason: str, result: Mapping | None = None) -> None:
        left_out.append(
            {
                "feature": feature,
                "requirement_id": result["requirement_id"] if result else None,
                "kind": result["kind"] if result else None,
                "reason": reason,
            }
        )

    for report in sorted(reports, key=lambda r: r["feature"]["name"]):
        name = report["feature"]["name"]
        stated = report.get("revision_digest_contract_version", facts.digest_version)
        if stated != facts.digest_version:
            raise RunError(
                "a report's digests were computed under another revision digest contract "
                "version than the baseline's"
            )
        before = len(results), len(left_out)
        # The definition is judged before the results: results for a definition
        # the baseline does not hold are not the baseline's results.
        reason = DEFINITION_CHANGED if name in drifted else _feature_reason(report, record)
        if reason is not None:
            leave(name, reason)
        else:
            for result in report["results"]:
                found = _judge(result, report, baselines.get(name, {}))
                if found is None:
                    sent = {
                        "requirement_id": result["requirement_id"],
                        "revision_digest": result["revision_digest"],
                        "kind": result["kind"],
                        "result": result["outcome"],
                    }
                    measurement, why = _measurement(result)
                    if measurement is not None:
                        sent["measurement"] = measurement
                    elif why is not None:
                        scores_left_out.append(
                            {
                                "feature": name,
                                "requirement_id": result["requirement_id"],
                                "reason": why,
                            }
                        )
                    results.append(sent)
                else:
                    leave(name, found, result)
            if len(results) > before[0]:
                stated = _stated(report)
                if stated != baselines.get(name):
                    # Results were to be sent and the definition is not the baseline's.
                    del results[before[0] :], left_out[before[1] :]
                    scores_left_out[:] = [e for e in scores_left_out if e["feature"] != name]
                    leave(name, DEFINITION_CHANGED)
                else:
                    definition.append(
                        {
                            "feature_id": name,
                            "requirements": [
                                {"requirement_id": i, "kind": kind, "revision_digest": digest}
                                for i, (kind, digest) in sorted(stated.items())
                            ],
                        }
                    )
        features.append(
            {
                "name": name,
                "evidence": report["provenance"]["state"],
                "sent": len(results) - before[0],
                "left_out": len(left_out) - before[1],
            }
        )

    identifiers = [result["requirement_id"] for result in results]
    if len(set(identifiers)) != len(identifiers):
        raise RunError("two results name the same requirement; a run names each once")
    if len(results) > RESULT_BUDGET:
        raise RunError(
            f"the run would hold {len(results)} results; the graph accepts at most "
            f"{RESULT_BUDGET} in one run"
        )
    requirements = sum(len(stated["requirements"]) for stated in definition)
    if requirements > DEFINITION_BUDGET:
        raise RunError(
            f"the run would state {requirements} requirements; the graph accepts at most "
            f"{DEFINITION_BUDGET} in one run"
        )
    request = None
    if results:
        # Results are only sent from features whose record holds, so there is one.
        if record is None or not COMMIT.fullmatch(str(record.get("commit", ""))):
            raise RunError("the recorded commit is not a 40-character commit the graph accepts")
        request = {
            "run_reference": facts.run_reference,
            "repository": facts.repository,
            "baseline_tag": facts.baseline_tag,
            "build": {"commit": record["commit"], "ref": facts.build_reference},
            "executed_at": record["recorded_at"],
            "artifact_reference": facts.artifact_reference,
            "results": sorted(results, key=lambda result: result["requirement_id"]),
            "definition": definition,
            "revision_digest_contract_version": facts.digest_version,
        }
    runs: list[dict] = []
    runs_left_out: list[dict] = []
    if run_records is not None:
        try:
            runs, runs_left_out = agent_runs.project(
                run_records, {stated["feature_id"] for stated in definition} if request else ()
            )
        except agent_runs.RecordError as exc:
            raise RunError(str(exc)) from None
        if runs:
            request["agent_runs"] = runs
    left_out.sort(key=lambda entry: (entry["feature"], entry["requirement_id"] or ""))
    reasons = {code: sum(1 for entry in left_out if entry["reason"] == code) for code in CODES}
    scores_left_out.sort(key=lambda entry: (entry["feature"], entry["requirement_id"]))
    scored = sum(1 for result in results if "measurement" in result)
    document = {
        "schema_version": 1,
        "kind": KIND,
        # Every request states its definition, so every request needs version 3.
        "contract_version": DEFINITION_VERSION if request else 1,
        "revision_digest_contract_version": facts.digest_version,
        "request": request,
        "features": features,
        "left_out": left_out,
        "scores_left_out": scores_left_out,
        "drift": [
            {
                "feature": d.feature,
                "requirement_id": d.requirement_id,
                "kind": d.kind,
                "change": d.code,
            }
            for d in sorted(drift, key=lambda d: (d.feature, d.requirement_id))
        ],
        "summary": {
            "features": len(features),
            "sent": len(results),
            "left_out": len(left_out),
            "reasons": reasons,
            "scores": {
                "sent": scored,
                "left_out": len(scores_left_out),
                "reasons": {
                    code: sum(1 for entry in scores_left_out if entry["reason"] == code)
                    for code in SCORE_CODES
                },
            },
            "definition": {"features": len(definition), "requirements": requirements},
            "drift": {
                "features": len(drifted),
                "changes": {code: sum(1 for d in drift if d.code == code) for code in DRIFT_CODES},
            },
        },
        "limitations": list(LIMITATIONS),
    }
    if run_records is not None:
        document["agent_runs_left_out"] = runs_left_out
        document["summary"]["agent_runs"] = {
            "sent": len(runs),
            "rounds": sum(len(run["rounds"]) for run in runs),
            "left_out": len(runs_left_out),
            "reasons": {
                code: sum(1 for entry in runs_left_out if entry["reason"] == code)
                for code in agent_runs.CODES
            },
        }
        document["limitations"].append(AGENT_RUN_LIMITATION)
    validate_document(document, SCHEMA)
    return document


def _stated(report: Mapping) -> dict[str, tuple[str, str]]:
    """Every requirement a feature's report holds, by identifier: its kind and digest."""
    return {
        result["requirement_id"]: (result["kind"], result["revision_digest"])
        for result in report["results"]
    }


def _judge(result: Mapping, report: Mapping, baseline: dict | None) -> str | None:
    """Why one result is left out, or None when it is sent."""
    if result["outcome"] not in OUTCOMES:
        return NO_RESULT
    if report["provenance"]["state"] != evidence_record.CURRENT:
        return RESULTS_NOT_CURRENT
    if (
        result["kind"] == "test"
        and result["outcome"] == "passed"
        and any(source.get("unidentified_skipped") for source in report["sources"])
    ):
        # A result file counts skipped tests it does not mark, so a test that
        # looks passed may have been skipped. That is not sent as a pass.
        return SKIPS_UNMARKED
    if baseline is None:
        return BASELINE_UNREADABLE
    held = baseline.get(result["requirement_id"])
    if held is None or held[0] != result["kind"]:
        return NOT_IN_BASELINE
    if held[1] != result["revision_digest"]:
        return REVISION_CHANGED
    return None


def _measurement(result: Mapping) -> tuple[dict | None, str | None]:
    """The score one sent result carries, or why it carries none.

    (None, None) when there is no score to speak of: a test, an outcome the
    graph takes no measurement with, or no measurement at all. The bounds are
    the graph's (`measurement_violation`), so a score sent here is one it
    accepts, and the outcome already agrees with a declared target because
    the evidence report compared the same value the same way.
    """
    if result["kind"] != "evaluation" or result["outcome"] not in MEASURED_OUTCOMES:
        return None, None
    listed = result.get("measurements") or []
    if not listed:
        return None, None
    if len(listed) > 1:
        return None, SEVERAL_MEASUREMENTS
    (measured,) = listed
    metric, unit, value, n = (measured.get(key) for key in ("metric", "unit", "value", "n"))
    if not isinstance(metric, str) or not isinstance(unit, str):
        return None, METRIC_OR_UNIT_NOT_STATED
    if not METRIC.fullmatch(metric):
        return None, METRIC_NOT_ACCEPTED
    if unit == "currency":
        # The graph requires a currency code with this unit, and a results file states none.
        return None, CURRENCY_NOT_STATED
    if (
        isinstance(value, bool)
        or not isinstance(value, int | float)
        or not math.isfinite(value)
        or (unit in NON_NEGATIVE_UNITS and value < 0)
        or (unit == "count" and not float(value).is_integer())
    ):
        return None, VALUE_NOT_ACCEPTED
    measurement = {"metric": metric, "value": float(value), "unit": unit}
    # A JSON `50.0` is an integer to the results schema and a float here. The
    # graph takes a strict integer, so a whole number is sent as one.
    # An integer is never turned into a float: one too large for a float would raise.
    if isinstance(n, float) and math.isfinite(n) and n.is_integer():
        n = int(n)
    if type(n) is int and n >= 1:
        measurement["n"] = n
    return measurement, None


def exit_code(document: Mapping) -> int:
    """3 when a feature drifted, else 0 for a built request and 1 for nothing to send."""
    if document.get("drift"):
        return EXIT_DRIFTED
    return EXIT_BUILT if document["request"] is not None else EXIT_NOTHING


def build(
    target: Path,
    facts: Facts,
    *,
    observe=None,
    read: Callable[[str], bytes | None] | None = None,
    listed: Sequence[str] | None = None,
    run_records: Sequence[Mapping] | None = None,
) -> dict:
    """Read the target's features and its baseline tag, and project them. Raises `RunError`.

    `observe` identifies the working tree, `read(path)` returns the bytes a
    path under the target has at the baseline, or None, and `listed` names the
    features the baseline holds. All default to Git; a caller that gives
    `read` and no `listed` states that the baseline holds no other feature.
    `run_records` are run records already read with `agent_runs.load`.
    """
    target = Path(target).resolve()
    if read is None:
        try:
            commit = tree_identity.tag_commit(target, facts.baseline_tag)
            if listed is None:
                listed = baseline_tree.features_at(target, commit)
        except tree_identity.Unavailable as exc:
            raise RunError(f"the baseline cannot be read: {exc}") from None

        def read(path: str) -> bytes | None:
            return tree_identity.file_at(target, commit, path, evidence_report.MAX_DEFINITION_BYTES)

    # One reading of the record for every report and for the projection, so
    # no result is judged against one record and sent under another.
    loaded = evidence_record.load(target)
    record = loaded[0]
    names = [path.name for path in list_user_features(target / "features")]
    reports = [
        evidence_report.build_report(
            target, name, observe=observe, loaded=loaded, digest_version=facts.digest_version
        )
        for name in names
    ]
    baselines: dict[str, dict | None] = {}
    for report in reports:
        name = report["feature"]["name"]
        if not any(result["outcome"] in OUTCOMES for result in report["results"]):
            continue
        try:
            baselines[name] = baseline_of(
                name,
                read(f"features/{name}/{evidence_report.DEFINITION}"),
                read(f"features/{name}/{evidence_report.CRITERIA}"),
                facts.digest_version,
            )
        except tree_identity.Unavailable:
            baselines[name] = None
    drift = _drift(target, sorted({*names, *(listed or ())}), read, facts.digest_version)
    return project(reports, baselines, facts, record, drift, run_records)


def _drift(
    target: Path, names: Sequence[str], read: Callable[[str], bytes | None], digest_version: int
) -> tuple[baseline_drift.Difference, ...]:
    """Every requirement added, revised or removed since the baseline, for these features.

    Every feature is compared, whether or not it has a result: a scenario
    added since the baseline may have none. A side that cannot be read is not
    drift here; its feature keeps the reason it already had.
    """
    compared = {}
    for name in names:
        try:
            at_baseline = baseline_drift.Files(
                read(f"features/{name}/{evidence_report.DEFINITION}"),
                read(f"features/{name}/{evidence_report.CRITERIA}"),
            )
        except tree_identity.Unavailable:
            at_baseline = baseline_drift.Files(None, None, unreadable=True)
        compared[name] = (baseline_tree.tree_files(target, name), at_baseline)
    found = baseline_drift.assess(compared, digest_version).differences
    return tuple(d for d in found if d.code in DRIFT_CODES)


def render(document: Mapping) -> str:
    """A short account for a person. Lists counts, never a title or a path."""
    summary = document["summary"]
    lines = [
        f"Verification run: {summary['sent']} result(s) to send from "
        f"{summary['features']} feature(s); {summary['left_out']} left out."
    ]
    lines += [f"  {count} left out: {code}" for code, count in summary["reasons"].items() if count]
    scores = summary.get("scores")
    if scores and (scores["sent"] or scores["left_out"]):
        lines.append(
            f"  {scores['sent']} score(s) to send; {scores['left_out']} sent as an outcome only."
        )
        lines += [
            f"  {count} without a score: {code}"
            for code, count in scores["reasons"].items()
            if count
        ]
    stated = summary.get("definition")
    if stated and stated["features"]:
        lines.append(
            f"  The run states {stated['requirements']} requirement(s) of "
            f"{stated['features']} feature(s) as its definition."
        )
    carried = summary.get("agent_runs")
    if carried is not None:
        lines.append(
            f"  {carried['sent']} self-reported agent run(s) to send, "
            f"{carried['rounds']} round(s); {carried['left_out']} left out."
        )
        lines += [
            f"  {count} agent run(s) left out: {code}"
            for code, count in carried["reasons"].items()
            if count
        ]
    if document["request"] is None:
        lines.append("  Nothing can be sent.")
    drift = document.get("drift") or []
    if drift:
        tag = (document["request"] or {}).get("baseline_tag")
        names = sorted({entry["feature"] for entry in drift})
        lines.append(
            f"{len(names)} feature(s) changed since the baseline{f' {tag}' if tag else ''} "
            "and send nothing:"
        )
        for name in names[:_NAMED]:
            counts = [
                f"{sum(1 for e in drift if e['feature'] == name and e['change'] == code)} {code}"
                for code in DRIFT_CODES
                if any(e["feature"] == name and e["change"] == code for e in drift)
            ]
            lines.append(f"  {name}: {', '.join(counts)}")
        if len(names) > _NAMED:
            lines.append(f"  and {len(names) - _NAMED} more")
        lines.append(
            "A definition that changed after the baseline needs a new baseline before its "
            "results are sent. A person tags it; GovKit creates no tag."
        )
    return "\n".join(lines)
