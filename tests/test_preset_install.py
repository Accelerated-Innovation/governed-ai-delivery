"""Consumer installs from the real bundled catalog, without the legacy installer."""

import hashlib
import json
from pathlib import Path

import pytest
import yaml

from cli import apply_preset, pack_store, preset_assets
from cli.extension_inventory import installed_extensions
from cli.headers import block_body_is_edited, extract_block_body, upsert_govkit_block
from cli.pack_loading import PackError, bundled_catalog
from cli.preset_install import apply_setup, preview_setup
from tests.preset_reference import expectations
from tests.release_differences import without_first_baseline

REFERENCE = expectations()


@pytest.fixture(scope="module")
def catalog():
    return bundled_catalog()


OPTIONS = dict(
    repository="orders",
    agent="claude-code",
    project_type="api",
    stack="python-fastapi",
    ci="github",
)


@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
def test_real_pack_install_is_complete_and_repeatable(tmp_path, catalog, preset):
    selection = apply_preset.preview_preset(preset, catalog=catalog, **OPTIONS)
    assert selection.resolution.ready, selection.resolution.decisions

    plan = preview_setup(tmp_path, selection)
    assert not list(tmp_path.iterdir())
    assert not plan.requires_review
    summary = json.loads(plan.to_json())
    assert summary["resolution"]["profile_digest"] == selection.profile.digest
    assert summary["operations"][-1]["path"] == ".govkit/pack-lock.json"
    apply_setup(plan)
    assert pack_store.verify_lock(tmp_path).ready
    lock = json.loads((tmp_path / ".govkit/pack-lock.json").read_bytes())
    assert {p["id"] for p in lock["packs"]} == selection.capabilities
    assert not (tmp_path / ".govkit/marker.json").exists()
    assert (tmp_path / "features").is_dir()
    assert all((tmp_path / path).is_file() for path in selection.gates | selection.rules)
    assert all(
        (tmp_path / ".claude/skills" / skill / "SKILL.md").is_file() for skill in selection.skills
    )
    repeat = preview_setup(tmp_path, selection)
    assert not repeat.pending
    apply_setup(repeat)


@pytest.mark.parametrize("case", REFERENCE)
def test_rendered_pack_assets_match_the_release(case, catalog):
    """Compare actual lock outputs with the independent release capture."""
    agent, project, level, ci, stack = case.split("|")
    selection = apply_preset.preview_preset(
        "genai" if level == "5" else "spec-driven",
        repository="demo",
        agent=agent,
        project_type=project,
        ci=ci,
        catalog=catalog,
        stack=None if stack == "-" else stack,
    )
    files, _, lock = pack_store._resources(selection.profile, selection.resolution)
    observed = REFERENCE[case]
    base = REFERENCE[case.replace("|5|", "|4|")]
    rules = {**base["rules"], **observed["rules"]}
    assert lock["asset_rendering"] == "preset-v1"
    assert {
        path for path in files if not path.startswith(".govkit/") and "/skills/" not in path
    } == set(rules)
    for name, digest in rules.items():
        content = files[name].replace(b"\r\n", b"\n")
        content = without_first_baseline(content)
        if b"`authority.source`" in content:
            # Only the verified profile lookup and refusal on invalid state may
            # differ from the released rule. Compare the rest byte for byte.
            assert b".govkit/profile.yaml" in content and b".govkit/marker.json" not in content
            assert b"Stop if `govkit pack verify --target .` fails." in content
            content = (
                content.replace(b".govkit/profile.yaml", b".govkit/marker.json")
                .replace(b"or the verified profile has no", b"or the file is missing or has no")
                .replace(b"Stop if `govkit pack verify --target .` fails. Read", b"Read")
                .replace(b"> Stop if `govkit pack verify --target .` fails.\n", b"")
            )
            if name == "AGENTS.md":
                assert block_body_is_edited(files[name].decode()) is False
                text = content.decode()
                content = upsert_govkit_block(text, extract_block_body(text)).encode()
        if name == "models/staging/AGENTS.md":
            # The release hashed the body before expanding {{pii_keywords}}.
            # The rendered bytes must match except for the corrected hash.
            assert block_body_is_edited(content.decode()) is False
            content = content.replace(
                b"3fb08e82dc4540811dfcfc8beefceeb616bcac8c8c5ccd6ceee94209a2d884a8",
                b"d233a95174fba857426a60498a19912178f032b2f8337bb971dacb819861cafe",
            )
        assert hashlib.sha256(content).hexdigest() == digest, name
    assert set(observed["skills"]) <= files.keys()
    assert (
        set(observed["files"])
        - {".govkit/marker.json", ".govkit/skill_context.yaml", "GOVKIT_SETUP_REVIEW.md"}
        <= lock["project_files"].keys()
    )
    assert {p for p in lock["project_files"] if p.startswith("ci/")} == set(base["gates"]) | set(
        observed["gates"]
    )
    starter = observed["starter"]
    prefix = "/features/" + starter["name"] + "/"
    assert {p.split(prefix)[1] for p in files if prefix in p} == set(starter["files"])


def _plan(root, catalog, preset="spec-driven", **kwargs):
    return preview_setup(
        root, apply_preset.preview_preset(preset, catalog=catalog, **{**OPTIONS, **kwargs})
    )


def _tree(root):
    return {
        p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
        for p in root.rglob("*")
    }


@pytest.mark.parametrize("agent", ["codex", "copilot", "claude-code"])
def test_edited_team_files_survive_and_owned_files_are_protected(tmp_path, catalog, agent):
    doc = tmp_path / "docs/backend/architecture/TECH_STACK.md"
    doc.parent.mkdir(parents=True)
    doc.write_text("team stack")
    guidance = tmp_path / "AGENTS.md"
    guidance.write_bytes(b"team\r\n\r\n\r\n")
    plan = _plan(tmp_path, catalog, "genai", agent=agent)
    apply_setup(plan)
    assert doc.read_text() == "team stack"
    assert guidance.read_bytes().startswith(b"team\r\n\r\n\r\n")
    if agent == "codex":
        guidance.write_bytes(guidance.read_bytes() + b"\nmore team guidance\n")
    for name in (
        ".govkit/skill_context.yaml",
        "governance/approval_policy.yaml",
        "ci/github/quality-gate.yml",
    ):
        path = tmp_path / name
        path.write_bytes(path.read_bytes() + b"\n# user edits\n")
    assert pack_store.verify_lock(tmp_path).ready
    before = _tree(tmp_path)
    again = _plan(tmp_path, catalog, "genai", agent=agent)
    apply_setup(again)
    after = _tree(tmp_path)
    receipt = ".govkit/installation.json"
    history = json.loads(after.pop(receipt))
    before.pop(receipt)
    assert after == before
    for path in (".govkit/skill_context.yaml", "ci/github/quality-gate.yml"):
        assert history["files"][path]["observed_edit"]
    native = next(p for p in tmp_path.rglob("SKILL.md") if ".govkit" not in p.parts)
    for path in [native, guidance] if agent == "codex" else [native]:
        content = path.read_bytes()
        if path == guidance:
            path.write_bytes(
                content.replace(
                    b"BEGIN GOVKIT GOVERNANCE -->", b"BEGIN GOVKIT GOVERNANCE -->\nedited", 1
                )
            )
        else:
            path.write_bytes(b"team edit")
        assert not pack_store.verify_lock(tmp_path).ready
        with pytest.raises(PackError, match="protected|Protected"):
            apply_setup(_plan(tmp_path, catalog, "genai", agent=agent))
        assert path.read_bytes() != content
        path.write_bytes(content)


@pytest.mark.parametrize("kind", ["api", "cli", "ui-angular"])
def test_verified_model_contracts_and_project_specific_starters(tmp_path, catalog, kind):
    plan = _plan(
        tmp_path,
        catalog,
        "genai",
        project_type=kind,
        stack=None if kind.startswith("ui") else "go-gin",
    )
    apply_setup(plan)
    inventory = installed_extensions(tmp_path)
    assert inventory.ready
    packs = {p.id: p for p in inventory.extensions}
    assert "skill-oriented-agent-architecture" not in packs
    assert not plan.packs.resolution.required_checks
    if kind.startswith("ui"):
        assert "llm-application" not in packs
        assert not list(tmp_path.rglob("starter_backend*"))
        return
    app = packs["llm-application"]
    assert app.status == "verified"
    assert {
        Path(f).name for cs in app.contract_sets for f in cs["paths"] if (tmp_path / f).is_file()
    } == {
        "LLM_GATEWAY_CONTRACT.md",
        "LLM_EVALUATION_CONTRACT.md",
        "LLM_OBSERVABILITY_CONTRACT.md",
        "MODEL_GUARDRAILS_CONTRACT.md",
    }
    context = yaml.safe_load((tmp_path / ".govkit/skill_context.yaml").read_bytes())
    assert next(e["root"] for e in context["extensions"] if e["id"] == app.id) == app.root
    assert not list(tmp_path.rglob("starter_ui*"))


@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
@pytest.mark.parametrize("ci", ["github", "azure"])
@pytest.mark.parametrize(
    "publishing,authority", [(False, False), (True, False), (False, True), (True, True)]
)
def test_inactive_pdg_templates_and_review(
    tmp_path, catalog, monkeypatch, preset, ci, publishing, authority
):
    def forbidden(*args, **kwargs):
        pytest.fail("Preset installation must remain offline and execute no checks or templates")

    monkeypatch.setattr("socket.getaddrinfo", forbidden)
    monkeypatch.setattr("socket.socket.connect", forbidden)
    monkeypatch.setattr("subprocess.run", forbidden)
    plan = _plan(tmp_path, catalog, preset, ci=ci, pdg=publishing, pdg_authority=authority)
    assert json.loads(plan.to_json())["profile"]["authority"]["source"] == (
        "pdg" if authority else "none"
    )
    apply_setup(plan)
    assert not (tmp_path / ".github/workflows").exists()
    assert not (tmp_path / "azure-pipelines.yml").exists()
    lock = json.loads((tmp_path / ".govkit/pack-lock.json").read_bytes())
    assert lock["execution"] == "not-run"
    assert [p["id"] for p in lock["packs"]].count("pdg-integration") == int(publishing or authority)
    review = (tmp_path / "GOVKIT_SETUP_REVIEW.md").read_text()
    assert ("GOVKIT_PDG_TOKEN" in review) == authority
    assert ("GOVKIT_GRAPH_REPOSITORY" in review) == (publishing or authority)
    assert ("baseline/*" in review) == publishing
    context = yaml.safe_load((tmp_path / ".govkit/skill_context.yaml").read_bytes())
    assert context["authority"]["source"] == ("pdg" if authority else "none")
    assert {
        p.relative_to(tmp_path).as_posix() for p in (tmp_path / "ci").rglob("*.yml")
    } == plan.selection.gates
    for name, enabled in [
        ("baseline.yml", publishing),
        ("verification-run.yml", publishing),
        ("pdg-authority-gate.yml", authority),
    ]:
        path = tmp_path / "ci" / ci / name
        assert path.exists() == enabled
        if enabled:
            assert f"govkit~={lock['govkit_version']}" in path.read_text()
            assert yaml.safe_load(path.read_text())
            if name == "pdg-authority-gate.yml":
                assert ".govkit/profile.yaml" in path.read_text()
                assert ".govkit/marker.json" not in path.read_text()
                for flag in ("--base-ref", "--repository", "--require-authority", "--enforce"):
                    assert flag in path.read_text()
    assert pack_store.verify_lock(tmp_path).ready
    assert not preview_setup(tmp_path, plan.selection).pending


def test_stale_sources_destinations_and_unsupported_renderers(tmp_path, catalog, monkeypatch):
    plan = _plan(tmp_path, catalog)
    original = preset_assets.contained_file
    changed = tmp_path / "changed"
    changed.write_bytes(b"changed")
    with monkeypatch.context() as patch:
        patch.setattr(
            preset_assets,
            "contained_file",
            lambda root, path: (
                changed if path.endswith("quality-gate.yml") else original(root, path)
            ),
        )
        with pytest.raises(PackError, match="Stale"):
            apply_setup(plan)
    assert list(tmp_path.iterdir()) == [changed]
    collision = tmp_path / "governance/approval_policy.yaml"
    collision.parent.mkdir()
    collision.write_text("user approval policy")
    before = _tree(tmp_path)
    with pytest.raises(PackError, match="Stale"):
        apply_setup(plan)
    assert _tree(tmp_path) == before
    apply_setup(_plan(tmp_path, catalog))
    assert collision.read_text() == "user approval policy"
    # Pinned payloads must verify even after the bundle is unavailable.
    monkeypatch.setattr(
        preset_assets, "_delivery_assets", lambda *args: pytest.fail("read live bundle")
    )
    assert pack_store.verify_lock(tmp_path).ready
    lock_path = tmp_path / ".govkit/pack-lock.json"
    lock = json.loads(lock_path.read_bytes())
    lock["asset_rendering"] = "unsupported"
    lock_path.write_text(json.dumps(lock))
    assert not pack_store.verify_lock(tmp_path).ready


@pytest.mark.parametrize("with_edit", [False, True])
def test_failure_rolls_back_only_our_writes(tmp_path, catalog, monkeypatch, with_edit):
    existing = tmp_path / "AGENTS.md"
    existing.write_text("user instructions\n")
    plan = _plan(tmp_path, catalog, agent="codex")
    original = pack_store.os.replace

    def injected(source, dest):
        if dest.name == "pack-lock.json":
            assert b"BEGIN GOVKIT" in existing.read_bytes()
            if with_edit:
                existing.write_text("intervening user edit")
            raise OSError("injected write failure")
        original(source, dest)

    monkeypatch.setattr(pack_store.os, "replace", injected)
    with pytest.raises(
        PackError, match="manual recovery" if with_edit else "injected write failure"
    ):
        apply_setup(plan)
    assert _tree(tmp_path) == {
        "AGENTS.md": b"intervening user edit" if with_edit else b"user instructions\n"
    }


def test_codex_scope_and_symlink_refusal(tmp_path, catalog):
    root = tmp_path / "service"
    (root / "src/orders/api").mkdir(parents=True)
    (root / "src/orders/services").mkdir()
    (root / "src/orders/ports").mkdir()
    (root / "src/orders/adapters").mkdir()
    (root / "src/orders/__init__.py").write_text("")
    (root / "src/orders/services/run.py").write_text("")
    (root / "src/orders/api/main.py").write_text("")
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "ci").symlink_to(outside, target_is_directory=True)
    before = _tree(root)
    with pytest.raises(PackError, match="symlink"):
        _plan(root, catalog, agent="codex")
    assert _tree(root) == before
    assert not list(outside.iterdir())
    (root / "ci").unlink()
    nested = "src/orders/services/AGENTS.md"
    (root / nested).write_bytes(b"service rules\r\n")
    plan = _plan(root, catalog, agent="codex")
    apply_setup(plan)
    assert (root / nested).read_bytes().startswith(b"service rules\r\n\n<!-- BEGIN GOVKIT")
    files = json.loads((root / ".govkit/installation.json").read_bytes())["files"]
    assert files[nested]["origin"] == "pre-existing"
    assert files[nested]["separator"] == "\n"
    assert files[nested]["restoration"] == "managed-block"
    assert files["AGENTS.md"]["origin"] == "created"
    assert files["AGENTS.md"]["separator"] == ""
    assert not (root / "services").exists()
    assert not preview_setup(root, plan.selection).pending


def test_unpinned_upgrade_cannot_drop_exact_match_and_old_lock_replays(tmp_path, catalog):
    from cli.profiles import parse_profile
    from cli.version import GOVKIT_VERSION

    baseline = apply_preset.preview_preset("genai", catalog=catalog, **OPTIONS).profile.document
    baseline["capabilities"] = [{"id": "llm-evaluation"}]
    baseline["policy"].pop("required_capabilities")
    baseline.pop("authority")
    baseline["integrations"].pop("pdg")
    source = tmp_path / ".govkit/profile.yaml"
    source.parent.mkdir()
    source.write_text(yaml.safe_dump(baseline))
    before = pack_store.preview_install(source, tmp_path, catalog, govkit_version=GOVKIT_VERSION)
    pack_store.apply_install(before)
    lock = pack_store.verified_lock_document(tmp_path)
    assert "asset_rendering" not in lock
    assert lock["required_checks"] == ["llm-exact-match"]
    selection = apply_preset.preview_preset(
        "genai", catalog=catalog, current=parse_profile(baseline), **OPTIONS
    )
    snapshot = _tree(tmp_path)
    with pytest.raises(PackError, match="llm-exact-match"):
        preview_setup(tmp_path, selection)
    assert _tree(tmp_path) == snapshot
    assert pack_store.verify_lock(tmp_path).ready


def test_explicit_evaluator_and_agent_architecture_are_retained_in_the_lock(tmp_path, catalog):
    from cli.profiles import parse_profile

    profile = apply_preset.preview_preset("genai", catalog=catalog, **OPTIONS).profile.document
    profile["policy"]["required_checks"] = [{"id": "llm-exact-match"}]
    plan = _plan(
        tmp_path, catalog, "genai", agent_architecture=True, current=parse_profile(profile)
    )
    apply_setup(plan)
    lock = pack_store.verified_lock_document(tmp_path)
    assert lock["checks"]["llm-exact-match"]["required"]
    assert {p["id"] for p in lock["packs"]} >= {
        "skill-oriented-agent-architecture",
        "llm-application",
    }
    assert lock["execution"] == "not-run"


def test_preexisting_profile_and_unsafe_metadata_are_not_overwritten(tmp_path, catalog):
    folder = tmp_path / ".govkit"
    folder.mkdir()
    profile = folder / "profile.yaml"
    profile.write_text("invalid profile")
    with pytest.raises(PackError, match="Protected"):
        apply_setup(_plan(tmp_path, catalog))
    assert _tree(tmp_path) == {".govkit": None, ".govkit/profile.yaml": b"invalid profile"}
    (folder / "marker.json").write_text('{"level":"4"}')
    with pytest.raises(PackError, match="migrate preview"):
        _plan(tmp_path, catalog)


@pytest.mark.parametrize(
    "name", ["resolution.json", "pack-lock.json", "packs/untracked/manifest.yaml"]
)
def test_partial_setup_stops_before_writing_or_adopting_files(tmp_path, catalog, name):
    path = tmp_path / ".govkit" / name
    path.parent.mkdir(parents=True)
    path.write_text("{}")
    before = _tree(tmp_path)
    with pytest.raises(PackError, match="Restore|Recover"):
        _plan(tmp_path, catalog)
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("original,separator", [(b"", ""), (b"team\r\n", "\n"), (b"team", "\n\n")])
def test_codex_history_can_reverse_the_exact_append(tmp_path, catalog, original, separator):
    from cli.installation import RECEIPT, read_receipt

    path = tmp_path / "AGENTS.md"
    path.write_bytes(original)
    path.chmod(0o644)
    apply_setup(_plan(tmp_path, catalog, agent="codex"))
    receipt = tmp_path / RECEIPT
    entry = read_receipt(receipt.read_bytes())["files"]["AGENTS.md"]
    assert entry["restoration"] == "managed-block"
    assert entry["origin"] == "pre-existing"
    assert entry["initial_digest"] == hashlib.sha256(original).hexdigest()
    assert entry["separator"] == separator
    assert entry["initial_mode"] == entry["installed_mode"]
    prefix = original + separator.encode()
    assert path.read_bytes().startswith(prefix + b"<!-- BEGIN GOVKIT")
    block = path.read_bytes()[len(prefix) :].rstrip(b"\n")
    assert entry["block_digest"] == hashlib.sha256(block).hexdigest()
    path.write_bytes(path.read_bytes() + b"later private team note\n")
    apply_setup(_plan(tmp_path, catalog, agent="codex"))
    updated = read_receipt(receipt.read_bytes())["files"]["AGENTS.md"]
    assert updated["separator"] == separator and updated["observed_edit"]
    assert updated["block_digest"] == entry["block_digest"]
    assert b"later private team note" not in receipt.read_bytes()


def test_bundled_template_origin_modes_and_observed_edits(tmp_path, catalog):
    from cli.installation import RECEIPT, read_receipt

    existing = "docs/backend/architecture/BOUNDARIES.md"
    generated = "docs/backend/architecture/TECH_STACK.md"
    ci = "ci/github/quality-gate.yml"
    path = tmp_path / existing
    path.parent.mkdir(parents=True)
    path.write_bytes(
        next(op.content for op in _plan(tmp_path, catalog).operations if op.path == existing)
    )
    plan = _plan(tmp_path, catalog)
    apply_setup(plan)
    receipt = tmp_path / RECEIPT
    record = read_receipt(receipt.read_bytes())
    assert record["component"] == "orders"
    assert record["profile_digest"] == plan.selection.profile.digest
    assert (
        record["lock_digest"]
        == hashlib.sha256((tmp_path / ".govkit/pack-lock.json").read_bytes()).hexdigest()
    )
    assert "docs" not in record["directories"] and "features" in record["directories"]
    assert ".govkit" in record["directories"]
    files = record["files"]
    assert files[existing]["origin"] == "pre-existing"
    assert files[existing]["restoration"] == "preserve"
    assert files[generated]["source"]["template"] == "architecture"
    assert files[ci]["source"]["template"] == "ci"
    schema = "governance/backend/schemas/eval_criteria.schema.json"
    assert files[schema]["source"]["template"] == "schema"
    assert files["governance/approval_policy.yaml"]["restoration"] == "preserve"
    before = receipt.read_bytes(), receipt.stat().st_mtime_ns
    apply_setup(_plan(tmp_path, catalog))
    assert before == (receipt.read_bytes(), receipt.stat().st_mtime_ns)
    file = tmp_path / generated
    original = file.read_bytes()
    file.write_bytes(b"team edits")
    (tmp_path / ci).chmod(0o644)
    apply_setup(_plan(tmp_path, catalog))
    file.write_bytes(original)
    apply_setup(_plan(tmp_path, catalog))
    for name in (ci, generated):
        entry = read_receipt(receipt.read_bytes())["files"][name]
        assert entry["observed_edit"] and entry["restoration"] == "preserve"


def test_preset_receipt_failure_restores_the_original_tree(tmp_path, catalog, monkeypatch):
    (tmp_path / "AGENTS.md").write_bytes(b"team\r\n")
    original = _tree(tmp_path)
    plan = _plan(tmp_path, catalog, agent="codex")
    replace = pack_store.os.replace

    def fail(source, destination):
        if destination.name == "installation.json":
            raise OSError("receipt publication failed")
        replace(source, destination)

    monkeypatch.setattr(pack_store.os, "replace", fail)
    with pytest.raises(PackError, match="receipt publication failed"):
        apply_setup(plan)
    assert _tree(tmp_path) == original


def test_existing_install_without_history_does_not_gain_retroactive_ownership(tmp_path, catalog):
    from cli.installation import RECEIPT, read_receipt

    apply_setup(_plan(tmp_path, catalog, agent="codex"))
    receipt = tmp_path / RECEIPT
    receipt.unlink()  # Simulate a 0.27.0 installation without creation evidence.
    apply_setup(_plan(tmp_path, catalog, agent="codex"))
    record = read_receipt(receipt.read_bytes())
    assert record["directories"] == []
    assert record["files"]["AGENTS.md"]["separator"] is None
    for name in ("ci/github/quality-gate.yml", "docs/backend/architecture/TECH_STACK.md"):
        entry = record["files"][name]
        assert entry["origin"] == "pre-existing"
        assert entry["restoration"] == "preserve"


def test_retained_schema_only_accepts_template_evidence(tmp_path, catalog):
    from cli.installation import RECEIPT
    from cli.schema_validation import DocumentError, validate_document

    apply_setup(_plan(tmp_path, catalog))
    active = json.loads((tmp_path / RECEIPT).read_bytes())
    name = "docs/backend/architecture/TECH_STACK.md"
    file = active["files"][name]
    entry = {
        k: file[k]
        for k in ("source", "origin", "observed_edit", "installed_digest", "installed_mode")
    }
    retained = {
        "kind": "retained-templates",
        "schema_version": 1,
        "installation_id": active["installation_id"],
        "component": active["component"],
        "directories": ["docs"],
        "files": {name: entry},
        "checksum": "0" * 64,
    }
    validate_document(retained, "retained-templates")
    for key, value in (
        ("origin", "pre-existing"),
        ("observed_edit", True),
        ("source", {**entry["source"], "template": None}),
        ("content", "private text"),
    ):
        invalid = {**retained, "files": {name: {**entry, key: value}}}
        with pytest.raises(DocumentError):
            validate_document(invalid, "retained-templates")
