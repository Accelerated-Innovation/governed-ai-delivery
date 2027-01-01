"""Check installed Devin files locally. Discovery in a live session is a separate trial."""

import json

import pytest
import yaml

from cli.compat import UI_TYPES
from cli.installation import RECEIPT, read_receipt
from cli.overlay import list_overlays
from tests.preset_reference import _run
from tests.test_unapply import snapshot

RULE_BUDGET = 16_384
SKILLS = ".agents/skills"


def run(root, *args):
    status, output = _run(root, *args)
    assert status == 0, output
    return output


def projects():
    for overlay in list_overlays():
        for kind in overlay.supported_types:
            yield kind, overlay.id
    for kind in sorted(UI_TYPES):
        yield kind, None


@pytest.mark.e2e
@pytest.mark.parametrize(
    ("preset", "kind", "stack"),
    [
        (preset, kind, stack)
        for kind, stack in projects()
        for preset in ("spec-driven", "genai")
        if (preset, kind) != ("genai", "data")
    ],
)
def test_fresh_devin_rules_and_skills(tmp_path, preset, kind, stack):
    args = ["apply", "--agent", "devin", "--preset", preset, "--type", kind, "--ci", "github"]
    if stack:
        args.extend(["--stack", stack])
    run(tmp_path, *args)
    run(tmp_path, "pack", "verify")
    rules = [
        p for p in tmp_path.rglob("AGENTS.md") if ".govkit" not in p.relative_to(tmp_path).parts
    ]
    root = tmp_path / "AGENTS.md"
    assert root in rules
    if kind not in UI_TYPES:
        assert "Devin Agent Instructions" in root.read_text()
    for path in rules:
        size = path.stat().st_size
        assert 0 < size <= RULE_BUDGET, (path, size)
    skills = list((tmp_path / SKILLS).glob("*/SKILL.md"))
    assert skills
    for path in rules + skills:
        text = path.read_text(encoding="utf-8")
        assert "Codex" not in text and "$govkit-" not in text, path
    planning = "govkit-ui-spec-planning" if kind in UI_TYPES else "govkit-spec-planning"
    skill = tmp_path / SKILLS / planning / "SKILL.md"
    assert skill in skills and f"@skills:{planning}" in skill.read_text()
    if kind == "api":
        assert tmp_path / "services/AGENTS.md" in rules
        assert "@skills:govkit-spec-planning" in root.read_text()


@pytest.mark.e2e
def test_guided_component_install_and_feature_hints(tmp_path):
    root = tmp_path / "apps/api"
    root.mkdir(parents=True)
    parent = tmp_path / "AGENTS.md"
    parent.write_bytes(b"Workspace rules\r\n")
    team = ("Existing team guidance \u2014 keep verbatim.\n" * 500).encode()
    rules = root / "AGENTS.md"
    rules.write_bytes(team)
    for name in ("api", "services", "ports", "adapters"):
        folder = root / "src/orders" / name
        folder.mkdir(parents=True)
        (folder / "main.py").touch()
    (root / "src/orders/__init__.py").touch()
    setup = ("setup", "--agent", "devin")
    before = snapshot(tmp_path)
    preview = run(root, *setup, "--preview")
    assert snapshot(tmp_path) == before
    run(root, *setup)
    guide = (root / SKILLS / "govkit-setup/SKILL.md").read_text()
    for text in (preview, guide):
        assert "@skills:" in text and "picker" in text
        assert "AGENTS.md" in text and "scripted edits" in text
    assert "Devin" in guide and "codex" not in guide.lower()
    assert "--agent devin" in guide and "agent: devin" in guide
    assert "/govkit-specs:govkit-feature-create" in guide
    assert "@skills:govkit-specs:" not in guide
    args = (
        "apply",
        "--agent",
        "devin",
        "--preset",
        "spec-driven",
        "--type",
        "api",
        "--stack",
        "python-fastapi",
        "--ci",
        "azure",
    )
    before = snapshot(tmp_path)
    run(root, *args, "--detect")
    assert snapshot(tmp_path) == before
    run(root, *args)
    run(root, *args)
    run(root, "pack", "verify")
    profile = yaml.safe_load((root / ".govkit/profile.yaml").read_text())
    lock = json.loads((root / ".govkit/pack-lock.json").read_bytes())
    assert lock["agent"] == profile["integrations"]["agent"] == "devin"
    assert read_receipt((root / RECEIPT).read_bytes())["agents"] == ["devin"]
    assert parent.read_bytes() == b"Workspace rules\r\n"
    assert len(team) > RULE_BUDGET and rules.read_bytes().count(team) == 1
    assert (root / "src/orders/services/AGENTS.md").is_file()
    assert not (root / "services/AGENTS.md").exists()
    assert (root / SKILLS / "govkit-spec-planning/SKILL.md").is_file()
    assert not (tmp_path / SKILLS).exists()
    run(root, "calibrate", "--non-interactive")
    output = run(root, "init", "cancel-order")
    assert "@skills:govkit-architecture-preflight cancel-order" in output
    assert "@skills:govkit-spec-planning cancel-order" in output
    run(root, "pack", "verify")
