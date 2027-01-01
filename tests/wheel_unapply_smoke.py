"""Round-trip real CLI installs outside the source tree. Run with the wheel Python -I."""

import argparse
import json
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

from cli import paths
from cli.agent_layout import AGENT_LAYOUTS
from cli.schema_validation import validate_document

assert Path(paths.__file__).is_relative_to(sys.prefix), "Use the installed wheel"
RETAINED = ".govkit/retained-templates.json"
STACK = "docs/backend/architecture/TECH_STACK.md"
BOUNDARIES = "docs/backend/architecture/BOUNDARIES.md"
INCLUDE = "--include-templates"
FORGET = "--forget-templates"

# Independent expectations for the FastAPI bundle. Changing the inventory
# requires a conscious decision about which project assets survive removal.
PROJECT_FILES = {
    "governance/approval_policy.yaml",
    "governance/backend/importlinter-reference.toml",
    *(
        f"governance/backend/templates/{name}.md"
        for name in ("architecture_preflight", "l5-architecture-preflight", "l5-plan", "plan")
    ),
    *(
        f"docs/backend/evaluation/{name}.md"
        for name in (
            "EVAL_STACK",
            "EVIDENCE_CONTRACT",
            "FIRST_SCORING_RUBRIC",
            "VIRTUE_SCORING_RUBRIC",
            "eval_criteria",
        )
    ),
    *(
        f"docs/backend/guides/{name}.md"
        for name in (
            "deepeval-usage",
            "guardrails-ai-setup",
            "langfuse-integration",
            "litellm-setup",
            "nemo-guardrails-setup",
            "openllmetry-setup",
            "promptfoo-usage",
            "ragas-evaluation",
        )
    ),
}


def put(root, path, data):
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(data)
    return file


def brownfield(root, provider):
    """A layered API with a SQLite store. The fixture never installs app dependencies."""
    put(root, "requirements.txt", b"fastapi\n")
    put(
        root,
        "api.py",
        b"""from fastapi import FastAPI
from service import available_tools

app = FastAPI()

@app.get("/tools")
def tools():
    return available_tools()
""",
    )
    put(
        root,
        "service.py",
        b"""from store import list_tools

def available_tools():
    return sorted(name for name, available in list_tools() if available)
""",
    )
    put(
        root,
        "store.py",
        b"""import sqlite3
from contextlib import closing

def list_tools():
    with closing(sqlite3.connect("inventory.db")) as db:
        db.execute("create table if not exists tools(name text, available integer)")
        return db.execute("select name, available from tools").fetchall()
""",
    )
    put(
        root,
        "tests/test_service.py",
        b"""import service

def test_available(monkeypatch):
    monkeypatch.setattr(service, "list_tools", lambda: [("saw", 0), ("drill", 1)])
    assert service.available_tools() == ["drill"]
""",
    )
    if provider == "github":
        put(
            root,
            ".github/workflows/test.yml",
            b"""on: push
jobs:
  syntax:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python -m compileall .
""",
        )
    else:
        put(root, "azure-pipelines.yml", b"steps:\n- script: python -m compileall .\n")
    put(root, "AGENTS.md", b"Keep the service layer.\r\nRun tests.\n").chmod(0o640)
    put(root, "services/AGENTS.md", b"")
    put(root, "docs/backend/architecture/ADR/0001.md", b"Keep SQLite and the service layer.\n")
    template = paths.EXTENSION_PACKS_DIR / "architecture-contracts" / BOUNDARIES
    put(root, BOUNDARIES, template.read_bytes())
    (root / "tests/empty").mkdir()


def snapshot(root, *, timed=False):
    """Capture real bytes, modes and empty directories independently of the receipts."""
    result = {}
    for item in (root, *root.rglob("*")):
        info = item.lstat()
        assert stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode), item
        result[item.relative_to(root).as_posix()] = (
            info.st_mode,
            item.read_bytes() if item.is_file() else None,
            info.st_mtime_ns if timed else None,
        )
    return result


def run(root, *args, python=sys.executable, code=0):
    result = subprocess.run(
        [python, "-I", "-X", "utf8", "-m", "cli.govkit", *args],
        cwd=root,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
    )
    assert result.returncode == code, (args, result.returncode, result.stderr, result.stdout[-900:])
    return result.stdout


def remove(root, mode=None, *, status="completed", target=None):
    args = ["unapply", "--json"]
    if mode:
        args.append(mode)
    if target:
        args.extend(["--target", target])
    code = int(status == "blocked")
    before = snapshot(root, timed=True)
    preview = json.loads(run(root, *args, code=code))
    validate_document(preview, "unapply-preview")
    assert snapshot(root, timed=True) == before
    assert preview["ready"] == (not code)
    result = json.loads(
        run(root, *args, "--execute", "--expected-digest", preview["digest"], code=code)
    )
    validate_document(result, "unapply-result")
    assert result["status"] == status, result
    assert result["digest"] == preview["digest"]
    if status == "completed":
        assert result["committed"]
        assert set(result["applied"]) == {
            op["path"] for op in preview["operations"] if op["action"] in ("restore", "remove")
        }
    else:
        assert snapshot(root, timed=True) == before
    return preview


def install(root, agent, preset, provider, guided, options, *, python=sys.executable):
    if guided:
        run(root, "setup", "--agent", agent, python=python)
    args = [
        "apply",
        "--agent",
        agent,
        "--preset",
        preset,
        "--type",
        "api",
        "--stack",
        "python-fastapi",
        "--ci",
        provider,
        *options,
    ]
    before = snapshot(root, timed=True)
    preview = run(root, *args, "--detect", python=python)
    assert snapshot(root, timed=True) == before
    digest = re.search(r"Preview digest: ([a-f0-9]{64})", preview)[1]
    run(root, *args, "--expected-digest", digest, python=python)
    assert json.loads(run(root, "pack", "verify", "--json", python=python))["ready"]


def round_trip(case):
    preset, agent, existing, guided = case
    provider = "azure" if existing != guided else "github"
    options = []
    if guided:
        options.append("--pdg")
    if existing:
        options.append("--pdg-authority")
    if preset == "genai" and existing == guided and agent in {"claude-code", "codex", "copilot"}:
        options.append("--agent-architecture")
    with tempfile.TemporaryDirectory() as directory:
        workspace = Path(directory).resolve()
        root = workspace / "apps/api"
        root.mkdir(parents=True)
        put(workspace, "AGENTS.md", b"parent\n")
        put(workspace, "apps/web/.govkit/marker.json", b"sibling\n")
        if existing:
            brownfield(root, provider)
        original = snapshot(workspace)
        install(root, agent, preset, provider, guided, options)
        run(root, "upgrade", "--target", ".")
        ci = root / "ci" / provider
        assert (ci / "baseline.yml").is_file() == guided
        assert (ci / "pdg-authority-gate.yml").is_file() == existing
        lock = json.loads((root / ".govkit/pack-lock.json").read_bytes())
        assert any(p["id"] == "skill-oriented-agent-architecture" for p in lock["packs"]) == (
            "--agent-architecture" in options
        )
        installed = snapshot(workspace)
        if guided:
            remove(workspace, target="apps/api")
            assert (root / RETAINED).is_file() and (root / STACK).is_file()
        remove(workspace, INCLUDE, target="apps/api")
        after = snapshot(workspace)
        # Exact original tree plus the explicit list of independent project assets.
        for name, entry in original.items():
            assert after.get(name) == entry, (case, name)
        expected = set(original)
        for asset in PROJECT_FILES:
            name = Path("apps/api") / asset
            path = name.as_posix()
            assert after.get(path) == installed[path], (case, path)
            expected.update(parent.as_posix() for parent in name.parents)
            expected.add(path)
        assert set(after) == expected, (case, set(after) ^ expected)
        remove(root, INCLUDE, status="no-op")
        print("Verified", *case, provider, *options, flush=True)


def matrix():
    cases = product(("spec-driven", "genai"), AGENT_LAYOUTS, (False, True), (False, True))
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(round_trip, cases))


def standalone():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve() / "empty project"
        root.mkdir()
        for agent, layout in AGENT_LAYOUTS.items():
            run(root, "setup", "--agent", agent)
            skill = root / layout.skills_dir / "govkit-setup/SKILL.md"
            assert "govkit unapply" in skill.read_text(encoding="utf-8")
            remove(root)
            assert not list(root.iterdir())
    print("Standalone setup verified for every agent")


def manual(root, python=sys.executable):
    put(root, "policies/delivery.md", b"Review examples before development.\n")
    profile = paths.GOVERNANCE_DIR / "examples/packs/gherkin-without-llm.yaml"
    run(root, "profile", "apply", "--profile", profile, python=python)
    run(root, "pack", "apply", python=python)
    run(root, "pack", "verify", python=python)


def older(python):
    """Build genuine release fixtures with a separate interpreter. Never upgrade the fixture CLI."""
    for case in ("setup", "manual", "spec-driven", "genai"):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            assert "0.27.0" in run(root, "--version", python=python)
            if case == "setup":
                run(root, "setup", "--agent", "copilot", python=python)
            elif case == "manual":
                manual(root, python)
            else:
                install(root, "codex", case, "github", False, [], python=python)
            assert not (root / ".govkit/installation.json").exists()
            if case == "setup":
                remove(root, INCLUDE, status="no-op")
            else:
                remove(root, INCLUDE, status="blocked")
            if case in ("spec-driven", "genai"):
                originals = {p: (root / p).read_bytes() for p in (STACK, BOUNDARIES)}
                run(root, "upgrade", "--target", ".")
                preview = remove(root, INCLUDE, status="blocked")
                assert all((root / p).read_bytes() == value for p, value in originals.items())
                assert not any(
                    op["path"] in originals and op["action"] == "remove"
                    for op in preview["operations"]
                )
            print("Published 0.27.0 protected", case, flush=True)


def lifecycle():
    with tempfile.TemporaryDirectory() as directory:
        workspace = Path(directory).resolve()
        root = workspace / "manual"
        root.mkdir()
        manual(root)
        remove(root, INCLUDE)
        assert (
            root / "policies/delivery.md"
        ).read_bytes() == b"Review examples before development.\n"
        assert not (root / ".govkit").exists()

        active = workspace / "orders"
        active.mkdir()
        brownfield(active, "github")
        install(active, "codex", "genai", "github", True, ["--pdg", "--pdg-authority"])
        run(active, "init", "reserve-tool", "--target", ".")
        feature = snapshot(active / "features/reserve-tool")
        skill = ".agents/skills/govkit-team/SKILL.md"
        put(active, skill, b"Team skill\n")
        nested = active / "services/AGENTS.md"
        nested.write_bytes(nested.read_bytes() + b"New instruction\r\n")
        for mode in (INCLUDE, FORGET):
            early = shutil.copytree(active, workspace / ("early" + mode))
            late = shutil.copytree(active, workspace / ("late" + mode))
            remove(early, mode)
            remove(late)
            remove(late, status="no-op")
            remove(late, mode)
            assert snapshot(early) == snapshot(late), mode
            assert (late / STACK).exists() == (mode == FORGET)
            assert (late / skill).read_bytes() == b"Team skill\n"
            assert snapshot(late / "features/reserve-tool") == feature
            if mode == FORGET:
                original = (late / STACK).read_bytes()
                remove(late, INCLUDE, status="no-op")
                install(late, "codex", "spec-driven", "github", False, [])
                remove(late, INCLUDE)
                assert (late / STACK).read_bytes() == original

        caller = put(active, ".github/workflows/report.yml", b"steps:\n- run: govkit validate\n")
        blocked = remove(active, status="blocked")
        assert any(dep["path"] == ".github/workflows/report.yml" for dep in blocked["dependencies"])
        caller.unlink()
        remove(active)
        assert nested.read_bytes() == b"New instruction\r\n"
        missing = shutil.copytree(active, workspace / "missing")
        (missing / RETAINED).unlink()
        remove(missing, INCLUDE, status="no-op")
        assert (missing / STACK).is_file()

        (active / STACK).write_bytes(b"Adopted by team\n")
        gates = active / "ci/github"
        (gates / "baseline.yml").unlink()
        moved = (gates / "quality-gate.yml").rename(gates / "team.yml")
        saved = moved.read_bytes()
        recreated = gates / "verification-run.yml"
        recreated.unlink()
        recreated.write_bytes(b"steps: []\n")
        remove(active, INCLUDE)
        assert not (active / RETAINED).exists() and not (gates / "baseline.yml").exists()
        assert moved.read_bytes() == saved and recreated.read_bytes() == b"steps: []\n"
        assert (active / STACK).read_bytes() == b"Adopted by team\n"
        assert (active / skill).read_bytes() == b"Team skill\n"
        assert snapshot(active / "features/reserve-tool") == feature
        remove(active, INCLUDE, status="no-op")
    print("Manual packs, CI blockers, feature preservation, delayed cleanup and reinstall verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--previous-python", type=Path, help="Python with the published 0.27.0 wheel"
    )
    parser.add_argument(
        "--windows", action="store_true", help="Deep venv and legacy path limit subset"
    )
    args = parser.parse_args()
    standalone()
    if args.windows:
        round_trip(("spec-driven", "codex", True, True))
        return
    matrix()
    lifecycle()
    if args.previous_python:
        older(args.previous_python.absolute())


if __name__ == "__main__":
    main()
