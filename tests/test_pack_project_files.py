"""A pack resource may be a project file (#352, increment C1, ADR 0047).

The pack writes it when it is absent and replaces it only while it is
unedited. An edited or pre-existing file is left, and never stops the apply.
Synthetic packs exercise changes of provider and version independently of bundled packs.
"""

import json
import os

import pytest
import yaml

from cli.pack_loading import PackError, load_pack
from cli.pack_resolution import resolve_packs
from cli.pack_store import apply_install, preview_install, verify_lock
from cli.profiles import parse_profile
from cli.schema_validation import content_digest
from tests.test_pack_store import write_profile

BOUNDARIES = "docs/backend/architecture/BOUNDARIES.md"
MVVM = "docs/ui/architecture/MVVM_CONTRACT.md"
COMMON = "docs/GLOSSARY.md"
V1 = "# Boundaries\n\nVersion one.\n"
V2 = "# Boundaries\n\nVersion two.\n"


def make(root, *, boundaries=V1, version="1.0.0", pack_id="sample", resources=None):
    root.mkdir(parents=True, exist_ok=True)
    if resources is None:
        resources = [
            {"path": "guide.md", "kind": "advisory"},
            {
                "path": "contracts/BOUNDARIES.md",
                "kind": "contract",
                "install_to": BOUNDARIES,
                "project_types": ["api", "cli"],
            },
            {
                "path": "contracts/MVVM_CONTRACT.md",
                "kind": "contract",
                "install_to": MVVM,
                "project_types": ["ui-react"],
            },
            {"path": "contracts/GLOSSARY.md", "kind": "reference", "install_to": COMMON},
        ]
    manifest = {
        "id": pack_id,
        "name": pack_id,
        "version": version,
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
    (root / "contracts").mkdir(exist_ok=True)
    (root / "guide.md").write_text("# Guide\n")
    (root / "contracts/BOUNDARIES.md").write_text(boundaries)
    (root / "contracts/MVVM_CONTRACT.md").write_text("# MVVM\n")
    (root / "contracts/GLOSSARY.md").write_text("# Glossary\n")
    (root / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    return root


def project(project_type, capabilities=("sample",)):
    return parse_profile(
        {
            "schema_version": 1,
            "source": {"reference": "policy.md", "authority": "accepted"},
            "repository": {"id": "service", "project_type": project_type, "stack": None},
            "integrations": {"agent": "claude-code", "ci": "github"},
            "capabilities": [{"id": c} for c in capabilities],
            "policy": {
                "source": {"reference": "policy.md", "authority": "accepted"},
                "required_checks": [],
            },
        }
    )


def _preview(tmp_path, project_type="api", **pack):
    source = make(tmp_path / "source", **pack)
    target = tmp_path / "consumer"
    path = write_profile(target, project(project_type))
    return target, preview_install(path, target, (load_pack(source),), govkit_version="0.25.0")


def _actions(preview):
    return {op.path: op.action for op in preview.operations if not op.path.startswith(".govkit/")}


def _lock(target):
    return json.loads((target / ".govkit/pack-lock.json").read_text())


# --- written when absent ---------------------------------------------------------


def test_a_project_file_is_written_for_its_project_types(tmp_path):
    target, preview = _preview(tmp_path)
    assert _actions(preview) == {BOUNDARIES: "write", COMMON: "write"}
    apply_install(preview)
    # The pack's bytes, with no header.
    assert (target / BOUNDARIES).read_text() == V1
    assert (target / COMMON).read_text() == "# Glossary\n"
    assert not (target / MVVM).exists()


def test_the_lock_records_the_digest_written_and_does_not_own_the_file(tmp_path):
    target, preview = _preview(tmp_path)
    apply_install(preview)
    lock = _lock(target)
    assert lock["project_files"] == {
        BOUNDARIES: content_digest(V1.encode()),
        COMMON: content_digest(b"# Glossary\n"),
    }
    assert BOUNDARIES not in lock["files"] and BOUNDARIES not in lock["owners"]
    # The pinned copy is still an owned resource.
    assert any(name.endswith("/contracts/BOUNDARIES.md") for name in lock["files"])


def test_a_second_apply_finds_every_project_file_current(tmp_path):
    target, preview = _preview(tmp_path)
    apply_install(preview)
    _, again = _preview(tmp_path)
    assert _actions(again) == {BOUNDARIES: "current", COMMON: "current"}
    before = os.stat(target / BOUNDARIES).st_mtime_ns
    apply_install(again)
    assert os.stat(target / BOUNDARIES).st_mtime_ns == before


def test_a_profile_with_no_project_type_gets_no_typed_file_and_is_told(tmp_path):
    target, preview = _preview(tmp_path, None)
    assert _actions(preview) == {COMMON: "write"}
    (notice,) = preview.notices
    assert BOUNDARIES in notice and MVVM in notice and "project type" in notice


# --- replaced only while unedited ------------------------------------------------


def test_an_unedited_project_file_is_updated_by_a_newer_pack(tmp_path):
    target, preview = _preview(tmp_path)
    apply_install(preview)
    _, newer = _preview(tmp_path, boundaries=V2, version="1.1.0")
    assert _actions(newer)[BOUNDARIES] == "update"
    apply_install(newer)
    assert (target / BOUNDARIES).read_text() == V2
    assert _lock(target)["project_files"][BOUNDARIES] == content_digest(V2.encode())


def test_an_edited_project_file_is_left_and_never_stops_the_apply(tmp_path):
    target, preview = _preview(tmp_path)
    apply_install(preview)
    (target / BOUNDARIES).write_text(V1 + "\nOur own rule.\n")
    _, newer = _preview(tmp_path, boundaries=V2, version="1.1.0")
    assert _actions(newer)[BOUNDARIES] == "left"
    assert "protected" not in _actions(newer).values()
    apply_install(newer)
    assert (target / BOUNDARIES).read_text() == V1 + "\nOur own rule.\n"
    # The lock still follows the pack, so it replays from the manifests alone.
    assert _lock(target)["project_files"][BOUNDARIES] == content_digest(V2.encode())
    # And the file stays left on every later apply.
    _, later = _preview(tmp_path, boundaries=V2, version="1.1.0")
    assert _actions(later)[BOUNDARIES] == "left"


def test_a_file_that_was_there_before_the_pack_is_left(tmp_path):
    target = tmp_path / "consumer"
    (target / "docs/backend/architecture").mkdir(parents=True)
    (target / BOUNDARIES).write_text("The team's own boundaries.\n")
    target, preview = _preview(tmp_path)
    assert _actions(preview) == {BOUNDARIES: "left", COMMON: "write"}
    apply_install(preview)
    assert (target / BOUNDARIES).read_text() == "The team's own boundaries.\n"


def test_a_file_that_already_holds_the_packs_bytes_is_current(tmp_path):
    """ADR 0047 retains the same update policy even though history records the origin."""
    target = tmp_path / "consumer"
    (target / "docs/backend/architecture").mkdir(parents=True)
    (target / BOUNDARIES).write_text(V1)
    target, preview = _preview(tmp_path)
    assert _actions(preview)[BOUNDARIES] == "current"
    apply_install(preview)
    _, newer = _preview(tmp_path, boundaries=V2, version="1.1.0")
    assert _actions(newer)[BOUNDARIES] == "update"


def test_a_destination_that_is_not_a_regular_file_is_left(tmp_path):
    target = tmp_path / "consumer"
    (target / BOUNDARIES).mkdir(parents=True)
    target, preview = _preview(tmp_path)
    assert _actions(preview)[BOUNDARIES] == "left"
    apply_install(preview)
    assert (target / BOUNDARIES).is_dir()


def test_a_destination_reached_through_a_link_is_left(tmp_path):
    target = tmp_path / "consumer"
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (target / "docs/backend").mkdir(parents=True)
    (target / "docs/backend/architecture").symlink_to(elsewhere, target_is_directory=True)
    target, preview = _preview(tmp_path)
    assert _actions(preview)[BOUNDARIES] == "left"
    apply_install(preview)
    assert list(elsewhere.iterdir()) == []


# --- never deleted, never drift --------------------------------------------------


def test_a_project_file_that_leaves_the_selection_is_not_deleted(tmp_path):
    target, preview = _preview(tmp_path)
    apply_install(preview)
    fewer = [
        {"path": "guide.md", "kind": "advisory"},
        {"path": "contracts/GLOSSARY.md", "kind": "reference", "install_to": COMMON},
    ]
    _, newer = _preview(tmp_path, version="2.0.0", resources=fewer)
    assert BOUNDARIES not in _actions(newer)
    apply_install(newer)
    assert (target / BOUNDARIES).read_text() == V1
    assert BOUNDARIES not in _lock(target)["project_files"]


def test_verify_reports_a_project_files_state_and_never_drift(tmp_path):
    target, preview = _preview(tmp_path)
    apply_install(preview)
    first = verify_lock(target)
    assert first.ready
    assert dict(first.project_files) == {BOUNDARIES: "current", COMMON: "current"}
    (target / BOUNDARIES).write_text("edited\n")
    (target / COMMON).unlink()
    after = verify_lock(target)
    assert after.ready and after.decisions == ()
    # A missing file is a state: the next apply writes it (C-D8).
    assert dict(after.project_files) == {BOUNDARIES: "left", COMMON: "write"}
    _, again = _preview(tmp_path)
    assert _actions(again) == {BOUNDARIES: "left", COMMON: "write"}


def test_a_lock_whose_project_files_were_edited_does_not_replay(tmp_path):
    target, preview = _preview(tmp_path)
    apply_install(preview)
    path = target / ".govkit/pack-lock.json"
    lock = json.loads(path.read_text())
    lock["project_files"][BOUNDARIES] = "0" * 64
    path.write_text(json.dumps(lock, sort_keys=True, separators=(",", ":")) + "\n")
    result = verify_lock(target)
    assert [d.code for d in result.decisions] == ["invalid-lock"]


# --- no key, no change -----------------------------------------------------------


def test_a_pack_that_states_no_destination_adds_nothing(tmp_path):
    plain = [{"path": "guide.md", "kind": "advisory"}]
    target, preview = _preview(tmp_path, resources=plain)
    apply_install(preview)
    assert "project_files" not in _lock(target)
    assert preview.notices == ()
    assert verify_lock(target).project_files == ()


# --- what a manifest may state ---------------------------------------------------


def _resource(**extra):
    return [{"path": "contracts/BOUNDARIES.md", "kind": "contract", **extra}]


@pytest.mark.parametrize(
    "extra",
    [
        {"install_to": "../outside.md"},
        {"install_to": "/etc/outside.md"},
        {"install_to": ".govkit/profile.yaml"},
        {"install_to": ".govkit/packs/x/y.md"},
        {"install_to": "docs\\BOUNDARIES.md"},
        {"install_to": "docs/a.md", "project_types": []},
        {"install_to": "docs/a.md", "project_types": ["api", "api"]},
        {"install_to": "docs/a.md", "project_types": ["mainframe"]},
        # A pinned-only resource is for every project: a type list means nothing.
        {"project_types": ["api"]},
    ],
)
def test_a_manifest_with_an_unusable_destination_is_refused(tmp_path, extra):
    source = make(tmp_path / "source", resources=_resource(**extra))
    with pytest.raises(PackError):
        load_pack(source)


def test_one_pack_may_not_state_a_destination_twice(tmp_path):
    twice = [
        {"path": "contracts/BOUNDARIES.md", "kind": "contract", "install_to": "docs/a.md"},
        {"path": "contracts/GLOSSARY.md", "kind": "contract", "install_to": "docs/a.md"},
    ]
    with pytest.raises(PackError, match="docs/a.md"):
        load_pack(make(tmp_path / "source", resources=twice))


def _two_packs(tmp_path, project_type, second_types):
    def one(pack_id, types):
        return load_pack(
            make(
                tmp_path / pack_id,
                pack_id=pack_id,
                resources=_resource(install_to=BOUNDARIES, project_types=types),
            )
        )

    catalog = (one("first", ["api"]), one("second", second_types))
    result = resolve_packs(
        project(project_type, ("first", "second")), catalog, govkit_version="0.25.0"
    )
    return [d.code for d in result.decisions]


def test_two_selected_packs_may_not_write_the_same_project_file(tmp_path):
    assert _two_packs(tmp_path, "api", ["api", "cli"]) == ["duplicate-project-file"]


def test_a_file_for_another_project_type_collides_with_nothing(tmp_path):
    assert _two_packs(tmp_path, "api", ["ui-react"]) == []


# --- review of pull request 356 --------------------------------------------------


def test_one_source_may_not_state_two_destinations(tmp_path):
    """The second entry would replace the first, and a project of the first
    entry's type would get neither file."""
    twice = [
        {
            "path": "contracts/BOUNDARIES.md",
            "kind": "contract",
            "install_to": "docs/api/BOUNDARIES.md",
            "project_types": ["api"],
        },
        {
            "path": "contracts/BOUNDARIES.md",
            "kind": "contract",
            "install_to": "docs/cli/BOUNDARIES.md",
            "project_types": ["cli"],
        },
    ]
    with pytest.raises(PackError, match="contracts/BOUNDARIES.md"):
        load_pack(make(tmp_path / "source", resources=twice))


def test_a_preview_reports_two_packs_that_write_one_file_and_apply_refuses(tmp_path):
    def one(pack_id):
        return load_pack(
            make(tmp_path / pack_id, pack_id=pack_id, resources=_resource(install_to=BOUNDARIES))
        )

    target = tmp_path / "consumer"
    path = write_profile(target, project("api", ("first", "second")))
    preview = preview_install(path, target, (one("first"), one("second")), govkit_version="0.25.0")
    assert [d.code for d in preview.resolution.decisions] == ["duplicate-project-file"]
    assert "duplicate-project-file" in preview.to_json()
    with pytest.raises(PackError, match="unresolved"):
        apply_install(preview)
    assert not (target / BOUNDARIES).exists()


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs POSIX permissions")
def test_a_file_that_cannot_be_read_is_left_and_stops_nothing(tmp_path):
    target, preview = _preview(tmp_path)
    apply_install(preview)
    (target / BOUNDARIES).chmod(0o000)
    try:
        _, newer = _preview(tmp_path, boundaries=V2, version="1.1.0")
        assert _actions(newer)[BOUNDARIES] == "left"
        apply_install(newer)
        result = verify_lock(target)
        assert result.ready and dict(result.project_files)[BOUNDARIES] == "left"
    finally:
        (target / BOUNDARIES).chmod(0o644)
    assert (target / BOUNDARIES).read_text() == V1


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs POSIX permissions")
def test_a_read_only_file_is_left_even_when_unedited(tmp_path):
    target, preview = _preview(tmp_path)
    apply_install(preview)
    (target / BOUNDARIES).chmod(0o444)
    _, newer = _preview(tmp_path, boundaries=V2, version="1.1.0")
    assert _actions(newer)[BOUNDARIES] == "left"
    apply_install(newer)
    assert (target / BOUNDARIES).read_text() == V1


def test_a_project_file_may_not_take_the_place_of_a_resource_the_lock_owns(tmp_path):
    """Otherwise the preview holds a removal and a project file for one path,
    and the apply deletes what the new lock says is there."""
    source = make(tmp_path / "source", resources=[{"path": "guide.md", "kind": "advisory"}])
    (source / "skills/plan").mkdir(parents=True)
    (source / "skills/plan/SKILL.md").write_text("---\nname: sample-plan\ndescription: d\n---\nx\n")
    manifest = yaml.safe_load((source / "manifest.yaml").read_text())
    manifest["skills"] = [{"path": "skills/plan", "install_as": "sample-plan"}]
    (source / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    target = tmp_path / "consumer"
    path = write_profile(target, project("api"))
    apply_install(preview_install(path, target, (load_pack(source),), govkit_version="0.25.0"))
    owned = ".claude/skills/sample-plan/SKILL.md"
    assert (target / owned).is_file()

    del manifest["skills"]
    manifest["version"] = "2.0.0"
    manifest["capability_pack"]["resources"] = [
        {"path": "contracts/GLOSSARY.md", "kind": "reference", "install_to": owned}
    ]
    (source / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    with pytest.raises(PackError, match="owns"):
        preview_install(path, target, (load_pack(source),), govkit_version="0.25.0")
    assert (target / owned).is_file()


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs POSIX permissions")
@pytest.mark.parametrize("held", [True, False])
def test_a_file_in_a_folder_that_cannot_be_written_is_left(tmp_path, held):
    """The apply stages its file in the destination's folder, or in the
    nearest one that exists. Without write access there it could only fail."""
    target = tmp_path / "consumer"
    folder = target / "docs/backend"
    folder.mkdir(parents=True)
    if held:
        (folder / "architecture").mkdir()
        (target / BOUNDARIES).write_text("unedited is not the point here\n")
        folder = folder / "architecture"
    folder.chmod(0o555)
    try:
        target, preview = _preview(tmp_path)
        assert _actions(preview)[BOUNDARIES] == "left"
        apply_install(preview)
        assert (target / COMMON).is_file()
    finally:
        folder.chmod(0o755)


@pytest.mark.parametrize("initial,first", [(None, "write"), (V1, "current"), ("custom\n", "left")])
def test_history_retains_first_origin_even_after_provider_changes(tmp_path, initial, first):
    from cli.installation import RECEIPT, read_receipt

    path = tmp_path / "consumer" / BOUNDARIES
    if initial is not None:
        path.parent.mkdir(parents=True)
        path.write_text(initial)
    target, plan = _preview(tmp_path)
    apply_install(plan)
    record = read_receipt((target / RECEIPT).read_bytes())
    entry = record["files"][BOUNDARIES]
    assert entry["first_action"] == first
    assert entry["initial_exists"] == (initial is not None)
    assert entry["origin"] == ("created" if initial is None else "pre-existing")
    assert entry["restoration"] == "preserve"  # A local pack has no cleanup entitlement.
    assert entry["source"]["template"] is None
    _, update = _preview(tmp_path, boundaries=V2, version="1.1.0")
    apply_install(update)
    updated = read_receipt((target / RECEIPT).read_bytes())["files"][BOUNDARIES]
    assert updated["first_action"] == first
    assert updated["origin"] == entry["origin"]
    if initial in (None, V1):
        assert updated["installed_digest"] == content_digest(V2.encode())
        assert updated["source"]["version"] == "1.1.0"
    else:
        assert updated["installed_digest"] is None

    _, fewer = _preview(
        tmp_path,
        version="2.0.0",
        resources=[
            {"path": "guide.md", "kind": "advisory"},
        ],
    )
    apply_install(fewer)
    assert read_receipt((target / RECEIPT).read_bytes())["files"][BOUNDARIES] == updated
    assert BOUNDARIES not in _lock(target).get("project_files", {})
