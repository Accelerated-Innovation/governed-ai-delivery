"""The setup command installs only one native skill, without profile or marker."""

import os
from pathlib import Path

import pytest
import yaml

from cli.agent_layout import AGENT_LAYOUTS
from cli.govkit import main
from tests.test_pack_store import snapshot


def invoke(monkeypatch, capsys, *args, code=0):
    monkeypatch.setattr("sys.argv", ["govkit", "setup", *map(str, args)])
    try:
        main()
        status = 0
    except SystemExit as exc:
        status = exc.code
    result = capsys.readouterr()
    assert status == code, result
    return result.err if code else result.out


@pytest.mark.parametrize("agent", AGENT_LAYOUTS)
@pytest.mark.parametrize("existing", [False, True])
def test_only_skill_installed_at_selected_root(
    tmp_path, monkeypatch, capsys, agent, existing
):
    root = tmp_path / "apps" / "orders api"
    root.mkdir(parents=True)
    layout = AGENT_LAYOUTS[agent]
    if existing:
        for relative in [
            layout.instruction_file,
            ".govkit/marker.json",
            ".govkit/profile.yaml",
            ".github/workflows/test.yml",
            "app.py",
            f"{layout.skills_dir}/other/SKILL.md",
        ]:
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("project owned")
    monkeypatch.chdir(tmp_path)
    args = ["--agent", agent, "--target", root.relative_to(tmp_path)]
    expected = root / layout.skills_dir / "govkit-setup/SKILL.md"
    before = snapshot(tmp_path)
    tree = sorted(tmp_path.rglob("*"))
    preview = invoke(monkeypatch, capsys, *args, "--preview")
    assert "would install" in preview and str(expected) in preview
    assert sorted(tmp_path.rglob("*")) == tree and snapshot(tmp_path) == before
    result = invoke(monkeypatch, capsys, *args)
    assert "installed" in result and str(expected) in result
    assert "Use the govkit-setup skill" in result
    after = snapshot(tmp_path)
    assert before.items() <= after.items()
    additions = {expected.relative_to(tmp_path).as_posix()}
    if not existing:  # The existing fixture carries a legacy marker.
        additions.add((root / ".govkit/installation.json").relative_to(tmp_path).as_posix())
    assert set(after) - set(before) == additions
    assert (
        yaml.safe_load(expected.read_text(encoding="utf-8").split("---", 2)[1])["name"]
        == "govkit-setup"
    )
    for extra in (["--preview"], []):
        assert "already installed" in invoke(monkeypatch, capsys, *args, *extra)
        assert snapshot(tmp_path) == after


@pytest.mark.parametrize(
    "args", [[], ["--agent", "other"], ["--agent", "codex", "--force"]]
)
def test_bad_arguments_do_not_install(tmp_path, monkeypatch, capsys, args):
    monkeypatch.chdir(tmp_path)
    invoke(monkeypatch, capsys, *args, code=2)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "case",
    [
        "missing",
        "file",
        "ancestor",
        "empty",
        "different",
        "extra",
        "target_link",
        "parent_link",
        "skill_link",
        "file_link",
    ],
)
def test_collisions_are_protected(tmp_path, monkeypatch, capsys, case):
    root = tmp_path / "repo"
    outside = tmp_path / "other"
    outside.mkdir()
    if case == "target_link":
        root.symlink_to(outside, target_is_directory=True)
    elif case == "file":
        root.touch()
    elif case != "missing":
        root.mkdir()
    dest = root / ".agents/skills/govkit-setup"
    args = ["--agent", "codex", "--target", root]
    if case == "ancestor":
        (root / ".agents").touch()
    elif case == "parent_link":
        (root / ".agents").symlink_to(outside, target_is_directory=True)
    elif case == "skill_link":
        dest.parent.mkdir(parents=True)
        dest.symlink_to(outside, target_is_directory=True)
    elif case == "extra":
        invoke(monkeypatch, capsys, *args)
        (dest / "notes.md").touch()
    elif case in {"empty", "different", "file_link"}:
        dest.mkdir(parents=True)
        if case == "different":
            (dest / "SKILL.md").write_text("Keep my own edits")
        if case == "file_link":
            (dest / "SKILL.md").symlink_to(outside / "missing")
    before = snapshot(tmp_path)
    tree = sorted(tmp_path.rglob("*"))
    for extra in ([], ["--preview"]):
        assert "Error" in invoke(monkeypatch, capsys, *args, *extra, code=1)
        assert snapshot(tmp_path) == before and sorted(tmp_path.rglob("*")) == tree


def test_publish_failure_cleans_up_only_new_paths(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".agents").mkdir()

    def interrupt(*args, **kwargs):
        raise OSError("interrupted")

    monkeypatch.setattr(os, "link", interrupt)
    assert "interrupted" in invoke(monkeypatch, capsys, "--agent", "codex", code=1)
    assert list(tmp_path.rglob("*")) == [tmp_path / ".agents"]


def test_concurrent_file_wins(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    link = os.link

    def concurrent_install(source, dest):
        Path(dest).write_text("somebody else's skill")
        link(source, dest)

    monkeypatch.setattr(os, "link", concurrent_install)
    invoke(monkeypatch, capsys, "--agent", "codex", code=1)
    assert (
        tmp_path / ".agents/skills/govkit-setup/SKILL.md"
    ).read_text() == "somebody else's skill"
    assert len(snapshot(tmp_path)) == 1


@pytest.mark.parametrize(
    "payload", [None, "missing header", "---\nname: other\n---\nbody"]
)
def test_invalid_bundle_fails_before_any_write(tmp_path, monkeypatch, capsys, payload):
    source = tmp_path / "SKILL.md"
    if payload:
        source.write_text(payload)
    target = tmp_path / "empty"
    target.mkdir()
    monkeypatch.setattr("cli.setup_skill._SOURCE", source)
    invoke(monkeypatch, capsys, "--agent", "claude-code", "--target", target, code=1)
    assert not list(target.iterdir())
