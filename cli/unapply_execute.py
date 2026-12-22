# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Execute one newly reconstructed plan. Never accept serialized operations."""

from __future__ import annotations

import re
from pathlib import Path

from .installation import LOCK, RECEIPT, RETAINED
from .project_writer import RECOVERY, RECOVERY_HELP, project_writer
from .schema_validation import DocumentError
from .unapply import preview_unapply
from .unapply_dependencies import removal_dependencies
from .unapply_inventory import PROFILE
from .unapply_journal import Journal
from .unapply_state import Snapshot, Unsafe

STALE = "The target, options or evidence changed. Review a fresh preview before executing."


def result(plan, status, *messages, committed=False, recovery=None):
    report = plan.document
    return {
        "schema_version": 1,
        "kind": "unapply-result",
        "target": report["target"],
        "mode": report["mode"],
        "digest": report["digest"],
        "status": status,
        "committed": committed,
        "receipt_transition": report["receipt_transition"] if committed else "none",
        "applied": [
            op["path"]
            for op in report["operations"]
            if committed and op["action"] in ("remove", "restore")
        ],
        "diagnostics": [*messages],
        "recovery": recovery,
    }


def _order(op):
    # Publish the handoff only after file changes verify. Retire the active
    # metadata last. Prune only the explicit, deepest-first empty directories.
    if op["kind"] == "directory":
        return 5
    if op["path"] == RECEIPT:
        return 4
    if op["path"] == LOCK:
        return 3
    if op["kind"] == "metadata":
        return 2
    if op["path"] == RETAINED:
        return 1
    return 0


def _verify(journal):
    """Verify expected file outcomes, preserved inputs and caller dependencies."""
    plan = journal.plan
    view = Snapshot(journal.root)
    view.validate_root()
    if view.state["."] != plan.observations["."]:
        raise Unsafe(".", STALE)
    touched = set(journal.touched) | set(journal.pruned)
    for path, original in plan.observations.items():
        if path == ".":
            continue
        expected = original
        if path in touched or path == RECOVERY:
            expected = journal.after.get(path, {"mode": None})
        if "digest" in expected:
            view.read(path)
        else:
            view.info(path)
        if any(view.state[path].get(k) != v for k, v in expected.items() if k != "listing"):
            raise Unsafe(path, STALE)
    active = plan.observations[PROFILE]["mode"] is not None
    for dep in removal_dependencies(view, plan.document["operations"], active=active):
        raise Unsafe(dep["path"], "A pipeline dependency appeared during removal.")


def _run(plan, changes):
    journal = Journal(plan, changes)
    name = "."
    try:
        journal.prepare()
        refreshed = preview_unapply(journal.root, mode=plan.document["mode"])
        if (
            not refreshed.document["ready"]
            or refreshed.document["digest"] != plan.document["digest"]
        ):
            journal.finish()
            return result(refreshed, "stale", STALE)
        journal.mark()
        retired = False
        for op in changes:
            name = op["path"]
            if _order(op) > 0 and not retired:
                _verify(journal)
                retired = True
            journal.change(op)
        _verify(journal)
        journal.commit()
        journal.finish()
        return result(plan, "completed", committed=True)
    except (Exception, KeyboardInterrupt) as exc:
        message = (
            f"{exc.path} — {exc}"
            if isinstance(exc, Unsafe)
            else f"{name} — removal failed ({type(exc).__name__}). Check permissions and disk space."
        )
        if not journal.committed:
            try:
                kept = journal.rollback()
                if not kept:
                    journal.finish()
                    return result(plan, "rolled-back" if journal.marked else "failed", message)
            except (Exception, KeyboardInterrupt):
                kept = [name]
        else:
            kept = [RECOVERY]
        return result(
            plan,
            "recovery-required",
            message,
            RECOVERY_HELP,
            committed=journal.committed,
            recovery={"journal": str(journal.path), "paths": kept},
        )


def execute_unapply(target: Path, *, mode: str = "default", expected_digest: str):
    """Approval binds the mode and target, including a new inspection under the writer lock."""
    plan = preview_unapply(target, mode=mode)
    if not plan.document["ready"]:
        return result(plan, "blocked", *plan.document["diagnostics"])
    if not isinstance(expected_digest, str) or not re.fullmatch("[0-9a-f]{64}", expected_digest):
        return result(plan, "invalid", "Execution requires the reviewed preview digest.")
    if expected_digest != plan.document["digest"]:
        return result(plan, "stale", STALE)
    if not any(plan.document["summary"][k] for k in ("remove", "restore")):
        return result(plan, "no-op", "No changes required.")
    try:
        with project_writer(Path(target)):
            plan = preview_unapply(target, mode=mode)
            if not plan.document["ready"]:
                return result(plan, "blocked", *plan.document["diagnostics"])
            if plan.document["digest"] != expected_digest:
                return result(plan, "stale", STALE)
            changes = sorted(
                (op for op in plan.document["operations"] if op["action"] in ("remove", "restore")),
                key=_order,
            )
            return _run(plan, changes)
    except DocumentError as exc:
        return result(plan, "blocked", str(exc))
    except OSError:
        return result(
            plan, "failed", "Could not access the project. Check the target and preview again."
        )
