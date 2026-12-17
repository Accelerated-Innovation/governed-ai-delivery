"""A project file may be for some stacks only (#352, increment C3, ADR 0049).

Chosen by the accepted profile's `repository.stack`. No stack, or one no
resource names, selects no stack file and the preview says so.
"""

import json

import pytest
import yaml
from jsonschema import Draft202012Validator

from cli import paths
from cli.pack_loading import PackError, load_pack
from cli.pack_resolution import resolve_packs
from cli.pack_store import apply_install, preview_install, verify_lock
from cli.profiles import parse_profile
from tests.test_pack_store import write_profile

TECH = "docs/backend/architecture/TECH_STACK.md"
BOUNDARIES = "docs/backend/architecture/BOUNDARIES.md"


def make(root, resources, *, pack_id="sample", files=None):
    root.mkdir(parents=True, exist_ok=True)
    manifest = {
        "id": pack_id,
        "name": pack_id,
        "version": "1.0.0",
        "govkit_min_version": "0.0.0",
        "extension_type": "skills",
        "contract_sets": [],
        "capability_pack": {
            "schema_version": 1,
            "provides": [pack_id],
            "requires": [],
            "conflicts": [],
            "resources": resources,
        },
    }
    for resource in resources:
        path = root / resource["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text((files or {}).get(resource["path"], f"# {resource['path']}\n"))
    (root / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    return root


def stacked(stack, destination=TECH, **extra):
    return {
        "path": f"stacks/{stack}/TECH_STACK.md",
        "kind": "contract",
        "install_to": destination,
        "stacks": [stack],
        **extra,
    }


COMMON = {"path": "contracts/BOUNDARIES.md", "kind": "contract", "install_to": BOUNDARIES}
TWO_STACKS = [COMMON, stacked("go-gin"), stacked("python-fastapi")]


def project(stack, project_type="api", capabilities=("sample",), agent="claude-code"):
    return parse_profile(
        {
            "schema_version": 1,
            "source": {"reference": "policy.md", "authority": "accepted"},
            "repository": {"id": "service", "project_type": project_type, "stack": stack},
            "integrations": {"agent": agent, "ci": "github"},
            "capabilities": [{"id": c} for c in capabilities],
            "policy": {
                "source": {"reference": "policy.md", "authority": "accepted"},
                "required_checks": [],
            },
        }
    )


def _preview(tmp_path, stack, resources=TWO_STACKS, **profile):
    source = make(tmp_path / "source", resources)
    target = tmp_path / "consumer"
    path = write_profile(target, project(stack, **profile))
    return target, preview_install(path, target, (load_pack(source),), govkit_version="0.25.0")


# --- selection ---------------------------------------------------------------------


@pytest.mark.parametrize("stack", ["go-gin", "python-fastapi"])
def test_the_file_of_the_profiles_stack_is_written(tmp_path, stack):
    target, preview = _preview(tmp_path, stack)
    assert preview.resolution.ready and preview.notices == ()
    apply_install(preview)
    assert (target / TECH).read_text() == f"# stacks/{stack}/TECH_STACK.md\n"
    assert (target / BOUNDARIES).is_file()
    lock = json.loads((target / ".govkit/pack-lock.json").read_text())
    assert sorted(lock["project_files"]) == [BOUNDARIES, TECH]
    report = verify_lock(target)
    assert report.ready and dict(report.project_files) == {BOUNDARIES: "current", TECH: "current"}


def test_a_profile_with_no_stack_gets_no_stack_file_and_is_told(tmp_path):
    target, preview = _preview(tmp_path, None)
    assert preview.resolution.ready
    assert preview.notices == (f"sample: not written because the profile states no stack: {TECH}",)
    apply_install(preview)
    assert not (target / TECH).exists() and (target / BOUNDARIES).is_file()
    assert verify_lock(target).ready


@pytest.mark.parametrize(
    ("stack", "reason"),
    [
        (None, "the profile states no stack"),
        ("rust-axum", "no file is for the profile's stack rust-axum"),
    ],
)
def test_a_profile_with_no_agent_is_told_too(tmp_path, stack, reason):
    """Found in review (pull request 359): a project file needs no agent."""
    target, preview = _preview(tmp_path, stack, agent=None)
    assert preview.resolution.ready
    assert preview.notices == (f"sample: not written because {reason}: {TECH}",)
    apply_install(preview)
    assert not (target / TECH).exists() and (target / BOUNDARIES).is_file()


def test_a_typed_file_with_no_project_type_and_no_agent_is_told(tmp_path):
    typed = {**COMMON, "project_types": ["api"]}
    target, preview = _preview(tmp_path, None, resources=[typed], agent=None, project_type=None)
    assert preview.notices == (
        f"sample: not written because the profile states no project type: {BOUNDARIES}",
    )


def test_a_stack_no_resource_names_gets_no_stack_file_and_is_told(tmp_path):
    target, preview = _preview(tmp_path, "rust-axum")
    assert preview.resolution.ready
    assert preview.notices == (
        f"sample: not written because no file is for the profile's stack rust-axum: {TECH}",
    )
    apply_install(preview)
    assert not (target / TECH).exists()


def test_a_stack_file_for_another_project_type_is_not_written_and_adds_no_notice(tmp_path):
    resources = [COMMON, stacked("python-dbt", "docs/data/architecture/TECH_STACK.md", project_types=["data"])]  # fmt: skip
    target, preview = _preview(tmp_path, "go-gin", resources)
    assert preview.resolution.ready and preview.notices == ()
    apply_install(preview)
    assert not (target / "docs/data").exists()


def test_both_the_project_type_and_the_stack_must_select_the_file(tmp_path):
    resources = [stacked("go-gin", project_types=["api"])]
    target, preview = _preview(tmp_path, "go-gin", resources, project_type="data")
    apply_install(preview)
    assert not (target / TECH).exists()


def test_a_file_for_several_stacks_is_written_for_each(tmp_path):
    shared = {**stacked("go-gin"), "stacks": ["go-gin", "python-fastapi"]}
    target, preview = _preview(tmp_path, "python-fastapi", [shared])
    apply_install(preview)
    assert (target / TECH).is_file()


def test_the_file_of_a_stack_the_profile_left_is_not_deleted(tmp_path):
    target, preview = _preview(tmp_path, "go-gin")
    apply_install(preview)
    path = write_profile(target, project(None))
    again = preview_install(
        path, target, (load_pack(tmp_path / "source"),), govkit_version="0.25.0"
    )
    apply_install(again)
    assert (target / TECH).is_file()
    lock = json.loads((target / ".govkit/pack-lock.json").read_text())
    assert sorted(lock["project_files"]) == [BOUNDARIES]


# --- the manifest ------------------------------------------------------------------


def test_two_files_for_one_destination_need_stacks_that_do_not_overlap(tmp_path):
    overlap = {**stacked("python-fastapi"), "stacks": ["python-fastapi", "go-gin"]}
    with pytest.raises(PackError, match="Duplicate project file destination"):
        load_pack(make(tmp_path / "a", [stacked("go-gin"), overlap]))
    unstacked = {"path": "contracts/TECH_STACK.md", "kind": "contract", "install_to": TECH}
    with pytest.raises(PackError, match="Duplicate project file destination"):
        load_pack(make(tmp_path / "b", [stacked("go-gin"), unstacked]))
    with pytest.raises(PackError, match="Duplicate project file destination"):
        load_pack(make(tmp_path / "c", [unstacked, stacked("go-gin")]))


@pytest.mark.parametrize(
    "stacks", [[], ["go-gin", "go-gin"], [7], "go-gin", ["Go Gin"], ["../x"], [""]]
)
def test_unusable_stacks_are_refused(tmp_path, stacks):
    with pytest.raises(PackError):
        load_pack(make(tmp_path / "source", [{**stacked("go-gin"), "stacks": stacks}]))


def test_stacks_without_a_destination_are_refused(tmp_path):
    resource = {"path": "contracts/A.md", "kind": "contract", "stacks": ["go-gin"]}
    with pytest.raises(PackError):
        load_pack(make(tmp_path / "source", [resource]))


@pytest.mark.parametrize("schema", ["capability-pack", "extension-manifest"])
def test_both_manifest_schemas_state_the_key(schema):
    text = (paths.GOVERNANCE_DIR / "schemas" / f"{schema}.schema.json").read_text("utf-8")
    document = json.loads(text)
    block = document if schema == "capability-pack" else document["properties"]["capability_pack"]
    resource = block["properties"]["resources"]["items"]
    assert resource["dependentRequired"]["stacks"] == ["install_to"]
    check = Draft202012Validator({**resource, "$defs": document.get("$defs", {})})
    good = {"path": "a.md", "kind": "contract", "install_to": "docs/a.md", "stacks": ["go-gin"]}
    assert not list(check.iter_errors(good))
    for bad in ([], ["go-gin", "go-gin"], ["Go Gin"], "go-gin"):
        assert list(check.iter_errors({**good, "stacks": bad})), bad
    assert list(check.iter_errors({"path": "a.md", "kind": "contract", "stacks": ["go-gin"]}))


# --- two packs ---------------------------------------------------------------------


def _two(tmp_path, stack):
    one = load_pack(make(tmp_path / "one", [stacked("go-gin")], pack_id="one"))
    two = load_pack(make(tmp_path / "two", [stacked("python-fastapi")], pack_id="two"))
    return resolve_packs(project(stack, capabilities=("one", "two")), (one, two), govkit_version="0.25.0")  # fmt: skip


def test_two_packs_that_write_one_destination_for_different_stacks_do_not_collide(tmp_path):
    assert _two(tmp_path, "go-gin").ready


def test_two_packs_that_write_one_destination_for_the_profiles_stack_collide(tmp_path):
    one = load_pack(make(tmp_path / "one", [stacked("go-gin")], pack_id="one"))
    two = load_pack(make(tmp_path / "two", [stacked("go-gin")], pack_id="two"))
    resolution = resolve_packs(
        project("go-gin", capabilities=("one", "two")), (one, two), govkit_version="0.25.0"
    )
    assert [d.code for d in resolution.decisions] == ["duplicate-project-file"]


# --- no key, no change -------------------------------------------------------------


def test_a_pack_without_the_key_writes_the_same_lock_for_any_stack(tmp_path):
    locks = []
    for name, stack in (("a", None), ("b", "go-gin")):
        source = make(tmp_path / name / "source", [COMMON])
        target = tmp_path / name / "consumer"
        path = write_profile(target, project(stack))
        preview = preview_install(path, target, (load_pack(source),), govkit_version="0.25.0")
        assert preview.notices == ()
        apply_install(preview)
        lock = json.loads((target / ".govkit/pack-lock.json").read_text())
        locks.append(
            {k: v for k, v in lock.items() if k not in ("profile_digest", "resolution_digest")}
        )
    assert locks[0]["project_files"] == locks[1]["project_files"]
    assert locks[0]["files"] == locks[1]["files"]
