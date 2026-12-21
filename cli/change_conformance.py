# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Actual-change conformance assembled from trusted policy and independent checks."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path, PurePosixPath

from . import (
    artifact_references,
    baseline_drift,
    baseline_tag,
    baseline_tree,
    evidence_report,
    feature_artifacts,
    feature_verdict,
)
from . import check_adapters as adapters
from .change_architecture import assess_architecture
from .change_defects import defect_check
from .change_policy import load_change_policy
from .check_models import (
    CheckContext,
    CheckOutcome,
    CheckSpec,
    Evidence,
    Execution,
    Finding,
    Identity,
    State,
)
from .check_runner import CheckRegistry, CheckReport, normalize, parse_report, run_checks
from .definition_change import assess as assess_definitions
from .definition_change import definition_paths
from .experiment_store import MAX_DOCUMENT_BYTES, RECORD_NAME, assess_feature
from .experiments import ERROR, parse_preflight_outcome
from .observation_policy import (
    ObservationBudget,
    capture_observation,
    load_observation_profile,
    parse_observation,
    policy_budget,
)
from .pack_loading import contained_file
from .pack_store import locked_check_requirements
from .project_settings import declares_delivery, project_settings
from .protected_change import assess as assess_protected
from .schema_validation import (
    DocumentError,
    canonical_json,
    content_digest,
    read_document,
    validate_document,
)
from .workflow_store import parse_workflow_plan, plan_request
from .workflows import SENSITIVE, NormalizedRequest, RequestPlan, _covers


@dataclass(frozen=True)
class ChangeReport:
    change: dict
    plan: RequestPlan
    checks: CheckReport
    # Set only when a feature was selected. Neither is part of `document`.
    evidence: dict | None = None
    verdict: dict | None = None
    # Set only when every touched feature was judged: one (evidence, verdict)
    # pair for each, in name order. Not part of `document`.
    answers: tuple | None = None

    @property
    def exit_code(self):
        return self.checks.exit_code

    @property
    def state(self):
        return self.checks.state

    @property
    def document(self):
        return {
            "schema_version": 2 if "observation" in self.change else 1,
            "kind": "change-results",
            "change": self.change,
            "plan": self.plan.document,
            "checks": self.checks.to_document(),
            "state": self.state.value,
            "exit_code": self.exit_code,
            "limitations": [
                "Policy checkout, accepted intent and Git base must be selected by a trusted caller; local records are not authenticated approval.",
                "Git-visible working-tree observations are bounded and are not a filesystem transaction. Ignored untracked files and unconfigured semantic controls are unmeasured.",
                "I04 engine limitations apply to the nested check execution; this outer record adds actual-change routing. No consolidated maintenance assessment is performed.",
            ],
        }

    def to_json(self):
        return canonical_json(self.document)


def load_change_report(path: Path) -> ChangeReport:
    return parse_change_report(read_document(path))


def parse_change_report(document: dict) -> ChangeReport:
    validate_document(document, "change-results")
    result = ChangeReport(
        document["change"], parse_workflow_plan(document["plan"]), parse_report(document["checks"])
    )
    if document["schema_version"] == 2:
        budget = parse_observation(result.change["observation"])
        reference = (
            result.plan.document["inputs"]["profile"]["policy"]
            .get("conformance", {})
            .get("reference")
        )
        evidence = next(
            (e for e in result.plan.document["evidence"] if e["source"] == reference), {}
        )
        if budget.source_state == "accepted" and budget.source_digest != evidence.get("digest"):
            raise DocumentError("Observation source differs from the accepted plan evidence")
        if budget.source_state == "default" and reference is not None:
            raise DocumentError("Default observation budget cannot discard declared conformance")
        if budget.source_state == "unavailable" and result.change["complete"]:
            raise DocumentError("Unavailable conformance policy cannot establish complete scope")
    if (
        result.checks.identity.change_digest
        != content_digest(canonical_json(result.change).encode())
        or result.checks.identity.profile_digest
        != result.plan.document["identity"]["profile_digest"]
        or result.checks.identity.resolution_digest != result.plan.identity
        or result.checks.identity.pack_lock_digest
        != result.plan.document["identity"]["lock_digest"]
        or result.checks.identity.revision != result.change["revision"]
        or result.checks.identity.dirty_digest != result.change["tree_digest"]
        or result.document != document
    ):
        raise DocumentError("Change report identities/outcomes do not match their recorded inputs")
    return result


_VERDICT_LIMITATIONS = [
    "The state is derived from the evidence report and the change results held here; both keep their own limitations.",
    "A result file and its record are observations and do not prove that the tests ran. A state computed in a working tree is a stop condition, not a gate; the run that counts is CI on a clean checkout.",
    "Reaching done is not review, merge authorization or a release decision.",
]


def feature_verdict_document(report: ChangeReport) -> dict:
    """The answer for the selected feature, with both reports it was derived from."""
    if report.verdict is None:
        raise ValueError("A feature answer needs --feature")
    document = {
        "schema_version": 1,
        "kind": "govkit.feature-verdict",
        **report.verdict,
        "evidence": report.evidence,
        "change": report.document,
        "limitations": _VERDICT_LIMITATIONS,
    }
    validate_document(document, "feature-verdict")
    return document


# A check that belongs to one feature of several: `<check>[<feature>]`.
_SCOPED = re.compile(
    r"^(evidence:feature|feature:[^\[\]]+|baseline:definition)\[(.+)\]$", re.DOTALL
)


def _scope(feature: str | None) -> str:
    return "" if feature is None else f"[{feature}]"


def _verdict(evidence: dict, checks: CheckReport, scoped: str | None = None) -> dict:
    """The answer for one feature. `scoped` names it when several were judged:
    its own checks carry its name, and another feature's checks are left out."""
    mine = []
    for r in checks.results:
        owner = _SCOPED.match(r.spec.id)
        if owner and owner.group(2) != scoped:
            continue
        mine.append(
            feature_verdict.Check(
                r.spec.id,
                r.spec.required,
                r.outcome.state.value,
                r.outcome.execution is Execution.ERROR,
            )
        )
    return feature_verdict.decide(
        evidence, mine, evidence_check=feature_verdict.EVIDENCE_CHECK + _scope(scoped)
    )


def _follows(evidence: dict, checks: CheckReport, scoped: str | None = None) -> None:
    """Refuse evidence that is not the report the change results checked."""
    validate_document(evidence, evidence_report.SCHEMA)
    identifier = feature_verdict.EVIDENCE_CHECK + _scope(scoped)
    digest = content_digest(canonical_json(evidence).encode())
    checked = [r for r in checks.results if r.spec.id == identifier]
    if not checked or [e.digest for e in checked[0].outcome.evidence] != [digest]:
        raise DocumentError("The evidence is not the report the change results checked")
    expected = normalize(_evidence_check(evidence)(None))
    if not checked[0].spec.required or checked[0].outcome.state is not expected.state:
        raise DocumentError("The recorded evidence check does not follow from the evidence")


def parse_feature_verdict(document: dict) -> dict:
    """Validate a saved answer and recompute it from the reports it holds."""
    validate_document(document, "feature-verdict")
    change = parse_change_report(document["change"])
    # Validated first: the outer schema does not describe the evidence itself.
    _follows(document["evidence"], change.checks)
    if document["evidence"]["feature"]["name"] != document["feature"]:
        raise DocumentError("The answer names a different feature from its evidence")
    replayed = {
        "schema_version": 1,
        "kind": "govkit.feature-verdict",
        **_verdict(document["evidence"], change.checks),
        "evidence": document["evidence"],
        "change": change.document,
        "limitations": _VERDICT_LIMITATIONS,
    }
    if replayed != document:
        raise DocumentError("The answer does not follow from the reports it holds")
    return document


def feature_verdicts_document(report: ChangeReport) -> dict:
    """One answer for each feature the change touches, with the change results once."""
    if report.answers is None:
        raise ValueError("Feature answers need a run that judged the touched features")
    document = {
        "schema_version": 1,
        "kind": "govkit.feature-verdicts",
        "features": [{**verdict, "evidence": evidence} for evidence, verdict in report.answers],
        "change": report.document,
        "limitations": _VERDICT_LIMITATIONS,
    }
    validate_document(document, "feature-verdicts")
    return document


def parse_feature_verdicts(document: dict) -> dict:
    """Validate saved answers and recompute each from the reports the document holds."""
    validate_document(document, "feature-verdicts")
    change = parse_change_report(document["change"])
    names = [answer["feature"] for answer in document["features"]]
    judged = sorted({m.group(2) for r in change.checks.results if (m := _SCOPED.match(r.spec.id))})
    if names != judged:
        raise DocumentError("The answers do not cover the features the change results judged")
    features = []
    for answer in document["features"]:
        evidence = answer["evidence"]
        _follows(evidence, change.checks, answer["feature"])
        if evidence["feature"]["name"] != answer["feature"]:
            raise DocumentError("An answer names a different feature from its evidence")
        features.append(
            {**_verdict(evidence, change.checks, answer["feature"]), "evidence": evidence}
        )
    replayed = {
        "schema_version": 1,
        "kind": "govkit.feature-verdicts",
        "features": features,
        "change": change.document,
        "limitations": _VERDICT_LIMITATIONS,
    }
    if replayed != document:
        raise DocumentError("The answers do not follow from the reports the document holds")
    return document


_EVIDENCE_LIMITATION = (
    "Reads the result files found in the checkout and the record that ties them to the "
    "commit and working tree. Neither proves that the tests ran or what a test asserts."
)


def _evidence_check(evidence: dict):
    """The feature's evidence report as a check. The report is read before any check runs."""
    feature = evidence["feature"]["name"]
    proof = (
        Evidence(
            "evidence:" + feature,
            (f"features/{feature}",),
            "results-bound-to-definition",
            "local-check",
            content_digest(canonical_json(evidence).encode()),
            (_EVIDENCE_LIMITATION,),
        ),
    )
    findings = tuple(
        Finding(
            reason["code"],
            "error" if reason["code"] == "result-failed" else "warning",
            "evidence",
            reason["message"],
            reason["action"],
            evidence["feature"]["definition"],
            proof,
        )
        for reason in feature_verdict.decide(evidence, ())["reasons"]
    )
    state = {"PASS": State.PASS, "FAIL": State.FAIL}.get(evidence["outcome"], State.UNKNOWN)
    summary = f"{feature}: {evidence['outcome']}; {evidence['detail']}"
    return lambda _: CheckOutcome(state, Execution.EXECUTED, summary, findings, proof)


def _outcome(state, summary, proof, *, code=None, location=None):
    findings = (
        ()
        if code is None
        else (
            Finding(
                code,
                "error" if state is State.FAIL else "info" if state is State.PASS else "warning",
                "change",
                summary,
                "Resolve the decision/evidence and rerun conformance.",
                location,
                proof,
            ),
        )
    )
    return CheckOutcome(state, Execution.EXECUTED, summary, findings, proof)


def _command_check(command, selected):
    cached = []

    def check(context):
        if cached:
            return cached[0]
        if command["id"] not in selected:
            return CheckOutcome(
                State.SKIPPED,
                Execution.NOT_RUN,
                "Configured command needs explicit execution opt-in",
            )
        argv = [sys.executable if a == "{python}" else a for a in command["argv"]]
        try:
            result = subprocess.run(
                argv,
                cwd=context.target,
                capture_output=True,
                check=False,
                timeout=command["timeout_seconds"],
                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            )
        except (OSError, subprocess.SubprocessError):
            outcome = CheckOutcome(
                State.UNKNOWN,
                Execution.ERROR,
                "Configured command was unavailable or did not complete; no test verdict is known",
            )
            cached.append(outcome)
            return outcome
        proof = Evidence(
            "command:" + command["id"],
            (".",),
            "trusted-command-exit",
            "tool-execution",
            content_digest(
                canonical_json(
                    {
                        "argv": command["argv"],
                        "exit_code": result.returncode,
                        "stdout": content_digest(result.stdout),
                        "stderr": content_digest(result.stderr),
                    }
                ).encode()
            ),
            (
                "Explicitly opted-in trusted command; not sandboxed. Only its measured behavior is evidenced.",
            ),
        )
        outcome = _outcome(
            State.UNKNOWN
            if result.returncode < 0
            else State.PASS
            if result.returncode == 0
            else State.FAIL,
            f"Configured command exited {result.returncode}",
            (proof,),
        )
        cached.append(outcome)
        return outcome

    return check


_RECORD_LIMITATION = "Validates experiment records and their bound digests; does not authenticate execution or results."
# A declared preflight outcome that withholds planning approval.
_PREFLIGHT_STATES = {"experiment-required": State.UNKNOWN, "adr-required": State.UNKNOWN}


def _experiment_check(request, context, proof):
    """Assess each referenced record in the change checkout (ADR 0020, KD-4)."""
    references = sorted(
        {r["reference"] for r in request.document["references"] if r["kind"] == "experiment"}
    )
    if not references:
        return _outcome(
            State.UNKNOWN,
            "No experiment records are referenced",
            proof,
            code="unconfigured-artifact",
        )
    observed = context.identity.observed_at
    now = datetime.fromisoformat(observed) if observed else None
    findings, evidence, states = [], [], set()
    for reference in references:
        relative = PurePosixPath(reference)
        try:
            if relative.name != RECORD_NAME or len(relative.parts) < 2:
                raise ValueError(f"Reference must name a <feature>/{RECORD_NAME} record")
            path = contained_file(context.target, reference)
            with path.open("rb") as stream:
                content = stream.read(MAX_DOCUMENT_BYTES + 1)
            if len(content) > MAX_DOCUMENT_BYTES:
                raise ValueError("Experiment record exceeds the observation byte limit")
            assessed = assess_feature(
                context.target, context.target / relative.parent.as_posix(), now=now
            )
        except (OSError, ValueError) as exc:
            states.add(State.FAIL)
            findings.append(
                Finding(
                    "missing-artifact",
                    "error",
                    "change",
                    f"{reference}: {exc}",
                    "Commit the referenced experiment record and rerun conformance.",
                    reference,
                )
            )
            continue
        evidence.append(
            Evidence(
                reference,
                (reference,),
                "experiment-assessment",
                "local-check",
                content_digest(content),
                (_RECORD_LIMITATION,),
            )
        )
        for finding in assessed.assessment.findings:
            failed = finding.severity == ERROR
            states.add(State.FAIL if failed else State.UNKNOWN)
            findings.append(
                Finding(
                    finding.code,
                    "error" if failed else "warning",
                    "change",
                    finding.message,
                    "Reassess or rerun the experiment, record the result, and rerun conformance.",
                    finding.record or reference,
                )
            )
    state = (
        State.FAIL
        if State.FAIL in states
        else State.UNKNOWN
        if State.UNKNOWN in states
        else State.PASS
    )
    summary = {
        State.FAIL: "Experiment records are missing, invalid, contradictory or stale",
        State.UNKNOWN: "Experiment work is outstanding or its evidence cannot be verified",
        State.PASS: "Referenced experiment records are consistent and current",
    }[state]
    return CheckOutcome(
        state, Execution.EXECUTED, summary, tuple(findings), tuple(evidence) or proof
    )


def _preflight_state(content: bytes) -> tuple[State, str | None]:
    """Honor a declared preflight_outcome block; an absent block changes nothing."""
    try:
        outcome = parse_preflight_outcome(content.decode("utf-8"))
    except (UnicodeError, DocumentError) as exc:
        return State.FAIL, f"invalid preflight outcome: {exc}"
    if outcome is None or outcome["status"] == "approved-for-planning":
        return State.PASS, None
    if outcome["status"] == "blocked":
        return State.FAIL, "preflight outcome is blocked"
    return _PREFLIGHT_STATES[outcome["status"]], f"preflight outcome is {outcome['status']}"


def _artifact_check(identifier, references, request, proof, test_check, unresolved=False):
    def check(context):
        if identifier == "experiment-record":
            return _experiment_check(request, context, proof)
        if identifier == "change-record":
            return _outcome(
                State.PASS,
                "Normalized local intent retains summary, acceptance, scope and sources",
                proof,
            )
        if identifier == "test-evidence":
            return (
                test_check(context)
                if test_check
                else CheckOutcome(
                    State.UNKNOWN,
                    Execution.NOT_RUN,
                    "No independent project-test provider is configured",
                )
            )
        if unresolved:
            # Never read as absent, and never a pass on the other references.
            return _outcome(
                State.UNKNOWN,
                f"{identifier}: a reference names {artifact_references.PLACEHOLDER} and no "
                "feature is judged; select a feature",
                proof,
                code=artifact_references.NOT_SELECTED,
            )
        if not references:
            return _outcome(
                State.UNKNOWN,
                f"No accepted references configured for {identifier}",
                proof,
                code="unconfigured-artifact",
            )
        evidence, missing, withheld = [], [], {}
        for reference in references:
            try:
                path = contained_file(context.target, reference)
                with path.open("rb") as stream:
                    content = stream.read(65537)
                if not content.strip() or len(content) > 65536:
                    raise ValueError("Unavailable artifact")
                if identifier == "architecture-preflight":
                    state, reason = _preflight_state(content)
                    if reason:
                        withheld[reference] = (state, reason)
                evidence.append(
                    Evidence(
                        reference,
                        (reference,),
                        "nonempty-artifact",
                        "local-check",
                        content_digest(content),
                        ("Presence and bytes only; semantic acceptance/approval is not inferred.",),
                    )
                )
            except (OSError, ValueError):
                missing.append(reference)
        if withheld and not missing:
            states = {state for state, _ in withheld.values()}
            return _outcome(
                State.FAIL if State.FAIL in states else State.UNKNOWN,
                f"{identifier}: "
                + "; ".join(f"{ref}: {reason}" for ref, (_, reason) in sorted(withheld.items())),
                tuple(evidence) or proof,
                code="preflight-outcome",
            )
        return _outcome(
            State.FAIL if missing else State.PASS,
            f"{identifier}: "
            + (
                "missing/unreadable/unsafe references: " + ", ".join(missing)
                if missing
                else "configured local references present"
            ),
            tuple(evidence) or proof,
            code="missing-artifact" if missing else None,
        )

    return check


_DEFINITION_ACTION = (
    "A person must confirm the change to the definition. Restore what was removed "
    "or altered, or have the changed definition accepted, and rerun conformance."
)


def _definition_check(change, proof):
    """Compare each changed feature definition with its content at the base."""
    if not change.complete:
        return _outcome(
            State.UNKNOWN,
            "The change could not be captured completely, so definitions were not compared",
            proof,
            code="incomplete-scope",
        )
    assessed = assess_definitions(change.base_files, change.files, change.paths)
    findings = tuple(
        Finding(f.code, "error", "change", f.message, _DEFINITION_ACTION, f.path, proof)
        for f in assessed.findings
    ) + tuple(
        Finding("definition-not-compared", "warning", "change", reason, _DEFINITION_ACTION,
                None, proof)
        for reason in assessed.unknown
    )  # fmt: skip
    count = len(definition_paths(change.paths))
    files = f"{count} definition file{'' if count == 1 else 's'}"
    if assessed.findings:
        state = State.FAIL
        summary = f"{len(assessed.findings)} existing requirement(s) removed or altered in {files}"
    elif assessed.unknown:
        state, summary = State.UNKNOWN, f"{len(assessed.unknown)} of {files} could not be compared"
    else:
        state = State.PASS
        summary = f"{files} changed; nothing that existed at the base was removed or altered"
    return CheckOutcome(state, Execution.EXECUTED, summary, findings, proof)


_BASELINE_ACTION = (
    "A person must tag a new baseline for this definition, or it must be restored. "
    "GovKit creates no tag."
)
_BASELINE_NAMED = 50  # requirements named in one outcome before the rest are counted


def _baseline_check(target, feature, baseline, trouble, proof):
    """Compare one feature's definition in the tree with the same files at the baseline tag.

    `baseline` is the resolved tag, or None when `trouble` says why a tag that
    exists could not be chosen. Any difference fails: an addition too, because
    results are counted against the baseline. Identifiers and codes only.
    """

    def check(_):
        if baseline is None:
            return _outcome(
                State.UNKNOWN,
                f"The baseline could not be chosen: {trouble}",
                proof,
                code=trouble.code,
            )
        found = baseline_drift.compare(
            feature,
            baseline_tree.tree_files(target, feature),
            baseline_tree.tag_files(target, baseline.commit, feature),
        )
        location = f"features/{feature}"
        unread = [d.code for d in found if d.requirement_id is None]
        if unread:
            return _outcome(
                State.UNKNOWN,
                f"{feature} could not be compared with baseline {baseline.tag}: {unread[0]}",
                proof,
                code=unread[0],
                location=location,
            )
        if not found:
            return _outcome(State.PASS, f"{feature} equals baseline {baseline.tag}", proof)
        counts = ", ".join(
            f"{sum(1 for d in found if d.code == code)} {code}"
            for code in (baseline_drift.ADDED, baseline_drift.REVISED, baseline_drift.REMOVED)
            if any(d.code == code for d in found)
        )
        findings = tuple(
            Finding(
                d.code,
                "error",
                "change",
                f"{d.code} since baseline {baseline.tag}: {d.requirement_id}",
                _BASELINE_ACTION,
                location,
                proof,
            )
            for d in found[:_BASELINE_NAMED]
        )
        if len(found) > _BASELINE_NAMED:
            findings += (
                Finding(
                    "not-listed",
                    "error",
                    "change",
                    f"{len(found) - _BASELINE_NAMED} more since baseline {baseline.tag} not "
                    f"listed: at most {_BASELINE_NAMED} are named. Compare {location} with "
                    "the tag in Git to see the rest",
                    _BASELINE_ACTION,
                    location,
                    proof,
                ),
            )
        return CheckOutcome(
            State.FAIL,
            Execution.EXECUTED,
            f"{feature} differs from baseline {baseline.tag}: {counts}",
            findings,
            proof,
        )

    return check


_PROTECTED_ACTION = (
    "A person must confirm the change to a protected file. Restore it, or have "
    "the change accepted, and rerun conformance."
)


def _protected_check(declared, change, proof):
    """Compare each changed test and protected file with its content at the base."""
    if not change.complete:
        return _outcome(
            State.UNKNOWN,
            "The change could not be captured completely, so protected files were not compared",
            proof,
            code="incomplete-scope",
        )
    assessed = assess_protected(
        declared,
        change.base_files,
        change.files,
        change.paths,
        base_modes=change.base_file_modes,
        modes=change.file_modes,
    )
    findings = tuple(
        Finding(f.code, "error", "change", f.message, _PROTECTED_ACTION, f.path, proof)
        for f in assessed.findings
    )
    if findings:
        state, summary = State.FAIL, f"{len(findings)} protected file finding(s)"
    else:
        count = len(assessed.checked)
        state = State.PASS
        summary = (
            f"{count} changed file{'' if count == 1 else 's'} under the declared paths; "
            "no existing test lost a line, no protected file changed and no escape marker was added"
        )
    return CheckOutcome(state, Execution.EXECUTED, summary, findings, proof)


def inspect_change(
    target: Path,
    request: NormalizedRequest,
    *,
    base: str,
    policy_target: Path,
    previous: RequestPlan | None = None,
    observed_at: str | None = None,
    execute_checks=(),
    pack_arguments=None,
    allow_inapplicable_checks=False,
    policy_guard=None,
    feature: str | None = None,
    changed_features: bool = False,
    baseline: str | None = None,
) -> ChangeReport:
    """Inspect without writes by default. Execution is explicit, trusted, unsandboxed.

    Use a separately controlled policy checkout, never policy edited by the change.
    Both local and CI callers supply that checkout, accepted intent and base.
    Reusable pipelines may supply a configured execution allowlist; intersect it
    with requirements only after resolving trusted policy and actual changes.

    `feature` adds that feature's evidence as a required check and an answer
    (`verdict`) to the report. The evidence is read before any check runs, so a
    command executed here cannot supply the results it is judged by.

    `changed_features` does the same for every feature directory the captured
    change touches, with each feature's checks named `<check>[<feature>]` and
    one answer for each in `answers`. A caller cannot narrow that selection.

    A judged feature's definition is also compared with the baseline tag: the
    nearest `baseline/*` tag behind the judged commit, or the tag `baseline`
    names. A repository with no such tag, and no stated one, gets no such
    check and is judged as before.
    """
    target, policy_target = target.absolute(), policy_target.absolute()
    if target.resolve().is_relative_to(
        policy_target.resolve()
    ) or policy_target.resolve().is_relative_to(target.resolve()):
        raise ValueError(
            "Policy target must be a separate trusted checkout outside the change target"
        )
    if observed_at is not None:
        try:
            if not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-](?:[01]\d|2[0-3]):[0-5]\d)",
                observed_at,
            ):
                raise ValueError("Invalid timestamp syntax")
            observed_at = datetime.fromisoformat(
                observed_at.upper().replace("Z", "+00:00")
            ).isoformat()
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "Observation time must be an RFC 3339 timestamp with a timezone"
            ) from exc
    profile = load_observation_profile(policy_target)
    if declares_delivery(profile):
        # Determine obligations from the trusted checkout, never from the change.
        settings = project_settings(policy_target)
        if not settings.profile or settings.profile.digest != profile.digest:
            raise ValueError("Reconcile the trusted delivery profile before checking changes")
    policy_error, policy_digest = False, None
    try:
        policy, policy_digest = load_change_policy(policy_target, profile)
    except (OSError, ValueError):
        policy_error = True
        policy = {"impact_rules": [], "commands": [], "artifacts": [], "constraints": []}
    if not policy_error:
        budget = policy_budget(policy, policy_digest)
    elif "conformance" not in profile.document["policy"]:
        budget = ObservationBudget()
    else:
        budget = ObservationBudget(source_state="unavailable")
    if policy_guard is not None and policy_guard() != budget:
        raise DocumentError("Observation policy differs from the admitted budget")
    change = capture_observation(target, base, budget)
    # Read after the capture, so the closing stability check covers the tree the
    # evidence was tied to, and before any check runs. An unknown feature raises.
    if feature is not None and changed_features:
        raise ValueError("Select one feature or every touched feature, not both")

    def read(name):
        if not (target / "features" / name).resolve().is_relative_to(target.resolve()):
            raise ValueError("The selected feature is outside the target checkout")
        return evidence_report.build_report(target, name)

    # (feature, the name its checks carry, its evidence report)
    judged = []
    if feature is not None:
        judged = [(feature, None, read(feature))]
    elif changed_features:
        touched = evidence_report.changed_features(target, base, paths=change.paths)
        judged = [(name, name, read(name)) for name in touched.present]
    if baseline is not None and not judged:
        raise ValueError("A baseline is compared for a judged feature; select a feature")
    against, trouble = None, None
    if judged:
        try:
            against = baseline_tag.resolve(target, baseline)
            if baseline is None:
                # A cut-off parent may hide a second nearest tag: one is not chosen for it.
                trouble = baseline_tag.hidden_by_shallow(target)
                against = None if trouble else against
        except baseline_tag.BaselineError as exc:
            if baseline is not None:
                raise ValueError(f"The stated baseline cannot be used: {exc}") from None
            # No tag is the usual case and adds nothing. A tag that exists and
            # cannot be chosen is reported, never read as no baseline: that
            # includes a tag a shallow clone holds and cannot place in its history.
            trouble = exc
            if exc.code == baseline_tag.NO_BASELINE:
                trouble = baseline_tag.hidden_by_shallow(target)
    impacts, unclassified = {}, []
    for path in change.paths:
        matched = [r for r in policy["impact_rules"] if any(_covers(p, path) for p in r["paths"])]
        if not matched:
            unclassified.append(path)
        for rule in matched:
            impacts.update(rule["impacts"])
    if unclassified or not change.complete:
        impacts = {**dict.fromkeys((*SENSITIVE, "llm", "mcp")), **impacts}
    observed = {"schema_version": 1, "paths": list(change.paths[:256]), "impacts": impacts}
    plan = plan_request(policy_target, request, observed_scope=observed, previous=previous)
    config_ref = profile.document["policy"].get("conformance", {}).get("reference")
    config_evidence = next((e for e in plan.document["evidence"] if e["source"] == config_ref), {})
    policy_error = (
        policy_error
        or profile.digest != plan.document["identity"]["profile_digest"]
        or config_evidence.get("digest") != policy_digest
    )
    proof = (
        Evidence(
            "git:" + (change.base or base),
            change.paths or (".",),
            "base-to-git-visible-worktree",
            "local-check" if change.complete else "unverified-artifact",
            change.digest,
            (
                "Includes staged, unstaged and untracked nonignored files. Renames are add/delete. Bounded snapshot; concurrent edits require a rerun.",
            ),
        ),
    )
    identity = Identity(
        profile.repository.id,
        revision=change.revision,
        dirty_digest=change.document["tree_digest"],
        profile_digest=profile.digest,
        resolution_digest=plan.identity,
        pack_lock_digest=plan.document["identity"]["lock_digest"],
        change_digest=change.digest,
        observed_at=observed_at,
    )
    context = CheckContext(target, identity, tuple(execute_checks), pack_arguments or {})
    trusted_context = replace(context, target=policy_target)
    registry, specs = CheckRegistry(), list(plan.check_specs())

    def add(identifier, check, reason, source="accepted:conformance", scope=(".",), required=True):
        registry.register(identifier, check)
        specs.append(CheckSpec(identifier, required, reason, source, scope))

    add(
        "govkit:profile",
        lambda _: adapters.profile_check(trusted_context),
        "Validate trusted accepted policy",
        ".govkit/profile.yaml",
    )
    add(
        "govkit:pack-lock",
        lambda _: adapters.pack_lock_check(trusted_context),
        "Verify trusted pinned resources",
        ".govkit/pack-lock.json",
    )
    add(
        "change:policy",
        lambda _: _outcome(
            State.UNKNOWN if policy_error else State.PASS,
            "Accepted conformance configuration is unavailable"
            if policy_error
            else "Accepted conformance configuration validated",
            proof,
        ),
        "Require explicit executable/artifact/impact mapping",
    )

    def scope_check(_):
        if not change.complete:
            return _outcome(
                State.UNKNOWN, "; ".join(change.problems), proof, code="incomplete-scope"
            )
        if unclassified:
            return _outcome(
                State.FAIL,
                "Unclassified changed paths: " + ", ".join(unclassified),
                proof,
                code="unclassified-scope",
            )
        return _outcome(State.PASS, "Complete Git scope captured", proof)

    add("change:scope", scope_check, "Do not let path filters hide changes")
    expansion = [
        p for p in change.paths if not any(_covers(s, p) for s in request.document["scope"])
    ]
    stale = False
    if previous:
        old, fresh = previous.document, plan.document
        stale = (
            any(
                old["identity"][k] != fresh["identity"][k]
                for k in ("request_digest", "profile_digest", "lock_digest")
            )
            or old["workflow"] != fresh["workflow"]
            or not {c["id"] for c in fresh["checks"]} <= {c["id"] for c in old["checks"]}
            or old["evidence"] != fresh["evidence"]
        )
    add(
        "change:plan",
        lambda _: _outcome(
            State.FAIL if expansion or stale else State.UNKNOWN if not plan.ready else State.PASS,
            "Resolve changed intent/scope/policy or stale obligations"
            if expansion or stale
            else "Resolved request still has blocking decisions"
            if not plan.ready
            else "Requirements re-resolved against trusted policy and actual scope",
            proof,
            code="stale-or-expanded-plan" if expansion or stale else None,
        ),
        "Editable workflow labels cannot waive requirements",
    )
    commands = {c["id"]: c for c in policy["commands"]}
    try:
        packs = dict(locked_check_requirements(policy_target))
    except (OSError, ValueError):
        packs = {}
    if commands.keys() & packs.keys():
        raise ValueError("Duplicate command/pack providers")
    required = {s.id for s in specs}
    selected = set(execute_checks)
    executable = (
        commands.keys()
        | packs.keys()
        | (
            {"defect:eligibility"}
            if allow_inapplicable_checks or "defect:eligibility" in required
            else set()
        )
    )
    if selected - executable or (not allow_inapplicable_checks and selected - required):
        raise ValueError("Execution is not a selected configured check")
    if any(
        k not in packs
        or (not allow_inapplicable_checks and k not in required)
        or k not in selected
        or not isinstance(v, (tuple, list))
        or not all(isinstance(a, str) for a in v)
        for k, v in (pack_arguments or {}).items()
    ):
        raise ValueError("Pack arguments must map selected pack IDs to string arrays")
    if allow_inapplicable_checks:
        selected &= required
        context = replace(
            context,
            execute_pack_checks=tuple(
                identifier for identifier in execute_checks if identifier in selected
            ),
            pack_arguments={k: v for k, v in (pack_arguments or {}).items() if k in selected},
        )
        trusted_context = replace(context, target=policy_target)

    def policy_stable():
        try:
            fresh_profile = load_observation_profile(policy_target)
            if fresh_profile.digest != profile.digest:
                return False
            if policy_guard is not None:
                if policy_guard() != budget:
                    return False
            if budget.source_state == "default":
                return "conformance" not in fresh_profile.document["policy"]
            fresh_policy, fresh_digest = load_change_policy(policy_target, fresh_profile)
            return not policy_error and policy_budget(fresh_policy, fresh_digest) == budget
        except (OSError, ValueError):
            return False

    def executable_check(check):
        def guarded(context):
            if policy_error or not policy_stable():
                return CheckOutcome(
                    State.UNKNOWN,
                    Execution.NOT_RUN,
                    "Accepted policy capture is invalid or changed; command execution withheld",
                )
            return check(context)

        return guarded

    for identifier, command in commands.items():
        if identifier in required:
            registry.register(identifier, executable_check(_command_check(command, selected)))
    for identifier in packs:
        if identifier in required:
            registry.register(
                identifier,
                executable_check(adapters.pack_check(identifier, policy_target=policy_target)),
            )

    def architecture(_):
        return assess_architecture(profile, policy, change, observed_at, proof)

    add(
        "change:architecture",
        architecture,
        "Measure current and scoped target constraints across repository scope",
    )
    definitions = definition_paths(change.paths)
    if definitions:
        # Present only when the change touches a feature definition, so a
        # change that touches none reports what it always did.
        add(
            "change:definition",
            lambda _: _definition_check(change, proof),
            "A change may add to the definition it is judged by, not remove or alter it",
            scope=definitions,
        )
    if "protected" in policy:
        # Present only when accepted policy declares it, so a configuration
        # without the section reports what it always did.
        add(
            "change:protected",
            lambda _: _protected_check(policy["protected"], change, proof),
            "A change may add tests, not alter the tests and files that check it",
        )
    shaped = sorted(i for i in commands.keys() | packs.keys() if judged and _SCOPED.match(i))
    if shaped:
        # Its result would be left out of the answer as another feature's check.
        raise ValueError(
            f"{', '.join(shaped)} is reserved for judging a feature: it is named as "
            "GovKit names a feature's own check; rename the configured check"
        )
    for name, scoped, evidence in judged:
        artifact_checks = [
            (identifier + _scope(scoped), needed, check)
            for identifier, needed, check in feature_artifacts.checks(
                target,
                name,
                {c["id"] for c in profile.document["capabilities"]},
                profile.document["repository"].get("project_type"),
            )
        ]
        evidence_id = feature_verdict.EVIDENCE_CHECK + _scope(scoped)
        reserved = {evidence_id, *(identifier for identifier, _, _ in artifact_checks)}
        if against is not None or trouble is not None:
            # Only while the check is added: a project with no baseline is unchanged.
            reserved.add(feature_verdict.BASELINE_CHECK + _scope(scoped))
        taken = sorted(reserved & (commands.keys() | packs.keys()))
        if taken:
            raise ValueError(
                f"{', '.join(taken)} is reserved for judging a feature; "
                "rename the configured check that uses this identifier"
            )
        for identifier, needed, check in artifact_checks:
            # Chosen by the accepted profile's capabilities, for this feature only.
            add(
                identifier,
                check,
                "Feature artifacts selected by the accepted profile's capabilities"
                if needed
                else "The producer's own forecast is reported and is not evidence",
                source=".govkit/profile.yaml",
                scope=(f"features/{name}",),
                required=needed,
            )
        if against is not None or trouble is not None:
            add(
                feature_verdict.BASELINE_CHECK + _scope(scoped),
                _baseline_check(target, name, against, trouble, proof),
                "The definition a feature is judged by must be the one that was baselined",
                source="git:refs/tags",
                scope=(f"features/{name}",),
            )
        add(
            evidence_id,
            _evidence_check(evidence),
            "Every scenario and criterion of the selected feature needs a current passing result",
            scope=(f"features/{name}",),
        )
    if (
        "review:architecture" in required
        and "review:architecture" not in commands
        and "review:architecture" not in packs
    ):
        registry.register("review:architecture", architecture)
    if plan.document["workflow"] == "architecture":
        add(
            "approval:architecture",
            lambda _: CheckOutcome(
                State.UNKNOWN,
                Execution.NOT_RUN,
                "Platform approval evidence is unavailable locally; an agent assertion cannot grant it",
            ),
            "Architecture approval is independent of source content",
        )
    # A reference may stand for each judged feature (ADR 0045). The names are
    # the run's own, from `--feature` or the captured change.
    expanded = {
        a["id"]: artifact_references.expand(a["references"], [name for name, _, _ in judged])
        for a in policy["artifacts"]
    }
    artifacts = {identifier: list(e.references) for identifier, e in expanded.items()}
    fix_record = expanded.get("fix-record")
    if "defect:eligibility" in required and fix_record is not None and fix_record.unresolved:
        # The fix record's own check is unknown for this; eligibility must not
        # pass on whichever literal reference is left.
        registry.register(
            "defect:eligibility",
            lambda _: CheckOutcome(
                State.UNKNOWN,
                Execution.NOT_RUN,
                f"A fix-record reference names {artifact_references.PLACEHOLDER} and no "
                "feature is judged; select a feature",
            ),
        )
    elif "defect:eligibility" in required:
        registry.register(
            "defect:eligibility",
            executable_check(
                defect_check(
                    request,
                    change,
                    artifacts.get("fix-record", []),
                    commands.get("project:tests"),
                    selected,
                    _command_check,
                )
            ),
        )
    for artifact in plan.document["artifacts"]:
        identifier = artifact["id"]
        add(
            "artifact:" + identifier,
            _artifact_check(
                identifier,
                artifacts.get(identifier, []),
                request,
                proof,
                registry.get("project:tests"),
                unresolved=identifier in expanded and expanded[identifier].unresolved,
            ),
            artifact["reason"],
            scope=tuple(plan.document["scope"]),
        )
    checks = run_checks(context, tuple(specs), registry)

    def stable_inputs(_):
        try:
            fresh_change = capture_observation(target, base, budget)
            fresh_plan = plan_request(
                policy_target, request, observed_scope=observed, previous=previous
            )
            stable = (
                policy_stable()
                and fresh_change.complete
                and fresh_change.digest == change.digest
                and fresh_plan.identity == plan.identity
            )
        except (OSError, ValueError):
            stable = False
        return _outcome(
            State.PASS if stable else State.FAIL,
            "Captured Git/policy/resource/reference inputs remained stable"
            if stable
            else "Inputs changed during inspection; discard this result and rerun",
            proof,
            code=None if stable else "inputs-changed",
        )

    registry.register("change:stable-inputs", stable_inputs)
    stability = run_checks(
        context,
        (
            CheckSpec(
                "change:stable-inputs",
                True,
                "Results must match the inspected inputs",
                "accepted:conformance",
                (".",),
            ),
        ),
        registry,
    )
    checks = replace(
        checks, results=tuple(sorted(checks.results + stability.results, key=lambda r: r.spec.id))
    )
    report = ChangeReport(change.document, plan, checks)
    validate_document(report.document, "change-results")
    if feature is not None:
        evidence = judged[0][2]
        report = replace(report, evidence=evidence, verdict=_verdict(evidence, checks))
    elif changed_features:
        report = replace(
            report,
            answers=tuple(
                (evidence, _verdict(evidence, checks, scoped)) for _, scoped, evidence in judged
            ),
        )
    return report
