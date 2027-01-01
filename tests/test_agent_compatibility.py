"""Fresh public installs and replay of actual pre-refactor files, including setup ownership."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from cli import paths, version
from cli.installation import RECEIPT, read_receipt
from cli.pack_store import verify_lock
from tests.agent_reference import AGENTS, PRESETS, observe_preset, observe_setup
from tests.preset_reference import _run
from tests.test_unapply import actions, preview, put, snapshot

BASELINE = json.loads(
    (Path(__file__).parent / "fixtures/agent-compatibility-0.29.0.json").read_bytes()
)


@pytest.mark.parametrize("agent", AGENTS)
def test_setup_bytes_and_receipt(tmp_path, agent, monkeypatch):
    # Receipts and locks stamp this field. Compare the same inputs across CLI releases.
    monkeypatch.setattr(version, "GOVKIT_VERSION", BASELINE["version"])
    skill, receipt = observe_setup(tmp_path, agent, _run)
    assert skill == BASELINE["setup_skill"]
    assert receipt == BASELINE["setup_receipts"][agent]


@pytest.mark.e2e
@pytest.mark.parametrize("agent", AGENTS)
@pytest.mark.parametrize("preset", PRESETS)
def test_fresh_preset_matches_wheel(tmp_path, agent, preset, monkeypatch):
    monkeypatch.setattr(version, "GOVKIT_VERSION", BASELINE["version"])
    assert (
        observe_preset(tmp_path / "orders", agent, preset, _run)
        == BASELINE["presets"][agent][preset]
    )


def restore_setup(root, agent):
    receipt = BASELINE["setup_receipts"][agent].encode()
    record = read_receipt(receipt)
    (path,) = record["files"]
    put(root, RECEIPT, receipt)
    put(root, path, BASELINE["setup_skill"].encode()).chmod(record["files"][path]["installed_mode"])
    return path


@pytest.mark.parametrize("agent", AGENTS)
def test_frozen_setup_is_still_removable(tmp_path, agent):
    skill = restore_setup(tmp_path, agent)
    plan = preview(tmp_path)
    assert plan.document["agents"] == [agent]
    assert actions(plan)[skill] == "remove"


def test_frozen_lock_and_receipt_replay_offline(tmp_path, monkeypatch):
    for name, content in BASELINE["manual_install"].items():
        put(tmp_path, name, content.encode())
    receipt = read_receipt((tmp_path / RECEIPT).read_bytes())
    for name, entry in receipt["files"].items():
        (tmp_path / name).chmod(entry["installed_mode"])
    monkeypatch.setattr(paths, "AGENTS_DIR", tmp_path / "no-agents")
    monkeypatch.setattr(paths, "EXTENSION_PACKS_DIR", tmp_path / "no-packs")
    before = snapshot(tmp_path)
    verification = verify_lock(tmp_path)
    assert verification.ready, verification.decisions
    plan = preview(tmp_path)
    assert actions(plan)[".agents/skills/sample-help/SKILL.md"] == "remove"
    assert snapshot(tmp_path) == before


class SetupCollision(AssertionError):
    """Only the reproduced ownership conflict is expected until M1.1."""


@pytest.mark.parametrize(
    "position",
    [
        "first",
        pytest.param(
            "last",
            marks=pytest.mark.xfail(
                strict=True, raises=SetupCollision, reason="M1.1: last shared path wins"
            ),
        ),
    ],
)
def test_codex_setup_ownership_is_independent_of_registration_order(tmp_path, position):
    skill = restore_setup(tmp_path, "codex")
    before = snapshot(tmp_path)
    # The inventory is built at import time. Use a fresh interpreter for each
    # order so neither registration nor an import reload leaks into other tests.
    code = """
import sys
from pathlib import Path
from cli.agent_layout import AGENT_LAYOUTS

extra = {"test-agent": AGENT_LAYOUTS["codex"]}
original = AGENT_LAYOUTS.copy()
AGENT_LAYOUTS.clear()
AGENT_LAYOUTS.update(extra | original if sys.argv[1] == "first" else original | extra)
from cli.unapply import preview_unapply

print(preview_unapply(Path(sys.argv[2])).to_json())
"""
    result = subprocess.run(
        [sys.executable, "-c", code, position, str(tmp_path)],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        check=True,
    )
    plan = json.loads(result.stdout)
    assert snapshot(tmp_path) == before
    if not plan["ready"] and plan["diagnostics"] == [
        f"{skill} — Setup ownership conflicts with the installation receipt."
    ]:
        raise SetupCollision(plan["diagnostics"])
    assert plan["ready"], plan["diagnostics"]
    assert plan["agents"] == ["codex"]
    assert [op["action"] for op in plan["operations"] if op["path"] == skill] == ["remove"]
