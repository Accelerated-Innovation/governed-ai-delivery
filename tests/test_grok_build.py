"""The Grok Build desktop contract, exercised through public commands."""

import json
import re
from unittest.mock import patch

import pytest
import yaml

from cli import installation, paths
from cli.agent_layout import AGENTS, canonical_agent
from cli.installation import RECEIPT, read_receipt
from cli.manifest import read_manifest
from cli.schema_validation import validate_document
from tests.agent_reference import INSTALL_ID
from tests.preset_reference import _run
from tests.test_capability_packs import profile
from tests.test_pack_store import write_profile
from tests.test_unapply import snapshot

AGENT = "grok-build"
SPELLINGS = (AGENT, "cursor")
API = ("--type", "api", "--stack", "python-fastapi", "--ci", "github")


def test_shared_source_and_identity():
    assert canonical_agent("cursor") == canonical_agent(AGENT) == AGENT
    assert "cursor" not in AGENTS
    assert AGENTS[AGENT].layout is AGENTS["codex"].layout
    descriptor = read_manifest(AGENT)
    validate_document(descriptor, "agent-manifest")
    assert descriptor["preset_source"] == AGENTS[AGENT].preset_source == "codex"
    assert {p.name for p in (paths.AGENTS_DIR / AGENT).iterdir() if not p.name.startswith(".")} == {
        "manifest.json"
    }


@pytest.mark.parametrize(
    "name",
    ["profile", "resolution", "pack-lock", "installation", "capability-pack", "extension-manifest"],
)
def test_schema_agent_ids_match_registry(name):
    # Each contract has one agent enumeration, including the embedded profile.
    enums = []

    def collect(node):
        if "codex" in node.get("enum", ()):
            enums.append(node["enum"])
        return node

    path = paths.GOVERNANCE_DIR / "schemas" / f"{name}.schema.json"
    json.loads(path.read_bytes(), object_hook=collect)
    (allowed,) = enums
    expected = set(AGENTS)
    assert AGENT in expected
    if name in {"profile", "resolution", "pack-lock"}:
        expected.add(None)
    assert set(allowed) == expected


def run(root, *args):
    status, output = _run(root, *args)
    assert status == 0, output
    if args[0] in {"setup", "apply"}:
        assert "Grok Build" in output and "desktop app only" in output
        assert "Terminal UI is not verified" in output
    return output


@pytest.mark.parametrize("name", SPELLINGS)
@pytest.mark.parametrize(
    "flags",
    [
        (),
        ("--detect",),
        ("--level", "4"),
        ("--level", "5", "--detect"),
        ("--level", "4", "--preset", "genai"),
    ],
)
def test_level_installer_is_never_selected(tmp_path, name, flags):
    before = snapshot(tmp_path)
    status, message = _run(tmp_path, "apply", "--agent", name, *flags)
    assert status and "--preset" in message
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("pack", ["loop-engineering", "skill-oriented-agent-architecture"])
def test_restricted_pack_refuses_grok_without_writes(tmp_path, pack):
    root = tmp_path / "orders"
    write_profile(root, profile([pack], agent=AGENT))
    before = snapshot(root)
    status, output = _run(root, "pack", "apply")
    assert status and pack in output and AGENT in output
    assert snapshot(root) == before


def preview_and_install(root, command, *args):
    before = snapshot(root)
    output = run(root, command, *args, "--preview" if command == "setup" else "--detect")
    assert before == snapshot(root)
    assert "cursor" not in output.replace(str(root), "").lower()
    run(root, command, *args)


@pytest.mark.e2e
@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
@pytest.mark.parametrize("guided", [False, True])
def test_alias_and_canonical_install_identical(tmp_path, preset, guided):
    trees = []
    for index, name in enumerate(SPELLINGS):
        root = tmp_path / str(index) / "orders"
        root.mkdir(parents=True)
        with patch.object(installation, "uuid") as ids:
            ids.uuid4.return_value = INSTALL_ID
            if guided:
                preview_and_install(root, "setup", "--agent", name)
                setup = (root / ".agents/skills/govkit-setup/SKILL.md").read_text()
                assert (
                    "Grok Build" in setup
                    and "--agent grok-build" in setup
                    and "agent: grok-build" in setup
                )
                assert "codex" not in setup.lower()
                assert "desktop app only" in setup and "Terminal UI is not verified" in setup
                assert (
                    "govkit pack list --json" in setup
                    and "Offer `--agent-architecture` only if the application" not in setup
                )
                assert read_receipt((root / RECEIPT).read_bytes())["agents"] == [AGENT]
            preview_and_install(
                root,
                "apply",
                "--agent",
                name,
                "--preset",
                preset,
                *API,
            )
        run(root, "pack", "verify")
        run(root, "profile", "preview", "--agent", name)
        run(root, "profile", "apply", "--agent", name)
        assert not (root / ".govkit/marker.json").exists()
        assert read_receipt((root / RECEIPT).read_bytes())["agents"] == [AGENT]
        accepted = yaml.safe_load((root / ".govkit/profile.yaml").read_text())
        resolution = json.loads((root / ".govkit/resolution.json").read_bytes())
        lock = json.loads((root / ".govkit/pack-lock.json").read_bytes())
        assert accepted["integrations"]["agent"] == lock["agent"] == AGENT
        assert lock["profile"] == resolution["profile"] == accepted
        assert lock["skill_rendering"] == "install-as-v4"
        assert "cursor" not in json.dumps([resolution, lock]).lower()
        skills = root / ".agents/skills"
        assert (skills / "govkit-spec-planning/SKILL.md").is_file()
        rules = (root / "AGENTS.md").read_text()
        assert "Grok Build" in rules and "/govkit-spec-planning" in rules
        assert (root / "services/AGENTS.md").is_file()
        for path in [*root.rglob("AGENTS.md"), *skills.glob("*/SKILL.md")]:
            if ".govkit" not in path.parts:
                text = path.read_text()
                assert "$govkit-" not in text and "Codex" not in text, path
        trees.append({p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()})
    assert trees[0] == trees[1]


@pytest.mark.parametrize("flags", [("--detect",), ()])
def test_unsupported_agent_architecture_explains_refusal(tmp_path, flags):
    before = snapshot(tmp_path)
    status, text = _run(
        tmp_path,
        "apply",
        "--agent",
        "cursor",
        "--preset",
        "genai",
        *API,
        "--agent-architecture",
        *flags,
    )
    assert status and "skill-oriented-agent-architecture" in text and AGENT in text
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize(
    ("command", "skill", "extra"),
    [
        ("setup", "govkit-setup", ()),
        ("apply", "govkit-spec-planning", ("--preset", "spec-driven", *API)),
    ],
)
def test_warns_about_shadowing_without_changing_team_files(tmp_path, command, skill, extra):
    copies = [
        tmp_path / folder / "skills" / skill / "SKILL.md"
        for folder in (".claude", ".cursor", ".codex")
    ]
    for other in copies:
        other.parent.mkdir(parents=True)
        other.write_bytes(b"team skill\r\n")
    before = snapshot(tmp_path)
    args = (command, "--agent", "cursor", *extra)
    preview = run(tmp_path, *args, "--preview" if command == "setup" else "--detect")
    assert snapshot(tmp_path) == before
    flags = ()
    if command == "apply":
        digest = re.search(r"Preview digest: ([a-f0-9]{64})", preview)[1]
        flags = ("--expected-digest", digest)
    installed = run(tmp_path, *args, *flags)
    for other in copies:
        for output in (preview, installed):
            assert other.relative_to(tmp_path).as_posix() in output and "shadow" in output
        assert other.read_bytes() == b"team skill\r\n"
    assert (tmp_path / ".agents/skills" / skill / "SKILL.md").is_file()


def test_native_body_change_preserves_original_frontmatter():
    from cli.native_skills import render_native_skill

    header = b"---\nname: govkit-fix-record\ndescription: 'Keep this quoting' # note\n---\n"
    files = {"SKILL.md": header + b"Use $govkit-spec-planning."}
    native = render_native_skill(files, "govkit-fix-record", {}, AGENT)
    assert native["SKILL.md"] == header + b"Use /govkit-spec-planning."


@pytest.mark.e2e
@pytest.mark.parametrize(
    ("kind", "stack"),
    [("ui-react", None), ("data", "databricks-lakehouse"), ("api", "python-fastapi")],
)
def test_azure_rule_placement_and_reapply(tmp_path, kind, stack):
    if kind == "api":
        for folder in ("api", "services", "ports", "adapters"):
            path = tmp_path / "src/orders" / folder
            path.mkdir(parents=True)
            (path / "main.py").touch()
        (tmp_path / "src/orders/__init__.py").touch()
    args = (
        "apply",
        "--agent",
        "grok-build",
        "--preset",
        "spec-driven",
        "--type",
        kind,
        "--ci",
        "azure",
    )
    if stack:
        args += ("--stack", stack)
    run(tmp_path, *args)
    if kind == "api":
        assert (tmp_path / "src/orders/services/AGENTS.md").exists()
        assert not (tmp_path / "services/AGENTS.md").exists()
    if kind == "data":
        assert (tmp_path / ".agents/rules/bronze.md").exists()
    for path in [*tmp_path.rglob("AGENTS.md"), *(tmp_path / ".agents").rglob("*.md")]:
        if ".govkit" not in path.parts:
            text = path.read_text()
            assert "$govkit-" not in text and "Codex" not in text, path
    run(tmp_path, *args)
    run(tmp_path, "pack", "verify")
