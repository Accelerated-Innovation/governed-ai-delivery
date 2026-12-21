"""Compare marker-free delivery in an isolated wheel with the 0.26.0 observations.

Run with the installed wheel's Python and -I. Supply case keys to check a
subset. This uses the internal installer until the public cutover.
"""

import os
import re
import runpy
import sys
import tempfile
from pathlib import Path

from cli import paths
from cli.apply_preset import preview_preset
from cli.extension_inventory import installed_extensions
from cli.pack_loading import bundled_catalog
from cli.pack_store import verify_lock
from cli.preset_install import apply_setup, preview_setup


def exercise(case, expected, target, catalog, invoke):
    agent, kind, level, ci, stack = case.split("|")
    selection = preview_preset(
        "genai" if level == "5" else "spec-driven",
        repository="orders",
        agent=agent,
        project_type=kind,
        ci=ci,
        stack=None if stack == "-" else stack,
        catalog=catalog,
    )
    preview = preview_setup(target, selection)
    assert not list(target.iterdir())
    apply_setup(preview)
    assert verify_lock(target).ready and installed_extensions(target).ready, case

    def check(key, *args, code=None):
        actual, output = invoke(target, *args)
        expected_exit = expected["commands"]["exit"][key] if code is None else code
        assert actual == expected_exit, (case, key, actual, expected_exit, output)
        assert not (target / ".govkit/marker.json").exists(), case
        return output

    findings = check("doctor", "doctor")
    assert sorted(set(re.findall(r"\bD\d{3}\b", findings))) == expected["commands"]["doctor"], case
    check("validate_empty", "validate")
    check("calibrate", "calibrate", "--non-interactive")
    checklist = (target / "GOVKIT_CALIBRATION_CHECKLIST.md").read_text(encoding="utf-8")
    assert re.findall(r"^## \d+\. (.+)$", checklist, re.MULTILINE) == expected["calibration"], case
    created = check("init", "init", "check-me")
    assert "from " + expected["starter"]["name"] in created, case
    feature = target / "features/check-me"
    assert {p.relative_to(feature).as_posix() for p in feature.rglob("*") if p.is_file()} == set(
        expected["starter"]["files"]
    ), case
    check("validate_draft", "validate")
    check("conform", "conform", code=1)
    check("fix_init", "fix", "init", "fix-test")
    feature.rename(target / "draft")
    check("validate_fix_only", "validate")
    check("upgrade", "upgrade", code=0)
    assert verify_lock(target).ready and installed_extensions(target).ready, case


if __name__ == "__main__":
    assert Path(sys.prefix) in paths.REPO_ROOT.parents
    # Exercise only the wheel and its runtime dependencies.
    os.environ["PATH"] = ""
    reference = runpy.run_path(str(Path(__file__).with_name("preset_reference.py")))
    rows = reference["expectations"]()
    catalog = bundled_catalog()
    cases = sys.argv[1:] or list(rows)
    for case in cases:
        with tempfile.TemporaryDirectory() as directory:
            exercise(case, rows[case], Path(directory), catalog, reference["_run"])
        print(f"{case} passed", flush=True)
    print(f"Verified delivery for {len(cases)} configurations.")
