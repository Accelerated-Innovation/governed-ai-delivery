"""Exercise guided setup from an installed wheel. No agent or network required."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from cli import setup_skill
from cli.agent_layout import AGENT_LAYOUTS

assert Path(setup_skill.__file__).is_relative_to(sys.prefix)
executable = Path(sys.executable).with_name(
    "govkit.exe" if sys.platform == "win32" else "govkit"
)


def snapshot(root):
    return {
        p.relative_to(root): (p.read_bytes(), p.stat().st_mtime_ns)
        for p in root.rglob("*")
        if p.is_file()
    }


def exercise(workspace, agent, existing):
    target = workspace / "app with spaces"
    target.mkdir()
    skill = target / AGENT_LAYOUTS[agent].skills_dir / "govkit-setup/SKILL.md"
    if existing:
        (target / "CONTRIBUTING.md").write_text("Test behavior changes.")
        (target / "app.py").write_text("def greeting(): return 'hello'")
        (target / "AGENTS.md").write_text("Preserve the existing API.")

    def run(*args):
        result = subprocess.run(
            [executable, *args], cwd=target, capture_output=True, text=True
        )
        assert result.returncode == 0, (args, result.stdout, result.stderr)
        return result.stdout

    def report(*args):
        return json.loads(run(*args, "--json"))

    setup = ("setup", "--agent", agent)
    initial = snapshot(target)
    assert "would install" in run(*setup, "--preview")
    assert snapshot(target) == initial
    assert "Use the govkit-setup skill" in run(*setup)
    installed = snapshot(target)
    assert initial.items() <= installed.items()
    assert set(installed) - set(initial) == {skill.relative_to(target)}
    assert not (target / ".govkit").exists()

    # Simulate the developer confirming the source and approving the reviewed files.
    text = skill.read_text(encoding="utf-8")
    (example,) = re.findall(r"```yaml\n(.*?)\n```", text, re.S)
    profile = yaml.safe_load(example)
    profile["integrations"]["agent"] = agent
    if existing:
        for source in (profile["source"], profile["policy"]["source"]):
            source["reference"] = "CONTRIBUTING.md"
    assert report("discover")["accepted_profile"] is None
    candidate = workspace / "review.yaml"
    candidate.write_text(yaml.safe_dump(profile))
    selection = ("--profile", candidate)
    metadata = report("profile", "preview", *selection)
    packs = report("pack", "preview", *selection)
    assert snapshot(target) == installed
    if not existing:
        (target / "GOVKIT_POLICY.md").write_text(
            "Agree acceptance criteria before coding."
        )
    assert report("profile", "preview", *selection) == metadata
    assert report("pack", "preview", *selection) == packs
    assert report("profile", "apply", *selection)["applied"]
    assert report("pack", "preview")["operations"] == packs["operations"]
    assert report("pack", "apply")["applied"]
    assert report("pack", "verify")["ready"]
    assert not (target / ".govkit/marker.json").exists()

    complete = snapshot(target)
    assert installed.items() <= complete.items()
    assert "already installed" in run(*setup)
    request = workspace / "request.json"
    request.write_text(run("request", "template"))
    plan = report("request", "plan", request)
    assert any(g["id"] == "govkit-request-planning" for g in plan["guidance"])
    assert all(check["execution"] == "not-run" for check in plan["checks"])
    assert snapshot(target) == complete


def exercise_preset(workspace, agent):
    """Direct and skill-guided installs must use the same bundled resources."""
    direct = workspace / "direct"
    guided = workspace / "guided"
    command = [
        executable,
        "apply",
        "--agent",
        agent,
        "--preset",
        "spec-driven",
        "--type",
        "api",
        "--ci",
        "github",
        "--stack",
        "python-fastapi",
    ]
    skill = Path(AGENT_LAYOUTS[agent].skills_dir) / "govkit-setup/SKILL.md"
    for target in (direct, guided):
        target.mkdir()
        if target == guided:
            subprocess.run(
                [executable, "setup", "--agent", agent], cwd=target, check=True, capture_output=True
            )
        before = snapshot(target)
        subprocess.run([*command, "--detect"], cwd=target, check=True, capture_output=True)
        assert snapshot(target) == before
        subprocess.run(command, cwd=target, check=True, capture_output=True)
        assert before.items() <= snapshot(target).items()
        assert (target / "features").is_dir()
        assert (target / "GOVKIT_SETUP_REVIEW.md").is_file()
        assert json.loads((target / ".govkit/marker.json").read_text())["level"] == "4"
        assert not (target / ".govkit/pack-lock.json").exists()
    assert set(snapshot(guided)) == set(snapshot(direct)) | {skill}
    assert not (direct / skill).exists()


for name in AGENT_LAYOUTS:
    with tempfile.TemporaryDirectory() as directory:
        exercise_preset(Path(directory), name)
        print(f"{name} direct and guided preset verified")
    for brownfield in (False, True):
        with tempfile.TemporaryDirectory() as directory:
            exercise(Path(directory), name, brownfield)
            print(f"{name} {'brownfield' if brownfield else 'greenfield'} verified")
