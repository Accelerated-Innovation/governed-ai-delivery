"""`govkit baseline check` and its guidance from a clean wheel.

Run with the wheel's Python and -I; never import this checkout's CLI. Each
agent gets a real install in a real Git repository. A passing run shows that
the command finds the tag and compares the definitions, and that the installed
rule, skills and entry instructions carry the same guidance. It does not show
that an agent follows the guidance.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from cli import baseline_tag

assert Path(baseline_tag.__file__).is_relative_to(sys.prefix)

COMMAND = [sys.executable, "-I", "-m", "cli.govkit"]
AGENTS = ("codex", "claude-code", "copilot")
HEADING = "## Baseline tag (skip unless this project has one)"
INSTALLED = {
    "claude-code": (
        ".claude/rules/govkit/governance.md",
        ".claude/rules/govkit/behavior-contract.md",
        ".claude/skills/govkit-spec-planning/SKILL.md",
        ".claude/skills/govkit-implementation-plan/SKILL.md",
    ),
    "codex": (
        "AGENTS.md",
        ".agents/rules/behavior-contract.md",
        ".agents/skills/govkit-spec-planning/SKILL.md",
        ".agents/skills/govkit-implementation-plan/SKILL.md",
    ),
    "copilot": (
        ".github/instructions/govkit/governance.instructions.md",
        ".github/instructions/govkit/behavior-contract.instructions.md",
        ".github/skills/govkit-spec-planning/SKILL.md",
        ".github/skills/govkit-implementation-plan/SKILL.md",
    ),
}


def govkit(*args, expected=0):
    environment = dict(os.environ)
    environment.pop("CI", None)
    result = subprocess.run(
        COMMAND + [str(a) for a in args],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        env=environment,
    )
    assert result.returncode == expected, (args, result.returncode, result.stdout, result.stderr)
    return result.stdout + result.stderr


def publish(target, command="publish"):
    """`baseline publish` or `indexed` with no graph setting in the environment: exit 2."""
    environment = {k: v for k, v in os.environ.items() if not k.startswith("GOVKIT_PDG_")}
    result = subprocess.run(
        COMMAND + ["baseline", command, "--target", str(target), "--repository", "acme/claims"],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        env=environment,
    )
    assert result.returncode == 2, (result.returncode, result.stdout, result.stderr)
    assert result.stdout == ""
    return result.stderr


# A caller's Git location must not send these commands to another repository.
GIT_LOCATION = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_NAMESPACE",
    "GIT_PREFIX",
)


def git(target, *args):
    subprocess.run(
        ["git", "-c", "user.name=smoke", "-c", "user.email=smoke@example.invalid", *args],
        cwd=target,
        check=True,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        env={k: v for k, v in os.environ.items() if k not in GIT_LOCATION},
    )


def block(path):
    text = path.read_text(encoding="utf-8")
    assert text.count(HEADING) == 1, path
    rest = text.split(HEADING, 1)[1]
    end = rest.find("\n## ")
    return (rest if end < 0 else rest[:end]).strip()


def baseline_run(workspace, agent):
    target = workspace / agent
    target.mkdir()
    govkit(
        "apply",
        "--agent",
        agent,
        "--target",
        target,
        "--level",
        "4",
        "--type",
        "api",
        "--ci",
        "github",
    )
    govkit("init", "claims", "--target", target, "--starter", "backend")
    check = ("baseline", "check", "--target", target)

    blocks = {block(target / name) for name in INSTALLED[agent]}
    assert len(blocks) == 1, agent
    guidance = blocks.pop()
    assert "govkit baseline check --feature <feature name>" in guidance

    git(target, "init", "-q")
    git(target, "add", "-A")
    git(target, "commit", "-q", "-m", "first")
    before = sorted(p.as_posix() for p in target.rglob("*") if ".git/" not in p.as_posix())

    # No tag is a check that could not start, never an empty answer.
    assert "baseline/" in govkit(*check, expected=2)

    git(target, "tag", "baseline/2026-12-10")
    out = govkit(*check)
    assert "Baseline baseline/2026-12-10" in out and "none differs" in out

    definition = target / "features/claims/acceptance.feature"
    text = definition.read_text(encoding="utf-8")
    definition.write_text(
        text.rstrip("\n") + "\n\n  Scenario: A later one\n    Given a later thing\n",
        encoding="utf-8",
    )
    out = govkit(*check, "--feature", "claims", expected=1)
    assert "claims: 1 added" in out and "a later thing" not in out
    govkit(*check, "--feature", "nope", expected=2)
    govkit(*check, "--baseline", "main", expected=2)

    # A person cuts the next baseline; the check then compares with it.
    git(target, "commit", "-q", "-am", "second")
    git(target, "tag", "baseline/2026-12-11")
    assert "Baseline baseline/2026-12-11" in govkit(*check)
    assert "1 added" in govkit(*check, "--baseline", "baseline/2026-12-10", expected=1)

    definition.write_text(text, encoding="utf-8")
    git(target, "commit", "-q", "-am", "third")
    after = sorted(p.as_posix() for p in target.rglob("*") if ".git/" not in p.as_posix())
    assert after == before
    assert "1 removed" in govkit(*check, expected=1)
    # Publishing needs an address and a credential from the environment; without
    # them nothing is sent. No graph is reached here.
    refused = publish(target)
    assert "GOVKIT_PDG_URL" in refused and "GOVKIT_PDG_SERVICE_TOKEN" in refused
    # Asking whether the graph holds the baseline needs the same settings.
    unasked = publish(target, "indexed")
    assert "GOVKIT_PDG_URL" in unasked and "GOVKIT_PDG_SERVICE_TOKEN" in unasked
    assert "govkit baseline publish` unless the person says so" in " ".join(guidance.split())
    print(f"  {agent}: the tag was found and the definitions compared [synthetic-fixture]")
    return guidance


def main():
    with tempfile.TemporaryDirectory() as folder:
        guidance = {baseline_run(Path(folder), agent) for agent in AGENTS}
    assert len(guidance) == 1, "the three agents' guidance differs"
    print("wheel baseline smoke: OK")


if __name__ == "__main__":
    main()
