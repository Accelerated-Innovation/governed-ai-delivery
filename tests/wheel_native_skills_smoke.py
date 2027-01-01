"""Run real native alias installs and historical lock upgrades from a wheel."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from cli import native_skills, paths
from cli.agent_layout import legacy_layouts

assert Path(native_skills.__file__).is_relative_to(sys.prefix)
command = [sys.executable, "-I", "-m", "cli.govkit"]


def run(*args):
    return subprocess.run(command + list(args), check=True, capture_output=True, text=True)


def snapshot(target):
    return {
        p.relative_to(target): (p.read_bytes(), p.stat().st_mtime_ns)
        for p in target.rglob("*")
        if p.is_file()
    }


pack = paths.EXTENSION_PACKS_DIR / "otter-skills"
manifest = yaml.safe_load((pack / "manifest.yaml").read_text())
for agent, layout in legacy_layouts().items():
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory)
        run(
            "apply",
            "--target",
            directory,
            "--agent",
            agent,
            "--level",
            "3",
            "--type",
            "api",
            "--ci",
            "github",
            "--stack",
            "python-fastapi",
        )
        run("extension", "add", "otter-skills", "--target", directory)
        for entry in manifest["skills"]:
            native = target / layout.skills_dir / entry["install_as"] / "SKILL.md"
            text = native.read_text()
            assert yaml.safe_load(text.split("---", 2)[1])["name"] == entry["install_as"]
            metadata = yaml.safe_load(text.split("---", 2)[1])
            config = yaml.safe_load((native.parent / "agents/openai.yaml").read_text())
            manual = entry["install_as"] == "otter-user-pov-sliced-stories"
            assert config["policy"]["allow_implicit_invocation"] is (not manual)
            assert f"${entry['install_as']}" in config["interface"]["default_prompt"]
            assert metadata.get("disable-model-invocation", False) is (manual and agent != "codex")
            for sibling in manifest["skills"]:
                bare = Path(sibling["path"]).name
                assert not re.search(rf"(?<![\w/-]){re.escape(bare)}(?![\w/-])", text)
            source = pack / entry["path"] / "SKILL.md"
            copied = target / "extensions/otter-skills" / entry["path"] / "SKILL.md"
            assert source.read_bytes() == copied.read_bytes()
            assert (source.parent / "agents/openai.yaml").read_bytes() == (
                copied.parent / "agents/openai.yaml"
            ).read_bytes()
        customized = target / layout.skills_dir / "otter-unit-testing/SKILL.md"
        customized.write_text("User skill instructions\n")
        refused = subprocess.run(
            command + ["extension", "add", "otter-skills", "--target", directory],
            capture_output=True,
            text=True,
        )
        assert refused.returncode == 1 and "--force" in refused.stderr + refused.stdout
        assert customized.read_text() == "User skill instructions\n"
        run("extension", "add", "otter-skills", "--target", directory, "--force")
        assert "name: otter-unit-testing\n" in customized.read_text()

with tempfile.TemporaryDirectory() as directory:
    target = Path(directory) / "consumer"
    fixture = Path(__file__).parent / "fixtures/native-skill-lock-v1"
    shutil.copytree(fixture, target)
    before = snapshot(target)
    run("pack", "verify", "--target", str(target))
    assert snapshot(target) == before
    source = next((target / ".govkit/packs/sample").iterdir())
    options = ["--target", str(target), "--source", str(source), "--json"]
    preview = json.loads(run("pack", "preview", *options).stdout)
    assert snapshot(target) == before
    assert any(
        op["action"] == "update" and op["path"].endswith("SKILL.md") for op in preview["operations"]
    )
    run("pack", "apply", *options)
    assert "name: sample-help\n" in (target / ".agents/skills/sample-help/SKILL.md").read_text()
    run("pack", "verify", "--target", str(target))
    after = snapshot(target)
    run("pack", "apply", *options)
    assert snapshot(target) == after
    for relative, original in before.items():
        if relative.as_posix().startswith(".govkit/packs/"):
            assert after[relative] == original

with tempfile.TemporaryDirectory() as directory:
    target = Path(directory) / "consumer"
    fixture = Path(__file__).parent / "fixtures/native-skill-rendering-v1"
    shutil.copytree(fixture, target)
    before = snapshot(target)
    run("pack", "verify", "--target", str(target))
    assert snapshot(target) == before
    source = next((target / ".govkit/packs/craft-pack").iterdir())
    options = ["--target", str(target), "--source", str(source), "--json"]
    run("pack", "preview", *options)
    assert snapshot(target) == before
    run("pack", "apply", *options)
    native = target / ".agents/skills/craft-unit-testing/SKILL.md"
    assert "[guide]: unit-testing\n" in native.read_text()
    assert "Use [craft-unit-testing][guide]." in native.read_text()
    assert (native.parent / "unit-testing").is_file()
    lock = json.loads((target / ".govkit/pack-lock.json").read_text())
    assert lock["skill_rendering"] == "install-as-v3"
    run("pack", "verify", "--target", str(target))
    after = snapshot(target)
    run("pack", "apply", *options)
    assert snapshot(target) == after
    for relative, original in before.items():
        if relative.as_posix().startswith(".govkit/packs/"):
            assert after[relative] == original

with tempfile.TemporaryDirectory() as directory:
    target = Path(directory) / "consumer"
    fixture = Path(__file__).parent / "fixtures/native-skill-rendering-v2"
    shutil.copytree(fixture, target)
    before = snapshot(target)
    run("pack", "verify", "--target", str(target))
    assert snapshot(target) == before
    source = next((target / ".govkit/packs/sample").iterdir())
    options = ["--target", str(target), "--source", str(source), "--json"]
    run("pack", "apply", *options)
    native = target / ".claude/skills/sample-help"
    assert (
        yaml.safe_load((native / "SKILL.md").read_text().split("---", 2)[1])[
            "disable-model-invocation"
        ]
        is True
    )
    assert (
        yaml.safe_load((native / "agents/openai.yaml").read_text())["interface"]["default_prompt"]
        == "Use $sample-help to start."
    )
    run("pack", "verify", "--target", str(target))
    after = snapshot(target)
    run("pack", "apply", *options)
    assert snapshot(target) == after
    for relative, original in before.items():
        if relative.as_posix().startswith(".govkit/packs/"):
            assert after[relative] == original

print(
    "Native skill wheel smoke passed: 3 legacy agents, invocation policy, preserved sources, protected refresh, historical/v1/v2 lock upgrades"
)
