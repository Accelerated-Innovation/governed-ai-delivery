"""Review profile metadata with transactional installation history."""

import json
import os

import pytest
import yaml

from cli.profile_store import apply_profile, preview_materialization
from cli.profiles import ProfileError, load_resolution
from tests.test_profiles import profile_document


def snapshot(root):
    return {
        p.relative_to(root).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns)
        for p in root.rglob("*")
        if p.is_file()
    }


def setup(tmp_path):
    source = tmp_path / "input.yaml"
    source.write_text(yaml.safe_dump(profile_document()))
    target = tmp_path / "consumer"
    target.mkdir()
    (target / "user.txt").write_text("user owned")
    return source, target


def test_preview_no_writes_apply_is_idempotent_and_preserves_legacy_marker(tmp_path):
    source, target = setup(tmp_path)
    (target / ".govkit").mkdir()
    (target / ".govkit/marker.json").write_text('{"agent":"codex","options":{"level":"4"}}')
    before = snapshot(target)
    preview = preview_materialization(source, target)
    assert snapshot(target) == before
    assert {op.path: op.action for op in preview.operations} == {
        ".govkit/profile.yaml": "create",
        ".govkit/resolution.json": "create",
    }
    apply_profile(preview)
    after = snapshot(target)
    assert all(after[key] == value for key, value in before.items())
    assert set(after) - set(before) == {".govkit/profile.yaml", ".govkit/resolution.json"}
    assert (
        load_resolution(target / ".govkit/resolution.json").profile_digest
        == preview.resolution.profile_digest
    )
    apply_profile(preview_materialization(target / ".govkit/profile.yaml", target))
    assert snapshot(target) == after


@pytest.mark.parametrize(
    "field,value",
    [("agent", "copilot"), ("ci", "azure"), ("level", "4"), ("stack", "python-fastapi")],
)
def test_explicit_flags_conflict_instead_of_overriding_profile(tmp_path, field, value):
    source, target = setup(tmp_path)
    before = snapshot(target)
    with pytest.raises(ProfileError, match=field):
        preview_materialization(source, target, overrides={field: value})
    assert snapshot(target) == before


@pytest.mark.parametrize("path", [".govkit/profile.yaml", ".govkit/resolution.json"])
def test_preexisting_user_file_is_protected_before_any_write(tmp_path, path):
    source, target = setup(tmp_path)
    (target / ".govkit").mkdir()
    (target / path).write_text("user-owned content")
    before = snapshot(target)
    preview = preview_materialization(source, target)
    assert any(op.path == path and op.action == "protected" for op in preview.operations)
    with pytest.raises(ProfileError, match="protected"):
        apply_profile(preview)
    assert snapshot(target) == before


@pytest.mark.parametrize("change", ["source", "destination", "symlink"])
def test_apply_rejects_stale_preview_without_writing(tmp_path, change):
    source, target = setup(tmp_path)
    preview = preview_materialization(source, target)
    if change == "source":
        source.write_text(source.read_text() + "\n# changed since preview\n")
    elif change == "destination":
        (target / ".govkit").mkdir()
        (target / ".govkit/profile.yaml").write_text("new user file")
    else:
        outside = tmp_path / "outside"
        outside.mkdir()
        (target / ".govkit").symlink_to(outside, target_is_directory=True)
    before = snapshot(target)
    with pytest.raises(ProfileError, match="(?i)stale|symlink"):
        apply_profile(preview)
    assert snapshot(target) == before
    if change == "symlink":
        assert list(outside.iterdir()) == []


def test_unresolved_profile_refuses_materialization(tmp_path):
    source, target = setup(tmp_path)
    document = profile_document()
    document["capabilities"][0]["requires"] = ["missing"]
    source.write_text(yaml.safe_dump(document))
    preview = preview_materialization(source, target)
    assert not preview.resolution.ready
    with pytest.raises(ProfileError, match="unresolved"):
        apply_profile(preview)
    assert not (target / ".govkit").exists()


def test_editing_accepted_profile_in_place_updates_only_generated_resolution(tmp_path):
    source, target = setup(tmp_path)
    apply_profile(preview_materialization(source, target))
    profile_path = target / ".govkit/profile.yaml"
    document = yaml.safe_load(profile_path.read_text())
    document["policy"]["required_checks"].append({"id": "audit"})
    profile_path.write_text("# keep my comment\n" + yaml.safe_dump(document))
    before = snapshot(target)
    preview = preview_materialization(profile_path, target)
    assert [op.action for op in preview.operations] == ["preserve", "update"]
    apply_profile(preview)
    after = snapshot(target)
    assert after[".govkit/profile.yaml"] == before[".govkit/profile.yaml"]
    assert {
        c["id"]
        for c in json.loads(after[".govkit/resolution.json"][0])["plan"]["selections"]["checks"]
    } == {"security", "audit"}


def test_second_write_failure_rolls_back_and_cleans_staging_files(tmp_path, monkeypatch):
    source, target = setup(tmp_path)
    preview = preview_materialization(source, target)
    real_replace = os.replace

    def fail_resolution(source_path, destination):
        if destination.name == "resolution.json":
            raise OSError("injected disk failure")
        return real_replace(source_path, destination)

    monkeypatch.setattr(os, "replace", fail_resolution)
    before = snapshot(target)
    with pytest.raises(ProfileError, match="injected disk failure"):
        apply_profile(preview)
    assert snapshot(target) == before
    assert not (target / ".govkit").exists()


def test_hand_edited_generated_record_is_protected(tmp_path):
    source, target = setup(tmp_path)
    apply_profile(preview_materialization(source, target))
    record_path = target / ".govkit/resolution.json"
    data = json.loads(record_path.read_text())
    data["plan"]["selections"]["checks"] = []
    record_path.write_text(json.dumps(data))
    before = snapshot(target)
    preview = preview_materialization(source, target)
    assert preview.operations[1].action == "protected"
    with pytest.raises(ProfileError, match="protected"):
        apply_profile(preview)
    assert snapshot(target) == before


@pytest.mark.parametrize(
    "metadata",
    [
        {"status": "available", "latest": "99.0.0"},
        {"status": "stale", "as_of": "2000-01-01"},
        {"status": "unavailable"},
    ],
)
def test_release_cache_and_lock_are_not_read_as_current_policy_or_modified(
    tmp_path, monkeypatch, metadata
):
    source, target = setup(tmp_path)
    managed = target / ".govkit"
    managed.mkdir()
    cache, lock = managed / "releases.json", managed / "lock.json"
    cache.write_text(json.dumps(metadata))
    lock.write_text('{"intentional_pin":"0.21.1"}')
    before = snapshot(target)
    path_type = type(cache)
    real_open = path_type.open

    def guarded_open(path, *args, **kwargs):
        if path in (cache, lock):
            raise AssertionError("Profile command inspected unrelated release/lock state")
        return real_open(path, *args, **kwargs)

    with monkeypatch.context() as guard:
        guard.setattr(path_type, "open", guarded_open)
        preview = preview_materialization(source, target)
        assert preview.resolution.ready
        assert preview.resolution.release_metadata_status == "not-queried"
        apply_profile(preview)
    after = snapshot(target)
    assert after[".govkit/releases.json"] == before[".govkit/releases.json"]
    assert after[".govkit/lock.json"] == before[".govkit/lock.json"]


def _other_profile(tmp_path):
    document = profile_document()
    document["integrations"]["ci"] = "azure"
    other = tmp_path / "other.yaml"
    other.write_text(yaml.safe_dump(document))
    return other


def test_a_different_profile_file_is_refused_with_the_supported_step(tmp_path):
    source, target = setup(tmp_path)
    apply_profile(preview_materialization(source, target))
    before = snapshot(target)
    preview = preview_materialization(_other_profile(tmp_path), target)
    with pytest.raises(ProfileError) as refusal:
        apply_profile(preview)
    message = str(refusal.value)
    assert "protected" in message
    assert ".govkit/profile.yaml" in message
    assert "edit" in message and "without --profile" in message
    # The step names the target that was refused, not the current directory.
    assert f"govkit profile preview --target {target}" in message
    assert f"govkit profile apply --target {target}" in message
    assert f"edit {target / '.govkit/profile.yaml'} itself" in message
    assert snapshot(target) == before


def test_a_file_that_is_not_a_profile_is_not_called_one(tmp_path):
    source, target = setup(tmp_path)
    (target / ".govkit").mkdir()
    (target / ".govkit/profile.yaml").write_text("user-owned content")
    with pytest.raises(ProfileError) as refusal:
        apply_profile(preview_materialization(source, target))
    message = str(refusal.value)
    assert "holds a different profile" not in message
    assert ".govkit/profile.yaml differs from the profile given" in message
    assert "without --profile" in message


def test_the_supported_step_quotes_a_target_with_a_space(tmp_path):
    source, _ = setup(tmp_path)
    target = tmp_path / "my repo"
    target.mkdir()
    apply_profile(preview_materialization(source, target))
    with pytest.raises(ProfileError) as refusal:
        apply_profile(preview_materialization(_other_profile(tmp_path), target))
    assert f"govkit profile apply --target '{target}'" in str(refusal.value)


def test_the_supported_step_changes_an_accepted_profile(tmp_path):
    source, target = setup(tmp_path)
    apply_profile(preview_materialization(source, target))
    accepted = target / ".govkit/profile.yaml"
    accepted.write_bytes(_other_profile(tmp_path).read_bytes())
    preview = preview_materialization(accepted, target)
    assert {op.path: op.action for op in preview.operations} == {
        ".govkit/profile.yaml": "preserve",
        ".govkit/resolution.json": "update",
    }
    apply_profile(preview)
    assert (
        load_resolution(target / ".govkit/resolution.json").profile_digest
        == preview.resolution.profile_digest
    )


def test_a_protected_resolution_record_is_named_without_the_profile_step(tmp_path):
    source, target = setup(tmp_path)
    (target / ".govkit").mkdir()
    (target / ".govkit/resolution.json").write_text("user-owned content")
    with pytest.raises(ProfileError) as refusal:
        apply_profile(preview_materialization(source, target))
    message = str(refusal.value)
    assert ".govkit/resolution.json" in message and "protected" in message
    assert "without --profile" not in message


def test_manual_profile_tracks_existing_input_and_rejects_stale_history(tmp_path):
    from cli.installation import RECEIPT, read_receipt

    source, target = setup(tmp_path)
    path = target / ".govkit/profile.yaml"
    path.parent.mkdir()
    path.write_bytes(source.read_bytes())
    apply_profile(preview_materialization(path, target))
    receipt = target / RECEIPT
    record = read_receipt(receipt.read_bytes())
    assert record["files"][".govkit/profile.yaml"]["restoration"] == "preserve"
    assert record["files"][".govkit/resolution.json"]["restoration"] == "managed"
    assert not record["directories"]
    unchanged = snapshot(target)
    apply_profile(preview_materialization(path, target))
    assert snapshot(target) == unchanged

    stale = preview_materialization(path, target)
    receipt.write_bytes(receipt.read_bytes() + b" ")
    damaged = snapshot(target)
    with pytest.raises(ProfileError, match="Stale profile preview"):
        apply_profile(stale)
    with pytest.raises(ProfileError, match="installation.json"):
        apply_profile(preview_materialization(path, target))
    assert snapshot(target) == damaged


def test_history_is_committed_with_the_profile_or_neither(tmp_path, monkeypatch):
    source, target = setup(tmp_path)
    initial = snapshot(target)
    replace = os.replace

    def fail_receipt(src, dst):
        if dst.name == "installation.json":
            raise OSError("disk full")
        replace(src, dst)

    monkeypatch.setattr(os, "replace", fail_receipt)
    with pytest.raises(ProfileError, match="disk full"):
        apply_profile(preview_materialization(source, target))
    assert snapshot(target) == initial and not (target / ".govkit").exists()
