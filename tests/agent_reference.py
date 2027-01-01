"""Capture the original three agents with an installed wheel, outside the source tree."""

import hashlib
import json
import runpy
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

from cli import installation, paths, version

AGENTS = ("claude-code", "codex", "copilot")
PRESETS = ("spec-driven", "genai")
TESTS = Path(__file__).resolve().parent
FIXTURES = TESTS / "fixtures"
INSTALL_ID = "b38bff35-f973-47db-a8dd-000000000001"


def invoke(run, target, *args):
    with patch.object(installation, "uuid") as ids:
        ids.uuid4.return_value = INSTALL_ID
        status, output = run(target, *args)
    assert status == 0, (args, output)


def observe_setup(root, agent, run):
    invoke(run, root, "setup", "--agent", agent)
    (skill,) = root.rglob("SKILL.md")
    return skill.read_bytes().decode(), (root / installation.RECEIPT).read_bytes().decode()


def observe_preset(root, agent, preset, run):
    root.mkdir()
    invoke(
        run,
        root,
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
        "github",
    )
    invoke(run, root, "pack", "verify")
    # Keep individual native paths visible in diffs. Aggregate the large
    # pinned and project trees, including every path and its exact bytes.
    files = {}
    native = {}
    for file in root.rglob("*"):
        if file.is_file():
            name = file.relative_to(root).as_posix()
            files[name] = hashlib.sha256(file.read_bytes()).hexdigest()
            if name.startswith((".agents/", ".claude/", ".github/")) or (
                file.name in {"AGENTS.md", "CLAUDE.md"} and not name.startswith(".govkit/")
            ):
                native[name] = files[name]
    return {
        "native": native,
        "file_count": len(files),
        "tree_sha256": hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(),
    }


def capture(wheel):
    # Confirm the interpreter actually uses the wheel whose identity we record.
    if not __debug__:
        raise RuntimeError("Wheel capture requires Python assertions")
    assert paths.REPO_ROOT.is_relative_to(sys.prefix)
    assert version.GOVKIT_VERSION == "0.29.0"
    with zipfile.ZipFile(wheel) as archive:
        for name in archive.namelist():
            if name.startswith("cli/") and not name.endswith("/"):
                assert archive.read(name) == (paths.REPO_ROOT.parent / name).read_bytes(), name

    run = runpy.run_path(str(TESTS / "preset_reference.py"))["_run"]
    result = {
        "wheel": wheel.name,
        "sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
        "version": version.GOVKIT_VERSION,
        "setup_receipts": {},
        "presets": {},
    }
    for agent in AGENTS:
        with tempfile.TemporaryDirectory() as directory:
            skill, receipt = observe_setup(Path(directory), agent, run)
            result.setdefault("setup_skill", skill)
            assert result["setup_skill"] == skill
            result["setup_receipts"][agent] = receipt
        result["presets"][agent] = {}
        for preset in PRESETS:
            with tempfile.TemporaryDirectory() as directory:
                result["presets"][agent][preset] = observe_preset(
                    Path(directory) / "orders", agent, preset, run
                )

    # Reuse the historical sample pack as input. Capture actual v3 outputs
    # and ownership history for offline replay, without freezing a whole bundle.
    sample = FIXTURES / "native-skill-rendering-v2/.govkit"
    (pack,) = (sample / "packs/sample").iterdir()
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "service"
        target.mkdir()
        source = Path(directory) / "profile.yaml"
        source.write_bytes((sample / "profile.yaml").read_bytes().replace(b"claude-code", b"codex"))
        invoke(run, target, "profile", "apply", "--profile", str(source))
        invoke(run, target, "pack", "apply", "--source", str(pack))
        invoke(run, target, "pack", "verify")
        result["manual_install"] = {
            p.relative_to(target).as_posix(): p.read_bytes().decode()
            for p in target.rglob("*")
            if p.is_file()
        }
    return result


if __name__ == "__main__":
    print(json.dumps(capture(Path(sys.argv[1])), indent=2, sort_keys=True))
