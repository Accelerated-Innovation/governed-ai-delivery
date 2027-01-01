"""Verify from a clean wheel that agent guidance and the CLI read one opt-in (#296).

For each agent and two project types: the installed behavior-contract rule,
the planning skills and Codex's AGENTS.md name `.govkit/marker.json`; a
marker edited to opt in makes `govkit doctor` report the stale copy (D021);
and `govkit upgrade --force` rewrites the copy.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from cli import paths
from cli.agent_layout import legacy_layouts

assert Path(paths.__file__).is_relative_to(sys.prefix)

RULES = {
    "claude-code": ".claude/rules/govkit/behavior-contract.md",
    "codex": ".agents/rules/behavior-contract.md",
    "copilot": ".github/instructions/govkit/behavior-contract.instructions.md",
}
HEADING = "## Behavior contract"


def govkit(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", "-m", "cli.govkit", *arguments],
        capture_output=True,
        text=True,
    )


def contract_section(text: str) -> str:
    start = text.index(HEADING)
    end = text.find("\n## ", start + 1)
    return text[start:] if end == -1 else text[start:end]


installs = 0
for agent, layout in legacy_layouts().items():
    for kind in ("api", "ui-react"):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            command = ["apply", "--target", directory, "--agent", agent]
            command += ["--level", "4", "--type", kind, "--ci", "github"]
            if kind == "api":
                command += ["--stack", "python-fastapi"]
            result = govkit(*command)
            assert result.returncode == 0, result.stdout + result.stderr

            rule = (target / RULES[agent]).read_text(encoding="utf-8")
            assert ".govkit/marker.json" in rule, (agent, kind)
            assert "skill_context.yaml" not in rule, (agent, kind)

            sections = [
                contract_section(text)
                for skill in (target / layout.skills_dir).glob("*/SKILL.md")
                if HEADING in (text := skill.read_text(encoding="utf-8"))
            ]
            assert len(sections) == 3, (agent, kind, len(sections))
            for section in sections:
                assert ".govkit/marker.json" in section, (agent, kind)
                assert "skill_context.yaml" not in section, (agent, kind)

            if agent == "codex":
                entry = (target / "AGENTS.md").read_text(encoding="utf-8")
                assert "`authority.source` in `.govkit/marker.json`" in entry, kind

            clean = govkit("doctor", "--target", directory)
            assert "D021" not in clean.stdout, clean.stdout

            marker_path = target / ".govkit" / "marker.json"
            marker = json.loads(marker_path.read_text(encoding="utf-8"))
            marker["authority"] = {"source": "pdg"}
            marker_path.write_text(json.dumps(marker, indent=2), encoding="utf-8")

            stale = govkit("doctor", "--target", directory)
            assert "D021" in stale.stdout, stale.stdout + stale.stderr
            assert "authority: pdg" in stale.stdout, stale.stdout

            upgraded = govkit("upgrade", "--target", directory, "--force")
            assert upgraded.returncode == 0, upgraded.stdout + upgraded.stderr
            context = yaml.safe_load(
                (target / ".govkit" / "skill_context.yaml").read_text(encoding="utf-8")
            )
            assert context["authority"]["source"] == "pdg", (agent, kind)
            after = govkit("doctor", "--target", directory)
            assert "D021" not in after.stdout, after.stdout
            installs += 1

assert installs == 6
print("Authority source wheel smoke passed: 6 installs across 3 agents/2 types")
