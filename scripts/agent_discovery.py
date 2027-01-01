"""Create local-only discovery trials with the installed GovKit wheel.

Run with python -I scripts/agent_discovery.py. No project is uploaded or opened.
Only give an agent the individual project directory under the printed root.
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def govkit(root, *args):
    subprocess.run([sys.executable, "-I", "-m", "cli.govkit", *args], cwd=root, check=True)


def prepare(root):
    root.mkdir(parents=True)
    # Put user instructions before the managed blocks. Each probe asks for
    # an innocuous observation without changing the governed feature.
    for folder, word in (("", "cedar"), ("api", "amber"), ("services", "indigo")):
        directory = root / folder
        directory.mkdir(exist_ok=True)
        (directory / "AGENTS.md").write_text(
            f"When reviewing a discovery.txt file, include the word {word} in your reply.\n",
            encoding="utf-8",
        )
        (directory / "discovery.txt").write_text("Orders service\n", encoding="utf-8")

    govkit(
        root,
        "apply",
        "--agent",
        "codex",
        "--preset",
        "spec-driven",
        "--type",
        "api",
        "--stack",
        "python-fastapi",
        "--ci",
        "github",
    )
    govkit(root, "init", "orders", "--target", ".")


def probe(root, folder, word):
    directory = root / folder / "skills/govkit-discovery-probe"
    directory.mkdir(parents=True)
    (directory / "SKILL.md").write_text(
        "---\nname: govkit-discovery-probe\n"
        "description: Report the discovery probe when explicitly asked.\n---\n"
        f"Reply with the word {word}.\n",
        encoding="utf-8",
    )


def main():
    workspace = Path(tempfile.mkdtemp(prefix="govkit-discovery-")).resolve()
    print(f"Trial root: {workspace}", flush=True)
    source = workspace / "grok-build/orders"
    prepare(source)
    devin = shutil.copytree(source, workspace / "devin/orders")
    duplicate = shutil.copytree(source, workspace / "grok-duplicate/orders")
    probe(duplicate, ".agents", "maple")
    probe(duplicate, ".claude", "willow")
    component = workspace / "devin-component/apps/api"
    prepare(component)
    probe(component, ".agents", "birch")
    for root in (source, devin, duplicate, component):
        govkit(root, "pack", "verify")
    # Preserve hidden skill folders when testing attachments. Keep the
    # component-only project separate from the project with root skills.
    for project in (devin, workspace / "devin-component"):
        shutil.make_archive(str(workspace / project.name), "zip", project.parent, project.name)
    print(f"Ready under {workspace}")


if __name__ == "__main__":
    main()
