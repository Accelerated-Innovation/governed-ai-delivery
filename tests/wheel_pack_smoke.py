"""Run with a clean wheel Python and -I; never import this checkout's CLI."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from cli import pack_loading, paths
from cli.agent_layout import AGENT_LAYOUTS, AGENTS, legacy_layouts
from cli.overlay import load_overlay
from cli.pack_resolution import resolve_packs
from cli.pack_store import verify_lock
from cli.profiles import load_profile, parse_profile
from cli.version import GOVKIT_VERSION

assert Path(pack_loading.__file__).is_relative_to(sys.prefix)
catalog = pack_loading.bundled_catalog()
projected = {"agent-governance", "delivery-assurance", "genai-operations", "pdg-integration"}
assert {p.id for p in catalog if p.asset_set} == projected
assert {p.id for p in catalog} == projected | {
    "application-governance",
    "architecture-contracts",
    "gherkin-delivery",
    "llm-evaluation",
    "llm-application",
    "loop-engineering",
    "otter-skills",
    "skill-oriented-agent-architecture",
    "vision-inference",
}
command = [sys.executable, "-I", "-m", "cli.govkit", "pack"]
listed = subprocess.run(command + ["list", "--json"], check=True, capture_output=True, text=True)
available = {p["id"]: p for p in json.loads(listed.stdout)["available"]}
assert len(available) == len(catalog)
restricted = {
    "loop-engineering": ["claude-code"],
    "skill-oriented-agent-architecture": ["claude-code", "codex", "copilot"],
}
for name, entry in available.items():
    assert entry["agents"] == restricted.get(name, sorted(AGENT_LAYOUTS)), name
examples = sorted((paths.GOVERNANCE_DIR / "examples/packs").glob("*.yaml"))
assert len(examples) == 2
for example in examples:
    resolution = resolve_packs(load_profile(example), catalog, govkit_version=GOVKIT_VERSION)
    assert resolution.ready, resolution.decisions
    assert not {"gherkin-delivery", "llm-evaluation"} <= {p.id for p in resolution.packs}

frontmatter = {}
original_headers = {}
installs = refusals = 0
for agent, layout in AGENT_LAYOUTS.items():
    for pack in catalog:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "consumer"
            (target / ".govkit").mkdir(parents=True)
            profile = parse_profile(
                {
                    "schema_version": 1,
                    "source": {"reference": "policy.md", "authority": "accepted"},
                    "repository": {
                        "id": "wheel-fixture",
                        "project_type": "api",
                        **({"stack": "python-fastapi"} if pack.asset_set else {}),
                    },
                    "integrations": {
                        "agent": agent,
                        **({"ci": "github"} if pack.asset_set else {}),
                        **({"pdg": {"publishing": True}} if pack.id == "pdg-integration" else {}),
                    },
                    "capabilities": [{"id": pack.id}],
                    "policy": {"source": {"reference": "policy.md", "authority": "accepted"}},
                }
            )
            (target / ".govkit/profile.yaml").write_text(json.dumps(profile.document))
            options = ["--target", str(target), "--json"]
            if agent not in pack.agents:
                # A pack that does not support the profile's agent is refused
                # with a reason that names both, and nothing is installed.
                assert list(pack.agents) == restricted[pack.id]
                refused = subprocess.run(
                    command + ["apply", "--target", str(target)], capture_output=True, text=True
                )
                assert refused.returncode == 1, refused
                supported = ", ".join(restricted[pack.id])
                assert f"{pack.id} supports {supported} only" in refused.stderr, refused.stderr
                assert f"this profile's agent is {agent}" in refused.stderr, refused.stderr
                assert not (target / ".govkit/pack-lock.json").exists()
                assert not (target / layout.skills_dir).exists()
                refusals += 1
                continue
            result = subprocess.run(
                command + ["preview"] + options, check=True, capture_output=True, text=True
            )
            preview = json.loads(result.stdout)
            assert preview["resolution"]["execution"] == "not-run"
            assert not (target / ".govkit/pack-lock.json").exists()
            subprocess.run(
                command + ["apply"] + options, check=True, capture_output=True, text=True
            )
            assert verify_lock(target).ready
            if pack.asset_set:
                # These providers bind files only once the project inputs are known.
                lock = json.loads((target / ".govkit/pack-lock.json").read_text())
                assert lock["asset_rendering"] == "preset-v1"
                assert lock["execution"] == "not-run"
                if pack.id == "pdg-integration":
                    assert set(lock["project_files"]) == {
                        "ci/github/baseline.yml",
                        "ci/github/verification-run.yml",
                    }
                elif pack.id == "delivery-assurance":
                    assert "governance/approval_policy.yaml" in lock["project_files"]
                    assert any("/features/starter_backend/" in p for p in lock["files"])
                else:
                    assert any(not p.startswith(".govkit/") for p in lock["files"])
                for path in lock.get("project_files", {}):
                    assert (target / path).is_file()
            # Project files (#352): the wheel's own bytes at the stated destinations.
            # Independent packs keep the original no-stack profile coverage.
            written = {f.install_to: f for f in pack.files if f.written_for("api", None)}
            assert bool(written) is (pack.id == "architecture-contracts"), pack.id
            for destination, resource in written.items():
                assert (target / destination).read_bytes() == resource.content, destination
            if written:
                assert len(written) > 30, len(written)
                assert "docs/backend/architecture/BOUNDARIES.md" in written
                assert not (target / "docs/backend/architecture/TECH_STACK.md").exists()
                assert not (target / "governance/backend/go-arch-lint-reference.yml").exists()
                assert "no stack" in " ".join(preview.get("notices", []))
                assert not (target / "docs/data").exists() and not (target / "docs/ui").exists()
            for skill in pack.skills:
                native = target / layout.skills_dir / skill.install_as / "SKILL.md"
                if skill.project_types and "api" not in skill.project_types:
                    # A skill for other project types is not installed here (#320).
                    assert not native.exists(), native
                    continue
                assert native.is_file()
                if skill.project_types:
                    # Written for this project's docs area, from the wheel.
                    text = native.read_text()
                    assert "{{docs_area}}" not in text and "govkit:docs-area" not in text
                    assert "docs/backend/architecture/" in text
                assert (
                    yaml.safe_load(native.read_text().split("---", 2)[1])["name"]
                    == skill.install_as
                )
                if pack.id == "otter-skills":
                    metadata = yaml.safe_load(native.read_text().split("---", 2)[1])
                    config = yaml.safe_load((native.parent / "agents/openai.yaml").read_text())
                    manual = skill.install_as == "otter-user-pov-sliced-stories"
                    assert config["policy"]["allow_implicit_invocation"] is (not manual)
                    policy = AGENTS[agent].invocation
                    prefix = policy.prefix if policy.adapt_guidance else "$"
                    assert f"{prefix}{skill.install_as}" in config["interface"]["default_prompt"]
                    actual = {
                        key: metadata[key]
                        for key in ("triggers", "disable-model-invocation")
                        if key in metadata
                    }
                    assert actual == (policy.manual_metadata() if manual else {})
                    pinned = (
                        target
                        / ".govkit/packs"
                        / pack.id
                        / pack.digest
                        / skill.path
                        / "agents/openai.yaml"
                    )
                    assert (
                        pinned.read_bytes()
                        == (pack.root / skill.path / "agents/openai.yaml").read_bytes()
                    )
                if pack.id in {"application-governance", "gherkin-delivery", "llm-evaluation"}:
                    assert skill.install_as.startswith("govkit-"), (pack.id, skill.install_as)
                    source = pack.root / skill.path / "SKILL.md"
                    native = target / layout.skills_dir / skill.install_as / "SKILL.md"
                    for skill_path in (source, native):
                        name = yaml.safe_load(skill_path.read_text().split("---", 2)[1])["name"]
                        assert name == skill_path.parent.name == skill.install_as, skill_path
            assert not (target / ".govkit/marker.json").exists()
            assert not (target / "features").exists()
            before = {
                p.relative_to(target): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in target.rglob("*")
                if p.is_file()
            }
            subprocess.run(
                command + ["apply"] + options, check=True, capture_output=True, text=True
            )
            assert before == {
                p.relative_to(target): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in target.rglob("*")
                if p.is_file()
            }
            for skill in (target / layout.skills_dir).glob("*/SKILL.md"):
                content = skill.read_text()
                assert "{{pack_root}}" not in content
                header = content.split("---", 2)[1]
                if skill.parent.name == "otter-user-pov-sliced-stories":
                    header = header.replace("\ndisable-model-invocation: true\n", "\n")
                # Devin rewrites slash commands inside descriptions. Compare all
                # metadata after accounting for that change and the manual trigger.
                fields = yaml.safe_load(header)
                if agent == "devin":
                    if skill.parent.name == "otter-user-pov-sliced-stories":
                        assert fields.pop("triggers") == ["user"]
                    assert "/govkit-" not in fields["description"]
                    fields["description"] = fields["description"].replace(
                        "@skills:govkit-", "/govkit-"
                    )
                else:
                    assert original_headers.setdefault(skill.parent.name, header) == header
                assert frontmatter.setdefault(skill.parent.name, fields) == fields, (agent, skill)
                for reference in re.findall(r"\]\((references/[^)]+)\)", content):
                    assert (skill.parent / reference).is_file(), reference
            moved = Path(directory) / "relocated"
            shutil.move(target, moved)
            assert verify_lock(moved).ready
            if pack.id == "llm-evaluation":
                shutil.rmtree(moved / layout.skills_dir)
                record = moved / "results.json"
                record.write_text('{"cases":[{"id":"hello","expected":"hello","actual":"hello"}]}')
                check = command + [
                    "check",
                    "--target",
                    str(moved),
                    "llm-exact-match",
                    "--",
                    "--results",
                    "results.json",
                ]
                subprocess.run(check, check=True, capture_output=True, text=True)
                record.write_text('{"cases":[{"id":"hello","expected":"hello","actual":"wrong"}]}')
                failed = subprocess.run(check, capture_output=True, text=True)
                assert failed.returncode == 1 and json.loads(failed.stdout)["failed"] == ["hello"]
            if pack.id == "skill-oriented-agent-architecture":
                template = (pack.root / "templates/preflight-soaa.md").read_text()
                block = template.split("```yaml\n", 1)[1].split("```", 1)[0]
                (moved / "preflight.md").write_text(f"```yaml\n{block}```\n")
                check = command + [
                    "check",
                    "--target",
                    str(moved),
                    "soaa-applicability",
                    "--",
                    "--preflight",
                    "preflight.md",
                ]
                unknown = subprocess.run(check, capture_output=True, text=True)
                report = json.loads(unknown.stdout)
                assert unknown.returncode == 1 and len(report["conditions"]["unknown"]) == 12
                omitted = re.sub(
                    r"status: unknown, reason: \"\", evidence: \"\", owner: \"\", change_trigger: \"\"",
                    'status: not-applicable, reason: "No such port", evidence: "ports.py", '
                    'owner: "team", change_trigger: "A port is added"',
                    block,
                )
                (moved / "preflight.md").write_text(f"```yaml\n{omitted}```\n")
                subprocess.run(check, check=True, capture_output=True, text=True)
            installs += 1
# A project file (#352, ADR 0047): a local pack given with --source, through the
# wheel's own command and schemas. Written when absent, left once edited.
with tempfile.TemporaryDirectory() as directory:
    source, target = Path(directory) / "contracts", Path(directory) / "consumer"
    destination = "docs/backend/architecture/BOUNDARIES.md"

    def write_pack(version, body):
        (source / "contracts").mkdir(parents=True, exist_ok=True)
        (source / "contracts/BOUNDARIES.md").write_text(body)
        manifest = {
            "id": "wheel-contracts",
            "name": "wheel-contracts",
            "version": version,
            "govkit_min_version": "0.0.0",
            "extension_type": "skills",
            "contract_sets": [],
            "capability_pack": {
                "schema_version": 1,
                "provides": ["wheel-contracts"],
                "requires": [],
                "conflicts": [],
                "resources": [
                    {
                        "path": "contracts/BOUNDARIES.md",
                        "kind": "contract",
                        "install_to": destination,
                        "project_types": ["api"],
                    }
                ],
            },
        }
        (source / "manifest.yaml").write_text(yaml.safe_dump(manifest))

    def pack(action):
        done = subprocess.run(
            command + [action, "--target", str(target), "--source", str(source), "--json"],
            check=True,
            capture_output=True,
            text=True,
        )
        return {op["path"]: op["action"] for op in json.loads(done.stdout)["operations"]}

    (target / ".govkit").mkdir(parents=True)
    profile = parse_profile(
        {
            "schema_version": 1,
            "source": {"reference": "policy.md", "authority": "accepted"},
            "repository": {"id": "wheel-fixture", "project_type": "api"},
            "integrations": {"agent": "claude-code"},
            "capabilities": [{"id": "wheel-contracts"}],
            "policy": {"source": {"reference": "policy.md", "authority": "accepted"}},
        }
    )
    (target / ".govkit/profile.yaml").write_text(json.dumps(profile.document))
    write_pack("1.0.0", "# Boundaries\n")
    assert pack("preview")[destination] == "write"
    assert not (target / destination).exists()
    assert pack("apply")[destination] == "write"
    assert (target / destination).read_text() == "# Boundaries\n"
    (target / destination).write_text("# Boundaries\n\nOur own rule.\n")
    write_pack("1.1.0", "# Boundaries, revised\n")
    assert pack("apply")[destination] == "left"
    assert (target / destination).read_text() == "# Boundaries\n\nOur own rule.\n"
    verified = subprocess.run(
        command + ["verify", "--target", str(target), "--json"],
        check=True,
        capture_output=True,
        text=True,
    )
    report = json.loads(verified.stdout)
    assert report["ready"] and report["project_files"] == {destination: "left"}
# The architecture contracts beside a level install (#352, ADR 0048 and 0049):
# the profile's stack selects the stack documents, the level command reads its
# sources from the pack folder in the wheel and leaves every file the pack lock
# lists.
contracts = next(p for p in catalog if p.id == "architecture-contracts")
assert Path(contracts.root).is_relative_to(sys.prefix)
go_gin = load_overlay("go-gin")
assert Path(go_gin.root).is_relative_to(sys.prefix)
for agent in legacy_layouts():
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "consumer"
        (target / ".govkit").mkdir(parents=True)
        profile = parse_profile(
            {
                "schema_version": 1,
                "source": {"reference": "policy.md", "authority": "accepted"},
                "repository": {"id": "wheel-fixture", "project_type": "api", "stack": "go-gin"},
                "integrations": {"agent": agent},
                "capabilities": [{"id": "architecture-contracts"}],
                "policy": {"source": {"reference": "policy.md", "authority": "accepted"}},
            }
        )
        (target / ".govkit/profile.yaml").write_text(json.dumps(profile.document))
        subprocess.run(
            command + ["apply", "--target", str(target)], check=True, capture_output=True, text=True
        )
        lock = json.loads((target / ".govkit/pack-lock.json").read_text())
        listed_files = sorted(lock["project_files"])
        before = {name: (target / name).read_bytes() for name in listed_files}
        # The stack's own documents and boundary reference, with no header.
        stack_document = target / "docs/backend/architecture/TECH_STACK.md"
        assert stack_document.read_bytes() == (Path(go_gin.root) / "TECH_STACK.md").read_bytes()
        assert "governance/backend/go-arch-lint-reference.yml" in listed_files
        assert not (target / "governance/backend/importlinter-reference.toml").exists()
        level = subprocess.run(
            [sys.executable, "-I", "-m", "cli.govkit", "apply", "--agent", agent, "--level", "4"]
            + ["--type", "api", "--ci", "github", "--stack", "go-gin", "--target", str(target)],
            check=True,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        assert "(a project file of the pack lock)" in level.stdout
        assert {name: (target / name).read_bytes() for name in listed_files} == before
        assert "govkit:editable" not in stack_document.read_text()
        assert (target / "governance/approval_policy.yaml").is_file()
        verified = subprocess.run(
            command + ["verify", "--target", str(target), "--json"],
            check=True,
            capture_output=True,
            text=True,
        )
        report = json.loads(verified.stdout)
        assert report["ready"] and set(report["project_files"].values()) == {"current"}
        # An unreadable lock stops the level command before it writes.
        # (The skill context from the profile is checked below, without a marker.)
        (target / ".govkit/pack-lock.json").write_text("{")
        stack_document.unlink()
        stopped = subprocess.run(
            [sys.executable, "-I", "-m", "cli.govkit", "apply", "--agent", agent, "--level", "4"]
            + ["--type", "api", "--ci", "github", "--stack", "go-gin", "--target", str(target)],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        assert stopped.returncode == 1 and "cannot be read" in stopped.stderr, stopped
        assert not stack_document.exists()
# The skill context from the accepted profile (#352, ADR 0050): no marker, and
# calibration records its output while preserving the installed pack files.
with tempfile.TemporaryDirectory() as directory:
    target = Path(directory) / "consumer"
    (target / ".govkit").mkdir(parents=True)
    profile = parse_profile(
        {
            "schema_version": 1,
            "source": {"reference": "policy.md", "authority": "accepted"},
            "repository": {"id": "wheel-fixture", "project_type": "api", "stack": "go-gin"},
            "integrations": {"agent": "claude-code", "ci": "azure"},
            "capabilities": [{"id": "architecture-contracts"}, {"id": "gherkin-delivery"}],
            "policy": {"source": {"reference": "policy.md", "authority": "accepted"}},
        }
    )
    (target / ".govkit/profile.yaml").write_text(json.dumps(profile.document))
    subprocess.run(
        command + ["apply", "--target", str(target)], check=True, capture_output=True, text=True
    )
    before = {p.relative_to(target): p.read_bytes() for p in target.rglob("*") if p.is_file()}
    calibrated = subprocess.run(
        [sys.executable, "-I", "-m", "cli.govkit", "calibrate", "--target", str(target)],
        check=True,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
    )
    assert "from the accepted profile" in calibrated.stdout
    after = {p.relative_to(target): p.read_bytes() for p in target.rglob("*") if p.is_file()}
    context_path = Path(".govkit/skill_context.yaml")
    assert set(after) - set(before) == {context_path}
    history = Path(".govkit/installation.json")
    old_record = json.loads(before.pop(history))
    new_record = json.loads(after.pop(history))
    assert new_record["installation_id"] == old_record["installation_id"]
    assert new_record["lock_digest"] == old_record["lock_digest"]
    assert new_record["files"][context_path.as_posix()]["first_action"] == "create"
    assert {k: v for k, v in after.items() if k != context_path} == before
    context = yaml.safe_load(after[context_path])
    assert context["docs_area"] == "backend" and context["ci"] == "azure-pipelines"
    assert context["stack"]["id"] == "go-gin" and context["stack"]["language"] == "go"
    assert context["llm"] is False and context["authority"] == {"source": "none"}
    assert not (target / ".govkit/marker.json").exists()
    assert verify_lock(target).ready
print(
    f"Pack wheel smoke passed: {len(catalog)} packs, {installs} installs across {len(AGENT_LAYOUTS)} agents, {refusals} refusals for an unsupported agent, 2 profiles, portable references and independent checks"
)
