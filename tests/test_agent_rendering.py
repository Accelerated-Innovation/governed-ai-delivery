"""Exercise the next rendering contract without enabling a new production agent."""

import json
import shutil

import pytest
import yaml

from cli import paths
from cli.installation import RECEIPT, Installation, begin, read_receipt
from cli.native_skills import render_native_skill
from cli.pack_loading import PackError
from cli.pack_store import verify_lock
from cli.schema_validation import DocumentError, canonical_json, validate_document
from cli.skill_templating import expand_skill_tokens
from tests.preset_reference import _run
from tests.test_agent_compatibility import BASELINE
from tests.test_agent_registration import register_sample, sample_descriptor
from tests.test_unapply import actions, preview, put, snapshot
from tests.test_unapply_execute import execute


@pytest.fixture(params=[("/", "disable"), ("@skills:", "user")])
def policy(request, monkeypatch):
    return register_sample(monkeypatch, *request.param).invocation


def test_plugin_namespace_survives_an_alias_and_grok_replay_is_unchanged():
    raw = (
        b"---\nname: help\ndescription: Help\n---\n"
        b"Run /help:deploy or /help. See $govkit-adr-author:details.\n"
    )
    files = {"SKILL.md": raw}
    devin = render_native_skill(files, "sample-help", {}, "devin")
    assert b"Run /help:deploy or @skills:sample-help." in devin["SKILL.md"]
    grok = render_native_skill(files, "sample-help", {}, "grok-build")
    assert b"See /govkit-adr-author:details." in grok["SKILL.md"]


@pytest.mark.parametrize("value", ["false", "true", '"false"', "null", "0", "missing"])
def test_native_policy_is_scoped_to_commands_and_explicit_false(policy, value):
    raw = (
        "---\nname: help\ndescription: Invoke /help or $govkit-adr-author.\n---\n"
        "Try `$help` or /govkit-spec-planning. Use `${{architecture_preflight_skill}}`.\n"
        "Leave /govkit-specs:govkit-feature-create $HOME /other /govkit-folder/path govkit-adr-author.md and .agents/skills/govkit-plan alone.\n"
        "[link](/govkit-example) https://example.test/$govkit-example\n"
        "[ref]: /govkit-example\n"
    ).encode()
    config = "interface:\n  default_prompt: Use $help.\n"
    if value != "missing":
        config += f"policy:\n  allow_implicit_invocation: {value}\n"
    files = {
        "SKILL.md": raw,
        "agents/openai.yaml": config.encode(),
        "guide.md": b"$govkit-spec-planning",
    }
    rendered = render_native_skill(files, "govkit-help", {}, "test-agent")
    text = rendered["SKILL.md"].decode()
    meta = yaml.safe_load(text.split("---", 2)[1])
    assert (
        meta["description"]
        == f"Invoke {policy.prefix}govkit-help or {policy.prefix}govkit-adr-author."
    )
    assert f"Try `{policy.prefix}govkit-help` or {policy.prefix}govkit-spec-planning." in text
    assert policy.command("govkit-ui-architecture-preflight") in expand_skill_tokens(text, "ui")
    assert text.split("Leave ")[1] == raw.decode().split("Leave ")[1]
    assert meta.get("triggers") == (
        ["user"] if policy.manual == "user" and value == "false" else None
    )
    assert meta.get("disable-model-invocation") is (
        True if policy.manual == "disable" and value == "false" else None
    )
    assert (
        yaml.safe_load(rendered["agents/openai.yaml"])["interface"]["default_prompt"]
        == f"Use {policy.prefix}govkit-help."
    )
    assert rendered["guide.md"] == files["guide.md"]
    assert files["SKILL.md"] == raw and files["agents/openai.yaml"] == config.encode()


@pytest.fixture
def private_bundle(tmp_path, monkeypatch, policy):
    # Add the private test ID only to temporary copies of the public contracts.
    governance = tmp_path / "governance"
    shutil.copytree(paths.GOVERNANCE_DIR / "schemas", governance / "schemas")
    shutil.copytree(paths.GOVERNANCE_DIR / "ci", governance / "ci")
    for name in (
        "profile",
        "resolution",
        "pack-lock",
        "installation",
        "capability-pack",
        "extension-manifest",
    ):
        path = governance / "schemas" / f"{name}.schema.json"
        text = path.read_text()
        assert '"codex"' in text
        path.write_text(text.replace('"codex"', '"codex", "test-agent"'))
    monkeypatch.setattr(paths, "GOVERNANCE_DIR", governance)
    sample_descriptor(tmp_path, monkeypatch)


def preset_args(preset):
    return (
        "apply",
        "--agent",
        "shortcut",
        "--preset",
        preset,
        "--type",
        "api",
        "--ci",
        "github",
        "--stack",
        "python-fastapi",
    )


@pytest.mark.e2e
@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
def test_shared_agent_round_trip(tmp_path, monkeypatch, private_bundle, policy, preset):
    root = tmp_path / "orders"
    root.mkdir()
    team = b"Team Codex examples $govkit-help /govkit-help\r\n"
    rules = put(root, "AGENTS.md", team)
    custom = put(root, ".agents/skills/team/SKILL.md", team)

    def run(*args):
        status, output = _run(root, *args)
        assert status == 0, output
        return output

    run("setup", "--agent", "shortcut")
    setup = (root / ".agents/skills/govkit-setup/SKILL.md").read_text()
    assert "--agent test-agent" in setup and "agent: test-agent" in setup
    assert "Sample Agent" in setup and "codex" not in setup.lower()
    args = preset_args(preset)
    before = snapshot(root)
    assert "test-agent" in run(*args, "--detect")
    assert before == snapshot(root)
    run(*args)
    run("profile", "preview", "--agent", "shortcut")
    run("pack", "verify")
    assert read_receipt((root / RECEIPT).read_bytes())["agents"] == ["test-agent"]
    lock = json.loads((root / ".govkit/pack-lock.json").read_bytes())
    assert lock["agent"] == lock["profile"]["integrations"]["agent"] == "test-agent"
    assert lock["skill_rendering"] == "install-as-v4"
    assert "shortcut" not in json.dumps(lock)
    assert (root / ".govkit/resolution.json").is_file()
    assert rules.read_bytes().startswith(team) and custom.read_bytes() == team
    managed = rules.read_bytes()[len(team) :].decode()
    assert "Sample Agent" in managed and "Codex" not in managed
    assert policy.command("govkit-spec-planning") in managed
    assert "$govkit-" not in managed
    pins = root / ".govkit/packs"
    (pinned,) = pins.glob("*/*/rules/AGENTS.md")
    assert pinned.read_text().strip() in managed
    assert (
        policy.command("govkit-architecture-preflight")
        in (root / ".agents/skills/govkit-fix-record/SKILL.md").read_text()
    )
    assert "Codex" not in (root / ".agents/skills/govkit-spec-planning/SKILL.md").read_text()
    run(*args)
    path = root / ".govkit/pack-lock.json"
    expected = (canonical_json(lock) + "\n").encode()
    assert path.read_bytes() == expected
    path.write_text(canonical_json(dict(lock, skill_rendering="install-as-v3")) + "\n")
    assert not verify_lock(root).ready
    path.write_bytes(expected)
    monkeypatch.setattr(paths, "AGENTS_DIR", tmp_path / "absent-agents")
    with monkeypatch.context() as patch:
        patch.setattr(paths, "EXTENSION_PACKS_DIR", tmp_path / "absent-packs")
        assert verify_lock(root).ready
    # Removal also consults the distribution's trusted template catalog.
    plan = preview(root)
    assert actions(plan)[".agents/skills/govkit-setup/SKILL.md"] == "remove"
    execute(root)
    assert rules.read_bytes() == custom.read_bytes() == team


def test_private_id_rejected_by_public_schema(policy):
    doc = json.loads(BASELINE["manual_install"][".govkit/pack-lock.json"])
    for name in ("test-agent", "shortcut"):
        with pytest.raises(DocumentError):
            validate_document(dict(doc, agent=name), "pack-lock")


def test_frozen_agent_cannot_opt_into_v4_through_lock(tmp_path):
    for name, content in BASELINE["manual_install"].items():
        put(tmp_path, name, content.encode())
    path = tmp_path / ".govkit/pack-lock.json"
    lock = json.loads(path.read_bytes())
    assert verify_lock(tmp_path).ready
    path.write_text(canonical_json(dict(lock, skill_rendering="install-as-v4")) + "\n")
    assert not verify_lock(tmp_path).ready


def test_preset_cannot_claim_another_agents_setup(tmp_path, private_bundle):
    root = tmp_path / "orders"
    root.mkdir()
    assert _run(root, "setup", "--agent", "codex")[0] == 0
    before = snapshot(root)
    args = preset_args("spec-driven")
    for flags in [("--detect",), ()]:
        status, output = _run(root, *args, *flags)
        assert status and "codex" in output and "test-agent" in output
        assert snapshot(root) == before
    # Writers also check ownership after taking the project lock.
    with pytest.raises(PackError, match="codex.*test-agent"):
        begin(root, Installation(setup_agent="test-agent"))
    assert snapshot(root) == before


def level_apply(root, *flags):
    return _run(
        root,
        "apply",
        "--agent",
        "codex",
        "--level",
        "4",
        "--type",
        "api",
        "--ci",
        "github",
        "--stack",
        "python-fastapi",
        *flags,
    )


@pytest.mark.parametrize("flags", [("--detect",), (), ("--force",)])
def test_level_apply_respects_shared_setup_owner(tmp_path, private_bundle, flags):
    root = tmp_path / "orders"
    root.mkdir()
    assert _run(root, "setup", "--agent", "shortcut")[0] == 0
    before = snapshot(root)
    status, output = level_apply(root, *flags)
    assert status and "test-agent" in output and "codex" in output
    assert snapshot(root) == before


def test_level_apply_accepts_same_agent_setup(tmp_path):
    assert _run(tmp_path, "setup", "--agent", "codex")[0] == 0
    before = snapshot(tmp_path)
    assert level_apply(tmp_path, "--detect")[0] == 0
    assert snapshot(tmp_path) == before
    status, output = level_apply(tmp_path)
    assert status == 0, output
    assert json.loads((tmp_path / ".govkit/marker.json").read_bytes())["agent"] == "codex"


def test_level_apply_rejects_damaged_setup_receipt(tmp_path):
    assert _run(tmp_path, "setup", "--agent", "codex")[0] == 0
    receipt = tmp_path / RECEIPT
    receipt.write_bytes(receipt.read_bytes() + b" ")
    before = snapshot(tmp_path)
    status, output = level_apply(tmp_path)
    assert status and RECEIPT in output
    assert snapshot(tmp_path) == before
