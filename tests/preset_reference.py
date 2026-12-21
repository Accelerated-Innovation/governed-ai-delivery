"""Capture observed installs from the published wheel, independently of preset logic.

Run with the isolated release interpreter, python -I tests/preset_reference.py WHEEL.
See the Increment 1 record for the exact command. No network or existing targets.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import sys
import tempfile
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from cli import paths, validate
from cli.govkit import main

WHEEL_SHA256 = "f01e31cf616efd802a274a94c4a419dd8be31ab388e51f34c348949051562d70"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _run(target, *args):
    output = io.StringIO()
    argv = ["govkit", *args, "--target", str(target)]
    with patch.object(sys, "argv", argv), redirect_stdout(output), redirect_stderr(output):
        try:
            main()
        except SystemExit as exc:
            return exc.code or 0, output.getvalue()
    return 0, output.getvalue()


def _hash(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def observe(case: str, root: Path) -> dict:
    """Run one fresh install, inspect the output, then exercise the installed commands."""
    agent, kind, level, ci, stack = case.split("|")
    target = root / "project"
    target.mkdir()
    codes = {}

    def run(key, *args):
        codes[key], output = _run(target, *args)
        return output

    overlay = [] if stack == "-" else ["--stack", stack]
    run("apply", "apply", "--agent", agent, "--type", kind, "--level", level, "--ci", ci, *overlay)
    marker = json.loads((target / ".govkit/marker.json").read_text(encoding="utf-8"))
    assert (marker["agent"], marker["level"]) == (agent, level)
    assert marker["options"] == {"type": kind, "ci": ci, **({"stack": stack} if overlay else {})}
    assert (target / "features").is_dir()
    files, rules, skills, gates = [], {}, [], []
    for path in sorted(target.rglob("*"), key=Path.as_posix):
        if not path.is_file():
            continue
        relative = path.relative_to(target).as_posix()
        if path.name == "SKILL.md":
            skills.append(relative)
        elif relative.startswith("ci/"):
            gates.append(relative)
        elif path.name == "AGENTS.md" or relative.startswith(
            (".claude/rules/", ".github/instructions/", ".agents/rules/")
        ):
            rules[relative] = _hash(path)
        else:
            files.append(relative)

    doctor = run("doctor", "doctor")
    run("validate_empty", "validate")
    run("calibrate", "calibrate", "--non-interactive")
    checklist = (target / "GOVKIT_CALIBRATION_CHECKLIST.md").read_text(encoding="utf-8")
    starter = "backend" if kind == "api" else kind
    created = run("init", "init", "check-me", "--starter", starter)
    feature = target / "features/check-me"
    template = re.search(r"from (starter_\w+)", created)
    assert template, created
    run("validate_draft", "validate")
    run("fix_init", "fix", "init", "fix-test")
    # A failing feature draft must not mask a successful exit for a broken fix.
    feature = feature.rename(root / "draft")
    run("validate_fix_only", "validate")
    return {
        "files": files,
        "rules": rules,
        "skills": skills,
        "gates": gates,
        "calibration": re.findall(r"^## \d+\. (.+)$", checklist, re.MULTILINE),
        "starter": {
            "name": template.group(1),
            "files": {
                p.relative_to(feature).as_posix(): _hash(p)
                for p in sorted(feature.rglob("*"))
                if p.is_file()
            },
        },
        "checks": [name for name, _ in validate._named_checks(level, kind)[1]],
        "commands": {"exit": codes, "doctor": sorted(set(re.findall(r"\bD\d{3}\b", doctor)))},
    }


def cases():
    selection = json.loads((FIXTURES / "legacy-resolution-baseline.json").read_text())
    return sorted(key for key in selection["cases"] if key.split("|")[2] in {"4", "5"})


def capture(wheel: Path):
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != WHEEL_SHA256:
        raise SystemExit("Expected the published PyPI 0.26.0 wheel")
    with zipfile.ZipFile(wheel) as release:
        for name in release.namelist():
            if name.startswith("cli/") and not name.endswith("/"):
                installed = Path(paths.__file__).parent.parent / name
                if installed.read_bytes() != release.read(name):
                    raise SystemExit(f"Installed payload differs from the release at {name}")
    observed = {}
    for key in cases():
        with tempfile.TemporaryDirectory() as root:
            observed[key] = observe(key, Path(root))
    return observed


# Group identical outcomes by only the axes that can affect each section.
# Fail capture if a supposedly irrelevant choice starts changing the output.
AXES = {
    "calibration": (0, 1),
    "checks": (2,),
    "commands": (0, 1, 2),
    "files": (1, 4),
    "gates": (1, 2, 3, 4),
    "rules": (0, 1, 2, 4),
    "skills": (0, 1, 2),
    "starter": (1, 2),
}


def _key(case, section):
    fields = case.split("|")
    return "|".join(fields[index] for index in AXES[section])


def compact(observed):
    result = {"wheel_sha256": WHEEL_SHA256, "count": len(observed)}
    for section in AXES:
        unique = {}
        for case, record in sorted(observed.items()):
            key = _key(case, section)
            value = record[section]
            if unique.setdefault(key, value) != value:
                raise ValueError(f"{section} needs more axes for {case}")
        groups = {}
        for key, value in sorted(unique.items()):
            group = groups.setdefault(
                json.dumps(value, sort_keys=True), {"for": [], "value": value}
            )
            group["for"].append(key)
        result[section] = list(groups.values())
    return result


def expectations():
    baseline = json.loads((FIXTURES / "preset-baseline-0.26.0.json").read_text(encoding="utf-8"))
    assert baseline["wheel_sha256"] == WHEEL_SHA256
    rows = {case: {} for case in cases()}
    assert len(rows) == baseline["count"] == 168
    for section in AXES:
        by_key = {key: row["value"] for row in baseline[section] for key in row["for"]}
        for case, record in rows.items():
            record[section] = by_key[_key(case, section)]
    return rows


if __name__ == "__main__":
    # Keep optional external validators and developer configuration out of this capture.
    os.environ["PATH"] = ""
    print(json.dumps(compact(capture(Path(sys.argv[1]))), sort_keys=True, indent=2))
