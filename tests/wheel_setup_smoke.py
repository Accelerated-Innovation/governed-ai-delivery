"""Exercise guided setup from an installed wheel. No agent or network required."""

import json
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from cli import setup_skill
from cli.agent_layout import AGENT_LAYOUTS, AGENTS
from cli.installation import LOCK, RECEIPT, read_receipt
from cli.schema_validation import content_digest

receipt = Path(RECEIPT)

assert Path(setup_skill.__file__).is_relative_to(sys.prefix)
executable = Path(sys.executable).with_name("govkit.exe" if sys.platform == "win32" else "govkit")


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
        result = subprocess.run([executable, *args], cwd=target, capture_output=True, text=True)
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
    assert set(installed) - set(initial) == {skill.relative_to(target), receipt}
    original = read_receipt(installed[receipt][0])
    assert original["profile_digest"] is None
    assert set(original["files"]) == {skill.relative_to(target).as_posix()}

    # Simulate the developer confirming the source and approving the reviewed files.
    text = skill.read_text(encoding="utf-8")
    (example,) = re.findall(r"```yaml\n(.*?)\n```", text, re.S)
    profile = yaml.safe_load(example)
    if AGENTS[agent].invocation.adapt_guidance:
        assert profile["integrations"]["agent"] == agent
        assert f"--agent {agent}" in text and "codex" not in text.lower()
        assert "/govkit-specs:govkit-feature-create" in text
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
        (target / "GOVKIT_POLICY.md").write_text("Agree acceptance criteria before coding.")
    assert report("profile", "preview", *selection) == metadata
    assert report("pack", "preview", *selection) == packs
    assert report("profile", "apply", *selection)["applied"]
    assert report("pack", "preview")["operations"] == packs["operations"]
    assert report("pack", "apply")["applied"]
    assert report("pack", "verify")["ready"]
    assert not (target / ".govkit/marker.json").exists()

    complete = snapshot(target)
    assert all(complete[p] == installed[p] for p in installed if p != receipt)
    updated = read_receipt(complete[receipt][0])
    assert updated["installation_id"] == original["installation_id"]
    assert updated["lock_digest"] and updated["profile_digest"]
    assert "already installed" in run(*setup)
    request = workspace / "request.json"
    request.write_text(run("request", "template"))
    plan = report("request", "plan", request)
    assert any(g["id"] == "govkit-request-planning" for g in plan["guidance"])
    assert all(check["execution"] == "not-run" for check in plan["checks"])
    assert snapshot(target) == complete


def exercise_preset(workspace, agent, preset):
    """Direct and skill-guided installs must use the same bundled resources."""
    direct = workspace / "direct/orders"
    guided = workspace / "guided/orders"
    command = [
        executable,
        "apply",
        "--agent",
        agent,
        "--preset",
        preset,
        "--type",
        "api",
        "--ci",
        "github",
        "--stack",
        "python-fastapi",
    ]
    skill = Path(AGENT_LAYOUTS[agent].skills_dir) / "govkit-setup/SKILL.md"
    for target in (direct, guided):
        target.mkdir(parents=True)
        if target == guided:
            subprocess.run(
                [executable, "setup", "--agent", agent], cwd=target, check=True, capture_output=True
            )
        before = snapshot(target)
        preview = subprocess.run(
            [*command, "--detect"], cwd=target, check=True, capture_output=True, text=True
        )
        if agent == "grok-build":
            assert (
                "desktop app only" in preview.stdout
                and "Terminal UI is not verified" in preview.stdout
            )
        assert ("llm-application" in preview.stdout) == (preset == "genai")
        digest = re.search(r"Preview digest: ([a-f0-9]{64})", preview.stdout)[1]
        assert snapshot(target) == before
        extra = ["--expected-digest", digest] if target == guided else []
        subprocess.run([*command, *extra], cwd=target, check=True, capture_output=True)
        subprocess.run([executable, "pack", "verify"], cwd=target, check=True, capture_output=True)
        after = snapshot(target)
        assert all(after[p] == before[p] for p in before if p != receipt)
        history = read_receipt(after[receipt][0])
        assert history["lock_digest"] == content_digest(after[Path(LOCK)][0])
        assert (skill.as_posix() in history["files"]) == (target == guided)
        assert (target / "features").is_dir()
        assert (target / "GOVKIT_SETUP_REVIEW.md").is_file()
        assert not (target / ".govkit/marker.json").exists()
        lock = json.loads(after[Path(LOCK)][0])
        profile = yaml.safe_load((target / ".govkit/profile.yaml").read_text())
        resolution = json.loads((target / ".govkit/resolution.json").read_bytes())
        assert history["agents"] == [agent]
        assert profile["integrations"]["agent"] == lock["agent"] == agent
        assert resolution["profile"] == lock["profile"] == profile
        assert history["profile_digest"] == resolution["profile_digest"] == lock["profile_digest"]
        layout = AGENT_LAYOUTS[agent]
        # Claude Code and Copilot use namespaced rules to preserve team instructions.
        if layout.rules_dir:
            assert any((target / layout.rules_dir / "govkit").glob("governance*.md"))
        else:
            assert (target / layout.instruction_file).is_file()
        planning = target / layout.skills_dir / "govkit-spec-planning/SKILL.md"
        assert planning.is_file()
        if agent in {"devin", "grok-build"}:
            rules = (target / "AGENTS.md").read_text()
            prefix = "@skills:" if agent == "devin" else "/"
            assert f"{prefix}govkit-spec-planning" in rules
            for path in (target / "AGENTS.md", target / "services/AGENTS.md", planning):
                text = path.read_text(encoding="utf-8")
                assert "$govkit-" not in text and "Codex" not in text, path
        assert ("llm-application" in {p["id"] for p in lock["packs"]}) == (preset == "genai")
    assert {p: data for p, (data, _) in snapshot(guided).items() if p not in (skill, receipt)} == {
        p: content for p, (content, _) in snapshot(direct).items() if p != receipt
    }
    assert not (direct / skill).exists()


def exercise_readme():
    """Execute the published commands with simulated terminal responses."""
    import io
    from contextlib import chdir, redirect_stdout
    from unittest.mock import patch

    from cli.govkit import main

    readme = Path(__file__).resolve().parents[1] / "README.md"
    lines = re.findall(r"^govkit .*$", readme.read_text(encoding="utf-8"), re.M)
    commands = [shlex.split(line) for line in lines if line.startswith("govkit apply ")]
    commands.extend(
        shlex.split(cmd)
        for cmd in re.findall(
            r"`(govkit apply [^`]*--pdg[^`]*)`", readme.read_text(encoding="utf-8")
        )
    )
    assert len(commands) == 8

    def run(argv, answers=()):
        output = io.StringIO()
        with (
            patch.object(sys, "argv", argv),
            patch.object(sys.stdin, "isatty", return_value=True),
            patch("builtins.input", side_effect=answers),
            redirect_stdout(output),
        ):
            main()
        return output.getvalue()

    for command in commands:
        with tempfile.TemporaryDirectory() as directory, chdir(directory):
            target = Path("apps/api" if "--target" in command else ".")
            if target != Path("."):
                target.mkdir(parents=True)
                (target / "requirements.txt").write_text("fastapi\n")
                (target / ".github/workflows").mkdir(parents=True)
                (target / ".github/workflows/check.yml").write_text("name: existing\n")
            answers = ["yes"] if target != Path(".") else ["api", "python-fastapi", "github", "yes"]
            run(command, [] if "--type" in command else answers)
            with chdir(target):
                for line in lines:
                    if line.startswith(("govkit pack verify", "govkit calibrate ", "govkit init ")):
                        run(shlex.split(line), ["s"] * 9)
                assert Path("features/cancel-order/acceptance.feature").is_file()
                assert not Path(".govkit/marker.json").exists()
                assert Path("ci/github/baseline.yml").exists() == ("--pdg" in command)
                assert Path("ci/github/pdg-authority-gate.yml").exists() == (
                    "--pdg-authority" in command
                )
    print("README examples verified")


exercise_readme()
for name in AGENT_LAYOUTS:
    for preset in ("spec-driven", "genai"):
        with tempfile.TemporaryDirectory() as directory:
            exercise_preset(Path(directory), name, preset)
            print(f"{name} direct and guided {preset} verified")
    for brownfield in (False, True):
        with tempfile.TemporaryDirectory() as directory:
            exercise(Path(directory), name, brownfield)
            print(f"{name} {'brownfield' if brownfield else 'greenfield'} verified")
