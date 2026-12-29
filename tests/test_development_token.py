"""The Development Token record: a schema GovKit ships and doctor reads (#316).

The `govkit-feature-readiness` skill writes `.govkit/tokens/<feature-key>.json`.
GovKit owns `.govkit/` and ships the record's schema and one example. Doctor
reports a record that does not match. GovKit does not issue, change or gate on
a token.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path

import pytest

from cli import development_token as token
from cli import paths
from cli.doctor import run_doctor
from cli.schema_validation import DocumentError, validate_document
from tests.test_doctor import _write_marker

EXAMPLES = paths.GOVERNANCE_DIR / "examples" / "development-token"
# The keys `to_record` writes in aipos-plugins (readiness_state.py, commit 439b68e).
WRITTEN = {
    "feature_id", "decision", "score", "blockers", "draft_version", "ts",
    "kind", "authoritative", "product_approval", "states", "reason",
}  # fmt: skip


def _example(name: str = "approved.json") -> dict:
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def _schema() -> dict:
    path = paths.GOVERNANCE_DIR / "schemas" / f"{token.SCHEMA}.schema.json"
    return json.loads(path.read_text(encoding="utf-8"))


class TestSchema:
    @pytest.mark.parametrize("name", ["approved.json", "blocked.json"])
    def test_the_bundled_examples_are_valid(self, name):
        validate_document(_example(name), token.SCHEMA)

    def test_every_field_the_skill_writes_is_required(self):
        assert set(_schema()["required"]) == WRITTEN == set(_example())

    def test_the_closed_sets_are_the_modules(self):
        properties = _schema()["properties"]
        assert tuple(properties["decision"]["enum"]) == token.DECISIONS
        assert tuple(properties["states"]["items"]["enum"]) == token.STATES
        assert properties["kind"]["const"] == token.KIND == "execution_readiness"

    def test_a_blocked_record_has_no_product_approval_and_may_have_no_score(self):
        record = _example("blocked.json")
        assert record["decision"] == "blocked" and record["product_approval"] is None
        record["score"] = None
        validate_document(record, token.SCHEMA)

    @pytest.mark.parametrize(
        "change",
        [
            {"decision": "granted"},
            {"kind": "product_approval"},
            {"states": ["prepared", "shipped"]},
            {"blockers": "none"},
            {"authoritative": "yes"},
            {"product_approval": {"verified_at": "2026-08-24T15:03:41Z"}},
            {"ts": "yesterday"},
        ],
    )
    def test_a_record_outside_the_contract_is_refused(self, change):
        with pytest.raises(DocumentError):
            validate_document({**_example(), **change}, token.SCHEMA)

    @pytest.mark.parametrize("missing", sorted(WRITTEN))
    def test_a_missing_field_is_refused(self, missing):
        record = _example()
        del record[missing]
        with pytest.raises(DocumentError):
            validate_document(record, token.SCHEMA)

    def test_a_field_the_skill_adds_later_is_accepted(self):
        # The skill owns the record. A field GovKit does not know is not a defect.
        validate_document({**_example(), "evidence_path": "docs/readiness.md"}, token.SCHEMA)


def _record(target: Path, name: str = "AI-124.json", record=None) -> Path:
    path = target / ".govkit" / "tokens" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    text = record if isinstance(record, str) else json.dumps(record or _example())
    path.write_text(text, encoding="utf-8")
    return path


def _found(target: Path) -> list:
    return [finding for finding in run_doctor(target) if finding.id == token.CHECK]


@pytest.fixture
def target(tmp_path) -> Path:
    _write_marker(tmp_path)
    return tmp_path


class TestDoctor:
    def test_a_project_without_tokens_has_no_finding(self, target):
        assert _found(target) == []

    def test_a_valid_record_has_no_finding(self, target):
        _record(target)
        _record(target, "AI-125.json", _example("blocked.json"))
        assert _found(target) == []

    def test_a_record_that_does_not_match_is_a_warning_that_names_the_file(self, target):
        wrong = copy.deepcopy(_example())
        wrong["decision"] = "granted"
        wrong["reason"] = "private words"
        _record(target, record=wrong)
        (finding,) = _found(target)
        assert finding.severity == "warning"
        assert finding.category == "development-token-invalid"
        assert finding.file == ".govkit/tokens/AI-124.json"
        assert "/decision" in finding.message
        # Nothing the record holds is repeated.
        assert "private words" not in finding.message and "granted" not in finding.message

    def test_a_missing_field_is_named(self, target):
        record = _example()
        del record["kind"], record["states"]
        _record(target, record=record)
        (finding,) = _found(target)
        # The names come from the schema, never from the record.
        assert "/kind (missing)" in finding.message and "/states (missing)" in finding.message

    def test_a_file_that_is_not_json_is_a_warning(self, target):
        _record(target, record="{not json")
        (finding,) = _found(target)
        assert finding.category == "development-token-unreadable"

    def test_records_past_the_limit_are_reported_as_not_checked(self, target, monkeypatch):
        """A partial inspection must not look clean."""
        monkeypatch.setattr(token, "MAX_RECORDS", 2)
        for number in range(4):
            _record(target, f"AI-{number}.json")
        (finding,) = _found(target)
        assert finding.severity == "warning"
        assert finding.category == "development-token-not-checked"
        assert "2" in finding.message and finding.file == ".govkit/tokens"

    def test_records_within_the_limit_add_no_finding(self, target, monkeypatch):
        monkeypatch.setattr(token, "MAX_RECORDS", 2)
        for number in range(2):
            _record(target, f"AI-{number}.json")
        assert _found(target) == []

    def test_a_link_is_not_followed(self, target, tmp_path_factory):
        outside = tmp_path_factory.mktemp("outside") / "secret.json"
        outside.write_text(json.dumps({"decision": "granted"}), encoding="utf-8")
        directory = target / ".govkit" / "tokens"
        directory.mkdir(parents=True)
        os.symlink(outside, directory / "AI-124.json")
        (finding,) = _found(target)
        assert finding.category == "development-token-unreadable"

    def test_a_file_over_the_limit_is_not_read(self, target):
        _record(target, record=" " * (token.MAX_BYTES + 1))
        (finding,) = _found(target)
        assert finding.category == "development-token-unreadable"

    def test_other_files_in_the_folder_are_left_alone(self, target):
        _record(target, "README.md", record="notes")
        assert _found(target) == []

    def test_each_wrong_record_is_reported_once_in_name_order(self, target):
        for name in ("b.json", "a.json"):
            _record(target, name, record={"decision": "approved"})
        assert [f.file for f in _found(target)] == [
            ".govkit/tokens/a.json",
            ".govkit/tokens/b.json",
        ]

    def test_doctor_writes_nothing(self, target):
        path = _record(target, record={"decision": "approved"})
        before = (path.read_bytes(), path.stat().st_mtime_ns)
        _found(target)
        assert (path.read_bytes(), path.stat().st_mtime_ns) == before
