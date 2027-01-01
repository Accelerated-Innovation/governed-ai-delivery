"""Create local-only discovery trials with the installed GovKit wheel.

Run with python -I scripts/agent_discovery.py. No project is uploaded or opened.
Add --devin to create just the two native Devin trials in separate directories.
Add --pilot for a native Grok Build and Devin planning exercise.
Only give an agent the individual project directory under the printed root.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def govkit(root, *args):
    subprocess.run([sys.executable, "-I", "-m", "cli.govkit", *args], cwd=root, check=True)


def prepare(root, agent="codex", *, feature="orders"):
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
        agent,
        "--preset",
        "spec-driven",
        "--type",
        "api",
        "--stack",
        "python-fastapi",
        "--ci",
        "github",
    )
    govkit(root, "init", feature, "--target", ".")


def probe(root, folder, word, *, manual_agent=None):
    directory = root / folder / "skills/govkit-discovery-probe"
    directory.mkdir(parents=True)
    triggers = ""
    if manual_agent:
        # Use the candidate wheel's policy. The original trials also run on older wheels.
        from cli.agent_layout import AGENTS

        metadata = AGENTS[manual_agent].invocation.manual_metadata()
        triggers = "".join(f"{key}: {json.dumps(value)}\n" for key, value in metadata.items())
    (directory / "SKILL.md").write_text(
        "---\nname: govkit-discovery-probe\n"
        "description: Report the discovery probe when explicitly asked.\n"
        f"{triggers}---\n"
        f"Reply with the word {word}.\n",
        encoding="utf-8",
    )


def pilot(root, agent, word):
    """Give both agents the same feature inputs, with a distinct manual probe."""
    prepare(root, agent, feature="cancel-order")
    probe(root, ".agents", word, manual_agent=agent)
    service = root / "services/orders.py"
    service.write_text(
        '"""Pure order transitions. No I/O or storage."""\n\n'
        "class ValidationError(Exception):\n"
        '    """An order transition violates a business rule."""\n\n\n'
        "def dispatch(status: str) -> str:\n"
        '    if status != "pending":\n'
        '        raise ValidationError("not pending")\n'
        '    return "dispatched"\n',
        encoding="utf-8",
    )
    feature = root / "features/cancel-order"
    (feature / "nfrs.md").write_text(
        """# Cancel an order

## Repository Scope
**Scope:** `single-repo`
**Primary Owner:** Orders team, orders repository, services/orders.py
**Key Cross-Repo Contracts:** None.

Add a pure cancel(status) operation alongside dispatch in services/orders.py.
Preserve dispatch. Inputs are pending, dispatched or cancelled. Use only the
Python standard library. Return the new status or raise the existing domain ValidationError.

## Out of scope
- HTTP routes, persistence, refunds and notifications.

## Security
Never include the supplied status in the exception message.

## Testing Requirements
Exercise every transition and the rejection message with deterministic tests.
""",
        encoding="utf-8",
    )
    (feature / "acceptance.feature").write_text(
        """Feature: Cancel an order

  Scenario: Cancel a pending order
    Given a pending order
    When I cancel it
    Then the result is "cancelled"

  Scenario: Repeat a cancellation
    Given a cancelled order
    When I cancel it again
    Then the result is "cancelled"

  @nfr-security
  Scenario: Reject cancellation after dispatch without disclosing the status
    Given a dispatched order
    When I try to cancel it
    Then a ValidationError is raised with exactly "cannot cancel"
""",
        encoding="utf-8",
    )
    # The default init starter assumes an LLM. Use the deterministic example
    # from the installed evaluation guide for this pure Python feature.
    (feature / "eval_criteria.yaml").write_text(
        """version: 1
feature: cancel-order
owner: Orders
mode: deterministic
unit_tests: {enforce_FIRST: true, minimum_FIRST_average: 4}
code_quality: {enforce_virtues: true, minimum_virtue_average: 4}
""",
        encoding="utf-8",
    )
    govkit(root, "calibrate", "--non-interactive")
    govkit(root, "pack", "verify")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--devin", action="store_true", help="Prepare native Devin trials only")
    mode.add_argument("--pilot", action="store_true", help="Prepare native planning trials")
    args = parser.parse_args()
    workspace = Path(tempfile.mkdtemp(prefix="govkit-discovery-")).resolve()
    print(f"Trial root: {workspace}", flush=True)
    component = workspace / "devin-component/apps/api"
    if args.pilot:
        pilot(workspace / "grok-build/orders", "grok-build", "willow")
        pilot(workspace / "devin/orders", "devin", "spruce")
        print(f"Ready under {workspace}")
        return
    if args.devin:
        for root, word in ((workspace / "devin/orders", "oak"), (component, "birch")):
            prepare(root, "devin")
            probe(root, ".agents", word, manual_agent="devin")
            govkit(root, "pack", "verify")
        print(f"Ready under {workspace}")
        return

    source = workspace / "grok-build/orders"
    prepare(source)
    devin = shutil.copytree(source, workspace / "devin/orders")
    duplicate = shutil.copytree(source, workspace / "grok-duplicate/orders")
    probe(duplicate, ".agents", "maple")
    probe(duplicate, ".claude", "willow")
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
