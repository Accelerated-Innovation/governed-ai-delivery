"""A migrated level 4 project that selects the `architecture-contracts` pack
(#352, increment C5).

Its contracts stay as they are: each is `left` or `current` and reported, the
migration is still applied, and a contract the migration wrote is the
project's file afterwards.
"""

import argparse
import json

import pytest

from cli.migration import apply_migration, preview_migration, rollback_migration
from cli.pack_store import verify_lock
from cli.schema_validation import DocumentError, validate_document
from tests.test_pack_store import snapshot

AGENTS = ["claude-code", "codex", "copilot"]
MISSING = "docs/backend/architecture/GHERKIN_TAGS.md"
RECEIPT = ".govkit/migration.json"


def _level_four(tmp_path, agent, project_type="api", stack="go-gin"):
    from cli.cmd_apply import cmd_apply

    target = tmp_path / "consumer"
    target.mkdir()
    cmd_apply(
        argparse.Namespace(
            agent=agent, level="4", type=project_type, ci="github", stack=stack,
            target=str(target), force=False, yes=True, dry_run=False,
        )
    )  # fmt: skip
    return target


def _accepted(tmp_path, target):
    """The proposed profile, with the contracts pack selected by a person."""
    proposed = preview_migration(target).document["proposed_profile"]
    assert "architecture-contracts" not in {c["id"] for c in proposed["capabilities"]}
    proposed["capabilities"].append({"id": "architecture-contracts"})
    path = tmp_path / "accepted.json"
    path.write_text(json.dumps(proposed), encoding="utf-8")
    return path


def _contract_operations(preview):
    return {
        op["path"]: op["action"]
        for op in preview.document["operations"]
        if op["path"].startswith(("docs/", "governance/"))
    }


@pytest.mark.parametrize("agent", AGENTS)
@pytest.mark.parametrize(
    ("project_type", "stack"), [("api", "go-gin"), ("data", "python-dbt"), ("ui-react", None)]
)
def test_every_contract_of_a_migrated_project_is_left_or_current(
    tmp_path, agent, project_type, stack
):
    target = _level_four(tmp_path, agent, project_type, stack)
    before = snapshot(target)
    preview = preview_migration(target, profile_path=_accepted(tmp_path, target))
    assert preview.document["ready"]
    validate_document(preview.document, "migration-preview")
    operations = _contract_operations(preview)
    assert operations and set(operations.values()) <= {"left", "current"}
    # A Markdown contract carries the level install's header; a schema does not.
    markdown = {a for p, a in operations.items() if p.endswith(".md")}
    assert markdown == {"left"}
    assert operations["governance/schemas/fix_record.schema.json"] == "current"

    assert apply_migration(preview)["applied"]
    after = snapshot(target)
    for path, value in before.items():
        assert after[path] == value, path
    report = verify_lock(target)
    assert report.ready and dict(report.project_files) == operations
    receipt = json.loads((target / RECEIPT).read_text(encoding="utf-8"))
    assert "project_files" not in receipt

    rollback_migration(target, expected_digest=preview.digest)
    assert snapshot(target) == before


def test_a_contract_the_migration_wrote_stays_after_rollback(tmp_path):
    target = _level_four(tmp_path, "claude-code")
    (target / MISSING).unlink()
    before = snapshot(target)
    preview = preview_migration(target, profile_path=_accepted(tmp_path, target))
    assert _contract_operations(preview)[MISSING] == "write"
    assert apply_migration(preview)["applied"]
    written = (target / MISSING).read_bytes()
    receipt = json.loads((target / RECEIPT).read_text(encoding="utf-8"))
    assert list(receipt["project_files"]) == [MISSING] and MISSING not in receipt["created"]
    validate_document(receipt, "migration-receipt")

    result = rollback_migration(target, expected_digest=preview.digest)
    assert result["rolled_back"] and result["project_files_kept"] == [MISSING]
    after = snapshot(target)
    assert (target / MISSING).read_bytes() == written
    assert {k: v for k, v in after.items() if k != MISSING} == before


def test_a_written_contract_the_team_edited_does_not_stop_the_rollback(tmp_path):
    target = _level_four(tmp_path, "claude-code")
    (target / MISSING).unlink()
    preview = preview_migration(target, profile_path=_accepted(tmp_path, target))
    apply_migration(preview)
    (target / MISSING).write_text("our own tags\n", encoding="utf-8")
    result = rollback_migration(target, expected_digest=preview.digest)
    assert result["rolled_back"]
    assert (target / MISSING).read_text(encoding="utf-8") == "our own tags\n"


def test_a_rollback_without_a_written_contract_reports_none(tmp_path):
    target = _level_four(tmp_path, "claude-code")
    preview = preview_migration(target, profile_path=_accepted(tmp_path, target))
    apply_migration(preview)
    result = rollback_migration(target, expected_digest=preview.digest)
    assert "project_files_kept" not in result


def test_an_owned_resource_that_was_edited_still_stops_the_rollback(tmp_path):
    target = _level_four(tmp_path, "claude-code")
    (target / MISSING).unlink()
    preview = preview_migration(target, profile_path=_accepted(tmp_path, target))
    apply_migration(preview)
    lock = json.loads((target / ".govkit/pack-lock.json").read_text(encoding="utf-8"))
    owned = next(p for p in sorted(lock["files"]) if p.endswith("README.md"))
    (target / owned).write_text("changed\n", encoding="utf-8")
    with pytest.raises((DocumentError, ValueError)):
        rollback_migration(target, expected_digest=preview.digest)
