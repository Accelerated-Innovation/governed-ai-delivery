"""`govkit calibrate` writes the skill context from the accepted profile
(#352, increment C4, ADR 0050).

A project set up with `govkit profile` and `govkit pack` has no marker. The
command refreshes the skill context and its receipt, with no checklist, no
recorded decision and no rendering of installed skills.
"""

import argparse
import json

import pytest
import yaml

from cli.calibrate import cmd_calibrate
from cli.marker import read_govkit_marker
from cli.pack_loading import bundled_catalog
from cli.pack_store import apply_install, preview_install, verify_lock
from cli.profiles import parse_profile
from cli.skill_context import (
    ContextFacts,
    build_skill_context,
    build_skill_context_from_facts,
    facts_from_marker,
    facts_from_profile,
)
from tests.test_pack_store import write_profile

CONTEXT = ".govkit/skill_context.yaml"


def _profile(project_type="api", stack="go-gin", ci="github", capabilities=()):
    return parse_profile(
        {
            "schema_version": 1,
            "source": {"reference": "policy.md", "authority": "accepted"},
            "repository": {"id": "service", "project_type": project_type, "stack": stack},
            "integrations": {"agent": "claude-code", "ci": ci},
            "capabilities": [{"id": name} for name in capabilities],
            "policy": {
                "source": {"reference": "policy.md", "authority": "accepted"},
                "required_checks": [],
            },
        }
    )


def _calibrate(target, **options):
    cmd_calibrate(
        argparse.Namespace(
            target=str(target), non_interactive=options.get("non_interactive", False),
            only=options.get("only"),
        )
    )  # fmt: skip


def _tree(target):
    return {
        p.relative_to(target).as_posix(): p.read_bytes() for p in target.rglob("*") if p.is_file()
    }


def _context(target):
    return yaml.safe_load((target / CONTEXT).read_text(encoding="utf-8"))


# --- the profile route -------------------------------------------------------------


def test_profile_calibration_writes_only_context_and_receipt(tmp_path, capsys):
    write_profile(tmp_path, _profile(capabilities=("llm-evaluation",)))
    before = _tree(tmp_path)
    _calibrate(tmp_path)
    after = _tree(tmp_path)
    assert set(after) - set(before) == {CONTEXT, ".govkit/installation.json"}
    assert before.items() <= after.items()
    context = _context(tmp_path)
    assert context["docs_area"] == "backend"
    assert context["ci"] == "github-actions"
    assert context["llm"] is True
    assert context["authority"] == {"source": "none"}
    assert context["stack"]["id"] == "go-gin" and context["stack"]["language"] == "go"
    assert context["stack"]["display_name"] == "Go 1.22+ / Gin"
    assert read_govkit_marker(tmp_path) is None
    out = capsys.readouterr().out
    assert "skill_context.yaml" in out and "from the accepted profile" in out


@pytest.mark.parametrize(
    ("project_type", "stack", "area"),
    [("cli", "python-fastapi", "backend"), ("data", "python-dbt", "data"), ("ui-nextjs", None, "ui")],
)  # fmt: skip
def test_the_docs_area_follows_the_profiles_project_type(tmp_path, project_type, stack, area):
    write_profile(tmp_path, _profile(project_type, stack))
    _calibrate(tmp_path)
    context = _context(tmp_path)
    assert context["docs_area"] == area and context["llm"] is False
    assert context["stack"]["id"] == stack


def test_a_profile_without_those_facts_writes_them_as_unknown(tmp_path):
    write_profile(tmp_path, _profile(None, None, None))
    _calibrate(tmp_path)
    context = _context(tmp_path)
    assert context["docs_area"] == "" and context["ci"] is None
    assert context["stack"] == {"id": None, "version": None, "display_name": None}


def test_a_stack_govkit_does_not_bundle_is_recorded_by_its_identifier_only(tmp_path):
    write_profile(tmp_path, _profile(stack="rust-axum"))
    _calibrate(tmp_path)
    assert _context(tmp_path)["stack"] == {
        "id": "rust-axum",
        "version": None,
        "display_name": None,
    }


def test_a_teams_edit_survives_a_second_run(tmp_path):
    write_profile(tmp_path, _profile())
    _calibrate(tmp_path)
    context = _context(tmp_path)
    context["architecture"]["style"] = "layered"
    context["pii"]["keyword_list"] = ["passport"]
    (tmp_path / CONTEXT).write_text(yaml.safe_dump(context, sort_keys=False), encoding="utf-8")
    _calibrate(tmp_path)
    again = _context(tmp_path)
    assert again["architecture"]["style"] == "layered"
    assert again["pii"]["keyword_list"] == ["passport"]


def test_the_packs_skills_are_not_rendered_again_and_the_lock_still_verifies(tmp_path):
    profile = _profile(capabilities=("gherkin-delivery", "architecture-contracts"))
    path = write_profile(tmp_path, profile)
    apply_install(preview_install(path, tmp_path, bundled_catalog(), govkit_version="0.25.0"))
    before = _tree(tmp_path)
    _calibrate(tmp_path)
    after = _tree(tmp_path)
    receipt = ".govkit/installation.json"
    assert after.pop(receipt) != before.pop(receipt)
    assert {k: v for k, v in after.items() if k != CONTEXT} == before
    assert verify_lock(tmp_path).ready


@pytest.mark.parametrize("options", [{"non_interactive": True}, {"only": "tech_stack"}])
def test_the_checklist_options_write_no_checklist_without_a_marker(tmp_path, options, capsys):
    write_profile(tmp_path, _profile())
    _calibrate(tmp_path, **options)
    assert (tmp_path / CONTEXT).is_file()
    assert not (tmp_path / "GOVKIT_CALIBRATION_CHECKLIST.md").exists()
    assert "no checklist" in capsys.readouterr().out


def test_without_a_target_the_working_directory_profile_is_used(tmp_path, monkeypatch):
    write_profile(tmp_path, _profile())
    monkeypatch.chdir(tmp_path)
    cmd_calibrate(argparse.Namespace(target=None, non_interactive=False, only=None))
    assert (tmp_path / CONTEXT).is_file()


# --- refusals ----------------------------------------------------------------------


def test_no_marker_and_no_profile_is_refused(tmp_path, capsys):
    with pytest.raises(SystemExit) as stopped:
        _calibrate(tmp_path)
    assert stopped.value.code == 1
    assert "no .govkit/marker.json" in capsys.readouterr().err
    assert _tree(tmp_path) == {}


@pytest.mark.parametrize("content", ["schema_version: 999\n", "{", "- a\n"])
def test_a_profile_that_is_not_valid_is_refused_and_nothing_is_written(tmp_path, content, capsys):
    (tmp_path / ".govkit").mkdir()
    (tmp_path / ".govkit/profile.yaml").write_text(content, encoding="utf-8")
    with pytest.raises(SystemExit) as stopped:
        _calibrate(tmp_path)
    assert stopped.value.code == 1
    assert "profile" in capsys.readouterr().err
    assert sorted(_tree(tmp_path)) == [".govkit/profile.yaml"]


def test_a_profile_that_is_a_link_is_not_read(tmp_path):
    real = tmp_path / "elsewhere.yaml"
    real.write_text(json.dumps(_profile().document), encoding="utf-8")
    (tmp_path / ".govkit").mkdir()
    (tmp_path / ".govkit/profile.yaml").symlink_to(real)
    with pytest.raises(SystemExit):
        _calibrate(tmp_path)
    assert not (tmp_path / CONTEXT).exists()


# --- with a marker, nothing changes ------------------------------------------------


def _level_four(target):
    from cli.cmd_apply import cmd_apply

    cmd_apply(
        argparse.Namespace(
            agent="claude-code", level="4", type="api", ci="github", stack="go-gin",
            target=str(target), force=False, yes=True, dry_run=False,
        )
    )  # fmt: skip


def test_a_project_with_a_marker_is_calibrated_from_the_marker(tmp_path):
    _level_four(tmp_path)
    installed = (tmp_path / CONTEXT).read_bytes()
    # A profile beside the marker that says something else is not read.
    write_profile(tmp_path, _profile("data", "python-dbt", "azure"))
    _calibrate(tmp_path, non_interactive=True)
    assert (tmp_path / "GOVKIT_CALIBRATION_CHECKLIST.md").is_file()
    assert (tmp_path / CONTEXT).read_bytes() == installed


def test_the_marker_adapter_gives_the_same_context_as_the_marker(tmp_path):
    _level_four(tmp_path)
    marker = read_govkit_marker(tmp_path)
    facts = facts_from_marker(marker)
    assert isinstance(facts, ContextFacts)
    assert build_skill_context_from_facts(tmp_path, facts) == build_skill_context(tmp_path, marker)
    assert (
        yaml.safe_dump(
            build_skill_context(tmp_path, marker), sort_keys=False, default_flow_style=False
        ).encode()
        == (tmp_path / CONTEXT).read_bytes()
    )


def test_the_two_adapters_agree_on_the_same_project(tmp_path):
    """A level 4 install and a profile that states the same facts."""
    _level_four(tmp_path)
    from_marker = facts_from_marker(read_govkit_marker(tmp_path))
    from_profile = facts_from_profile(_profile())
    assert from_profile == from_marker
