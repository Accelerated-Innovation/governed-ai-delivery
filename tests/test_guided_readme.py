"""Keep the public quickstart runnable and the former README sections reachable."""

import json
import re
import shlex
from pathlib import Path

import pytest

from cli.govkit import main

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DOCS = ROOT / "docs"
GITHUB = "https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/"


def destinations(path):
    content = path.read_text(encoding="utf-8")
    for link in re.findall(r"\]\(([^)]+)\)", content):
        href = link.partition("#")[0]
        if href.startswith(GITHUB):
            yield ROOT / href.removeprefix(GITHUB)
        elif href and "://" not in href:
            yield (path.parent / href).resolve()


def test_readme_routes_to_moved_references():
    direct = set(destinations(README))
    index = DOCS / "README.md"
    assert index in direct
    assert DOCS / "GUIDED_SETUP.md" in direct
    assert DOCS / "UNAPPLY.md" in direct & set(destinations(index))
    assert DOCS / "CAPABILITY_ONBOARDING.md" in direct
    linked = direct | set(destinations(index))
    for name in (
        "GUIDED_SETUP",
        "UNAPPLY",
        "CAPABILITY_ONBOARDING",
        "PROJECT_TYPES",
        "ARCHITECTURE_REFERENCE",
        "COMMANDS",
        "LEGACY_INSTALLATION",
        "DELIVERY_WORKFLOWS",
        "TROUBLESHOOTING",
        "GLOSSARY",
        "EXTENSIONS",
        "LEGACY_MIGRATION",
        "MONOREPO_PATTERN",
    ):
        doc = DOCS / f"{name}.md"
        assert doc in linked
        for path in destinations(doc):
            assert path.exists(), (doc, path)
    for path in linked:
        assert path.exists(), path


@pytest.mark.parametrize("existing", [False, True])
def test_first_readme_setup_command_is_self_contained(tmp_path, monkeypatch, capsys, existing):
    text = README.read_text(encoding="utf-8")
    commands = [
        line
        for block in re.findall(r"```bash\n(.*?)\n```", text, re.S)
        for line in block.splitlines()
        if line.startswith("govkit ")
    ]
    assert commands[0] == "govkit --help"
    command = shlex.split(next(line for line in commands if line.startswith("govkit setup ")))
    assert command[:2] == ["govkit", "setup"]
    if existing:
        (tmp_path / "app.py").write_text("print('hello')")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", command)
    main()
    prompt = capsys.readouterr().out.splitlines()[-1]
    assert prompt in text
    assert len(list(tmp_path.rglob("govkit-setup/SKILL.md"))) == 1
    assert [p.name for p in (tmp_path / ".govkit").iterdir()] == ["installation.json"]


def test_direct_readme_install_needs_no_setup_skill(tmp_path, monkeypatch, capsys):
    text = README.read_text(encoding="utf-8")
    blocks = re.findall(r"```bash\n(.*?)\n```", text, re.S)
    direct, model, explicit, component = [
        shlex.split(b) for b in blocks if b.startswith("govkit apply --agent")
    ]
    assert model[-1] == "genai"
    assert component[-2:] == ["--target", "apps/api"]
    assert text.index("govkit-feature-create") < text.index("python -m pip install")
    assert "govkit-feature-refine" in text and "govkit-request-planning" not in text
    assert direct == ["govkit", "apply", "--agent", "codex", "--preset", "spec-driven"]
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", [*direct, "--detect"])
    main()
    assert "No files written" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())
    monkeypatch.setattr("sys.argv", explicit)
    main()
    assert not (tmp_path / ".govkit/marker.json").exists()
    assert (tmp_path / "GOVKIT_SETUP_REVIEW.md").is_file()
    assert (tmp_path / ".govkit/profile.yaml").exists()
    assert (tmp_path / ".govkit/packs").is_dir()
    monkeypatch.setattr("sys.argv", ["govkit", "pack", "verify"])
    main()
    assert not list(tmp_path.rglob("govkit-setup/SKILL.md"))


def test_readme_removal_previews_then_requires_confirmation(tmp_path, monkeypatch, capsys):
    commands = re.findall(
        r"^govkit unapply .*$|^govkit unapply$", README.read_text(encoding="utf-8"), re.M
    )
    preview, execute = map(shlex.split, commands)
    assert preview == ["govkit", "unapply"] and execute == [*preview, "--execute"]
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["govkit", "setup", "--agent", "codex"])
    main()
    capsys.readouterr()
    skill = tmp_path / ".agents/skills/govkit-setup/SKILL.md"
    assert "govkit unapply --target . --json" in skill.read_text(encoding="utf-8")
    monkeypatch.setattr("sys.argv", preview)
    main()
    assert "Preview only" in capsys.readouterr().out and skill.exists()
    monkeypatch.setattr("sys.argv", execute)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)
    answers = iter(["no", "yes"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    main()
    assert "declined" in capsys.readouterr().out and skill.exists()
    main()
    assert "completed" in capsys.readouterr().out and not list(tmp_path.iterdir())


def test_guide_automation_example_uses_the_reviewed_component(tmp_path, monkeypatch, capsys):
    guide = (DOCS / "UNAPPLY.md").read_text(encoding="utf-8")
    preview, execute = [
        shlex.split(cmd) for cmd in re.findall(r"^govkit unapply .*--json.*$", guide, re.M)
    ]
    monkeypatch.chdir(tmp_path)
    project = tmp_path / "apps/api"
    project.mkdir(parents=True)
    for target in (project, tmp_path):
        monkeypatch.setattr(
            "sys.argv", ["govkit", "setup", "--agent", "copilot", "--target", str(target)]
        )
        main()
    capsys.readouterr()
    monkeypatch.setattr("sys.argv", preview)
    main()
    plan = json.loads(capsys.readouterr().out)
    assert plan["ready"] and plan["mode"] == "include-templates"
    assert Path(plan["target"]) == project
    approved = [plan["digest"] if arg == "$DIGEST" else arg for arg in execute]
    monkeypatch.setattr("sys.argv", approved)
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["committed"] and result["status"] == "completed"
    assert not list(project.iterdir()) and (tmp_path / ".govkit/installation.json").is_file()


def test_public_specification_entry_points():
    for path in ("README.md", "cli/bootstrap/govkit-setup/SKILL.md"):
        text = (ROOT / path).read_text(encoding="utf-8")
        assert "https://github.com/Accelerated-Innovation/govkit-spec-plugins#install" in text
        assert "/govkit-specs:govkit-feature-create" in text
        assert "/govkit-specs:govkit-feature-refine" in text
        assert "aipos-plugins" not in text
        assert "plain brief" in text
