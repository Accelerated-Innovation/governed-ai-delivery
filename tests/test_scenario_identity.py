"""Scenario identity and revision digests equal the Product Definition Graph's.

The engine refuses a whole verification run when one revision digest differs
from the one it indexed, so GovKit's reader is pinned to the engine's with
copied fixtures. The slug pairs come from `aipos-plugins` by way of the engine;
the version 1 revision cases were produced by running the engine's reader, and
the folder `revision-digest-fixtures` is the engine's published set for both
contract versions, copied unchanged at the commit its source file names.
"""

import json
from pathlib import Path

import pytest

from cli import scenario_identity as si

FIXTURES = Path(__file__).parent / "fixtures" / "scenario-identity"
SLUGS = json.loads((FIXTURES / "slug_parity.json").read_text(encoding="utf-8"))
REVISIONS = json.loads((FIXTURES / "revision_parity.json").read_text(encoding="utf-8"))
PACKAGE = REVISIONS["package"]
PUBLISHED = FIXTURES / "revision-digest-fixtures"
MANIFEST = json.loads((PUBLISHED / "manifest.json").read_text(encoding="utf-8"))
SOURCE = json.loads((FIXTURES / "revision_digest_fixtures_source.json").read_text(encoding="utf-8"))


def _case(name: str) -> dict:
    return next(case for case in REVISIONS["cases"] if case["name"] == name)


@pytest.mark.parametrize("title, slug", SLUGS["pairs"])
def test_slug_equals_the_skill_packs(title, slug):
    assert si.slugify(title) == slug


@pytest.mark.parametrize(
    "case",
    [c for c in REVISIONS["cases"] if "scenarios" in c["expected"]],
    ids=lambda c: c["name"],
)
def test_scenarios_equal_the_engines(case):
    scenarios = si.read_scenarios(PACKAGE, case["feature"].encode("utf-8"), version=1)
    assert [
        {
            "id": s.id,
            "id_source": s.id_source,
            "title": s.title,
            "tags": list(s.tags),
            "revision_digest": s.revision_digest,
        }
        for s in scenarios
    ] == case["expected"]["scenarios"]


@pytest.mark.parametrize(
    "case",
    [c for c in REVISIONS["cases"] if "refused" in c["expected"]],
    ids=lambda c: c["name"],
)
def test_refusals_equal_the_engines(case):
    with pytest.raises(si.IdentityError) as refused:
        si.read_scenarios(PACKAGE, case["feature"].encode("utf-8"), version=1)
    assert refused.value.reason == case["expected"]["refused"]


def _read(name: str, version: int) -> dict:
    try:
        scenarios = si.read_scenarios(
            MANIFEST["package"], (PUBLISHED / name).read_bytes(), version=version
        )
    except si.IdentityError as refused:
        return {"refused": refused.reason}
    return {
        "scenarios": [
            {"id": s.id, "id_source": s.id_source, "revision_digest": s.revision_digest}
            for s in scenarios
        ]
    }


@pytest.mark.parametrize("version", si.CONTRACT_VERSIONS)
@pytest.mark.parametrize("name", MANIFEST["features"])
def test_every_published_fixture_reads_as_the_engine_publishes(name, version):
    expected = json.loads((PUBLISHED / f"{name}.expected.json").read_text(encoding="utf-8"))
    assert _read(name, version) == expected["versions"][str(version)]


def test_the_published_set_is_whole_and_names_the_current_version():
    listed = set(MANIFEST["features"]) | set(MANIFEST["criteria"])
    held = {path.name for path in PUBLISHED.iterdir()}
    assert held == listed | {f"{name}.expected.json" for name in listed} | {"manifest.json"}
    assert MANIFEST["revision_digest_contract_version"] == si.CONTRACT_VERSION == 2
    assert si.CONTRACT_VERSIONS == (1, 2)
    assert len(SOURCE["commit"]) == 40


def test_the_published_bytes_were_not_converted():
    assert b"\r\n" in (PUBLISHED / "crlf.feature").read_bytes()
    with pytest.raises(UnicodeDecodeError):
        (PUBLISHED / "invalid_utf8.feature").read_bytes().decode("utf-8")


def test_the_published_set_shows_both_changes_of_version_2():
    changed = refused = 0
    for name in MANIFEST["features"]:
        one, two = _read(name, 1), _read(name, 2)
        changed += "scenarios" in one and "scenarios" in two and one != two
        refused += "scenarios" in one and two == {"refused": "parse_error"}
    assert changed >= 1 and refused == 4


def test_the_default_is_the_current_version():
    data = (PUBLISHED / "backgrounds.feature").read_bytes()
    assert si.read_scenarios(PACKAGE, data) == si.read_scenarios(PACKAGE, data, version=2)
    assert si.read_scenarios(PACKAGE, data) != si.read_scenarios(PACKAGE, data, version=1)


@pytest.mark.parametrize("version", [0, 3, "2", None, True])
def test_a_version_the_contract_does_not_have_is_an_error(version):
    with pytest.raises(ValueError):
        si.read_scenarios(PACKAGE, b"Feature: F\n", version=version)


def test_the_fixtures_cover_every_refusal_reason():
    refused = {c["expected"]["refused"] for c in REVISIONS["cases"] if "refused" in c["expected"]}
    assert refused == set(si.REASONS)


def test_the_fixtures_record_where_they_came_from():
    for fixture in (SLUGS, REVISIONS):
        assert len(fixture["source"]["commit"]) == 40, fixture["source"]


def test_bytes_that_are_not_utf8_are_refused():
    with pytest.raises(si.IdentityError) as refused:
        si.read_scenarios(PACKAGE, b"Feature: \xff\n")
    assert refused.value.reason == "parse_error"


def test_a_comment_does_not_change_the_revision():
    plain = "Feature: F\n  Scenario: S\n    Given a step\n"
    commented = "Feature: F\n  Scenario: S\n    # why\n    Given a step\n"
    assert _digests(plain) == _digests(commented)


def test_a_changed_step_changes_the_revision():
    before = "Feature: F\n  Scenario: S\n    Given a step\n"
    after = "Feature: F\n  Scenario: S\n    Given another step\n"
    assert _digests(before) != _digests(after)


def test_a_background_is_not_part_of_a_version_1_revision():
    """Version 1 stops the span at a Background. `change:definition` reads this way."""
    before = "Feature: F\n  Background:\n    Given one\n  Scenario: S\n    Then ok\n"
    after = "Feature: F\n  Background:\n    Given two\n  Scenario: S\n    Then ok\n"
    assert _digests(before, 1) == _digests(after, 1)


def test_a_background_is_part_of_a_version_2_revision():
    before = "Feature: F\n  Background:\n    Given one\n  Scenario: S\n    Then ok\n"
    after = "Feature: F\n  Background:\n    Given two\n  Scenario: S\n    Then ok\n"
    assert _digests(before) != _digests(after)


def test_a_rules_background_governs_only_that_rules_scenarios():
    text = (
        "Feature: F\n  Rule: One\n    Background:\n      Given {}\n"
        "    Scenario: A\n      Then ok\n  Rule: Two\n    Scenario: B\n      Then ok\n"
    )
    before, after = _digests(text.format("one")), _digests(text.format("two"))
    assert before[0] != after[0] and before[1] == after[1]


def test_a_file_with_no_background_has_one_digest_under_both_versions():
    text = "Feature: F\n  @a\n  Scenario: S\n    Given a step\n\n  Scenario: T\n    Then ok\n"
    assert _digests(text, 1) == _digests(text, 2)


def test_a_scenario_reports_whether_it_is_an_outline():
    case = _case("outline-with-examples")
    scenarios = si.read_scenarios(PACKAGE, case["feature"].encode("utf-8"))
    assert [s.outline for s in scenarios] == [True, True]
    plain = si.read_scenarios(PACKAGE, b"Feature: F\n  Scenario: S\n    Then ok\n")
    assert [s.outline for s in plain] == [False]


def _digests(text: str, version: int = si.CONTRACT_VERSION) -> list[str]:
    return [
        s.revision_digest for s in si.read_scenarios(PACKAGE, text.encode("utf-8"), version=version)
    ]
