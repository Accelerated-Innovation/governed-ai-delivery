"""The spec-driven preset resolves choices before invoking the bundle installer."""

import json
import re
import sys

import pytest
import yaml

from cli.govkit import main


@pytest.fixture
def apply(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    def run(*args, answers=None, code=0, agent="codex", preset=True):
        argv = ["govkit", "apply", "--agent", agent]
        if preset:
            argv += ["--preset", "spec-driven"]
        monkeypatch.setattr(sys, "argv", [*argv, *args])
        monkeypatch.setattr(sys.stdin, "isatty", lambda: answers is not None)
        inputs = iter(answers or [])

        def answer(prompt):
            print(prompt)
            return next(inputs)

        monkeypatch.setattr("builtins.input", answer)
        try:
            main()
            status = 0
        except SystemExit as exc:
            status = exc.code
        out, err = capsys.readouterr()
        assert status == code, (out, err)
        assert list(inputs) == []
        return out + err

    return run


def installed(root):
    assert not (root / ".govkit/marker.json").exists()
    profile = yaml.safe_load((root / ".govkit/profile.yaml").read_bytes())
    lock = json.loads((root / ".govkit/pack-lock.json").read_bytes())
    assert profile == lock["profile"]
    repo = profile["repository"]
    return {
        "type": repo["project_type"],
        "ci": profile["integrations"]["ci"],
        **({"stack": repo["stack"]} if repo.get("stack") else {}),
    }


def approval(output):
    return ["--expected-digest", re.search(r"Preview digest: ([a-f0-9]{64})", output)[1]]


def test_empty_directory_has_no_silent_defaults(apply, tmp_path):
    out = apply("--detect")
    assert all(f"--{key}" in out for key in ("type", "stack", "ci"))
    assert "No files written" in out
    assert "No files written" in apply(answers=["api", "python-fastapi", "github", "n"])
    assert not list(tmp_path.iterdir())
    apply(answers=["1", "go-gin", "azure", "yes"])
    assert installed(tmp_path) == {"type": "api", "ci": "azure", "stack": "go-gin"}
    assert (tmp_path / "features").is_dir()
    assert (tmp_path / "governance/approval_policy.yaml").is_file()
    assert (tmp_path / "ci/azure").is_dir()
    assert not (tmp_path / ".agents/skills/govkit-setup").exists()


def test_detected_choices_are_reviewed_before_install(apply, tmp_path):
    (tmp_path / "requirements.txt").write_text("fastapi")
    ci = tmp_path / ".github/workflows/test.yml"
    ci.parent.mkdir(parents=True)
    ci.write_text("name: tests")
    out = apply("--detect")
    for item in ("api", "python-fastapi", "github"):
        assert f"{item} (detected)" in out
    assert "No files written" in apply(answers=[""])
    assert not (tmp_path / ".govkit").exists()
    assert "--type" in apply(code=2)
    assert not (tmp_path / ".govkit").exists()
    apply(answers=["y"])
    assert installed(tmp_path)["stack"] == "python-fastapi"
    assert ci.read_text() == "name: tests"


def test_ambiguous_signals_prompt_and_explicit_values_win(apply, tmp_path):
    (tmp_path / "requirements.txt").write_text("fastapi")
    (tmp_path / "dbt_project.yml").touch()
    (tmp_path / "azure-pipelines.yml").touch()
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / ".github/workflows/ci.yml").touch()
    apply(answers=["data", "azure", "y"])
    assert installed(tmp_path) == {"type": "data", "stack": "python-dbt", "ci": "azure"}


def test_multiple_stacks_and_language_only_require_a_choice(apply, tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]")
    out = apply("--type", "cli", "--ci", "github", "--detect")
    assert "--stack" in out and "(detected)" not in out
    (tmp_path / "requirements.txt").write_text("fastapi")
    (tmp_path / "package.json").write_text('{"dependencies":{"fastify":"*"}}')
    apply("--ci", "github", answers=["nodejs-fastify", "y"])
    assert installed(tmp_path)["stack"] == "nodejs-fastify"


@pytest.mark.parametrize(
    "deps, expected",
    [
        (["next", "react"], "ui-nextjs"),
        (["react", "vite"], "ui-react"),
        (["@angular/core"], "ui-angular"),
    ],
)
def test_ui_detection_skips_stack_prompt(apply, tmp_path, deps, expected):
    (tmp_path / "package.json").write_text(json.dumps({"dependencies": dict.fromkeys(deps, "*")}))
    apply("--ci", "github", answers=["y"])
    assert installed(tmp_path) == {"type": expected, "ci": "github"}


@pytest.mark.parametrize("agent", ["codex", "claude-code", "copilot"])
def test_explicit_preset_matches_existing_bundle_and_stays_scoped(apply, tmp_path, agent):
    args = ["--type", "api", "--stack", "go-gin", "--ci", "github"]
    roots = [tmp_path / "orders api", tmp_path / "legacy"]
    for root in roots:
        root.mkdir()
        (root / "requirements.txt").write_text("fastapi")
        (root / "azure-pipelines.yml").touch()
    options = [*args, "--target", str(roots[0])]
    preview = apply(*options, "--detect", agent=agent)
    assert "overrides detected" in preview
    apply(*options, code=2, agent=agent)
    apply(*options, *approval(preview), agent=agent)
    apply("--level", "4", *args, "--target", str(roots[1]), agent=agent, preset=False)
    assert not (tmp_path / ".govkit").exists()
    legacy = json.loads((roots[1] / ".govkit/marker.json").read_text())
    assert legacy["level"] == "4"
    assert (
        installed(roots[0])
        == legacy["options"]
        == {"type": "api", "stack": "go-gin", "ci": "github"}
    )
    assert {p.name for p in (roots[1] / "ci/github").iterdir()} <= {
        p.name for p in (roots[0] / "ci/github").iterdir()
    }
    assert "govkit migrate preview" in apply(*args, "--target", str(roots[1]), agent=agent, code=1)
    assert not (roots[1] / ".govkit/profile.yaml").exists()


@pytest.mark.parametrize(
    "args,code",
    [
        (["--level", "4"], 2),
        (["--type", "api", "--stack", "python-dbt"], 1),
        (["--type", "ui-nextjs", "--stack", "go-gin"], 1),
        (["--stack", "missing"], 1),
    ],
)
def test_incompatible_flags_fail_before_writes_even_in_preview(apply, tmp_path, args, code):
    for extra in ([], ["--detect"]):
        apply(*args, *extra, code=code)
    assert not list(tmp_path.iterdir())


def test_preset_does_not_mix_installers_or_migrate_flat_marker(apply, tmp_path):
    state = tmp_path / ".govkit"
    args = ["--type", "ui-react", "--ci", "github"]
    state.write_text('{"level":"4"}')
    apply(*args, "--detect", code=1)
    assert state.is_file()
    state.unlink()
    state.mkdir()
    (state / "profile.yaml").write_text("project-owned")
    assert "profile" in apply(*args, code=1)
    assert list(tmp_path.rglob("*")) == [state, state / "profile.yaml"]


def test_legacy_path_still_requires_target(apply, tmp_path):
    assert "--target" in apply("--level", "4", preset=False, code=2)
    assert not list(tmp_path.iterdir())


def test_cli_type_and_incompatible_detection(apply, tmp_path):
    (tmp_path / "dbt_project.yml").touch()
    apply("--type", "cli", "--ci", "github", answers=["python-dbt", "go-gin", "yes"])
    assert installed(tmp_path) == {"type": "cli", "stack": "go-gin", "ci": "github"}


def test_explicit_ui_install_reviews_conflicting_backend(apply, tmp_path):
    (tmp_path / "requirements.txt").write_text("fastapi")
    apply("--type", "ui-angular", "--ci", "azure", answers=["yes"])
    assert installed(tmp_path) == {"type": "ui-angular", "ci": "azure"}


def test_data_only_stack_resolves_one_type_without_an_extra_question(apply, tmp_path):
    output = apply("--stack", "python-dbt", "--ci", "github", answers=["yes"])
    assert "--type data (from --stack)" in output
    assert installed(tmp_path)["type"] == "data"


def test_cancelling_confirmation_leaves_edited_files_alone(apply, tmp_path):
    policy = tmp_path / "AGENTS.md"
    policy.write_text("Team policy.")
    out = apply("--type", "ui-nextjs", "--force", answers=["github", "no"])
    assert "--force" in out
    assert list(tmp_path.iterdir()) == [policy]
    assert policy.read_text() == "Team policy."


def test_install_and_reapply_leave_reviewed_evaluations_untouched(apply, tmp_path):
    from cli import paths, validate

    directory = tmp_path / "features/cancel-order"
    directory.mkdir(parents=True)
    original = (paths.GOVERNANCE_DIR / "fixtures/evaluation-v2/mixed.yaml").read_bytes()
    path = directory / "eval_criteria.yaml"
    path.write_bytes(original)
    for _ in range(2):
        apply("--type", "api", "--stack", "python-fastapi", "--ci", "github")
        assert path.read_bytes() == original
        assert validate.check_eval_criteria(directory)[0] == validate.CheckStatus.PASS


@pytest.mark.parametrize("target", ["empty", "brownfield", "flat-marker"])
def test_detect_is_offline_and_never_writes(apply, tmp_path, monkeypatch, target):
    def offline(*args, **kwargs):
        pytest.fail("Preset detection must never use the network")

    monkeypatch.setattr("socket.getaddrinfo", offline)
    monkeypatch.setattr("socket.socket.connect", offline)
    monkeypatch.setattr("socket.socket.connect_ex", offline)
    if target == "brownfield":
        (tmp_path / "requirements.txt").write_text("fastapi\n")
        workflows = tmp_path / ".github/workflows"
        workflows.mkdir(parents=True)
        (workflows / "baseline.yml").write_text("name: existing team workflow\n")
    if target == "flat-marker":
        (tmp_path / ".govkit").write_text('{"level":"4","authority":{"source":"pdg"}}')

    def snapshot():
        return {
            p: (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
            for p in [tmp_path, *tmp_path.rglob("*")]
        }

    before = snapshot()
    apply("--detect", code=1 if target == "flat-marker" else 0)
    assert snapshot() == before


def test_genai_public_preview_and_install(apply, tmp_path):
    flags = [
        "--preset",
        "genai",
        "--type",
        "api",
        "--stack",
        "python-fastapi",
        "--ci",
        "github",
        "--pdg",
        "--pdg-authority",
    ]
    out = apply(*flags, "--detect", preset=False)
    assert not list(tmp_path.iterdir())
    for name in (
        "llm-application",
        "delivery-assurance",
        "pdg-integration",
        "pdg-authority-gate.yml",
    ):
        assert name in out
    apply(*flags, preset=False)
    assert (tmp_path / ".govkit/packs").is_dir()
    assert not (tmp_path / ".govkit/marker.json").exists()


@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
@pytest.mark.parametrize("provider", ["github", "azure"])
@pytest.mark.parametrize(
    "flags", [(), ("--pdg",), ("--pdg-authority",), ("--pdg", "--pdg-authority")]
)
def test_reviewed_setup_matches_direct_install(tmp_path, apply, preset, provider, flags):
    from cli.pack_store import verified_lock_document
    from tests.preset_reference import _run

    direct, guided = [tmp_path / path / "orders" for path in ("direct", "guided")]
    args = [
        "--preset",
        preset,
        "--type",
        "api",
        "--stack",
        "python-fastapi",
        "--ci",
        provider,
        *flags,
    ]
    for target in (direct, guided):
        target.mkdir(parents=True)
        options = [*args, "--target", str(target)]
        if target == guided:
            assert _run(target, "setup", "--agent", "codex")[0] == 0
            preview = apply(*options, "--detect", preset=False)
            assert [p.name for p in (target / ".govkit").iterdir()] == ["installation.json"]
            options.extend(approval(preview))
        apply(*options, preset=False)
    lock = verified_lock_document(guided)
    assert lock == verified_lock_document(direct)
    assert ("llm-application" in lock["profile"]["policy"]["required_capabilities"]) == (
        preset == "genai"
    )
    assert sum(p["id"] == "pdg-integration" for p in lock["packs"]) == int(bool(flags))
    for name, flag in (
        ("baseline", "--pdg"),
        ("verification-run", "--pdg"),
        ("pdg-authority-gate", "--pdg-authority"),
    ):
        assert (guided / f"ci/{provider}/{name}.yml").is_file() == (flag in flags)
    assert (guided / ".govkit/skill_context.yaml").read_bytes() == (
        direct / ".govkit/skill_context.yaml"
    ).read_bytes()


@pytest.mark.parametrize(
    "first,second", [("--pdg", "--pdg-authority"), ("--pdg-authority", "--pdg")]
)
def test_additive_review_and_stale_approval(tmp_path, apply, first, second):
    args = ["--type", "api", "--stack", "python-fastapi", "--ci", "github"]
    apply(*args, first)
    history = tmp_path / ".govkit/installation.json"
    initial = json.loads(history.read_bytes())
    before = (tmp_path / ".govkit/pack-lock.json").read_bytes()
    approved = approval(apply(*args, second, "--detect"))
    apply(*args, second, code=2)
    path = tmp_path / "ci/github/quality-gate.yml"
    path.write_text("team policy")
    assert "exact reviewed" in apply(*args, second, *approved, code=1)
    assert (tmp_path / ".govkit/pack-lock.json").read_bytes() == before
    apply(*args, second, *approval(apply(*args, second, "--detect")))
    updated = json.loads(history.read_bytes())
    assert updated["installation_id"] == initial["installation_id"]
    assert updated["lock_digest"] != initial["lock_digest"]
    gate = updated["files"]["ci/github/quality-gate.yml"]
    assert gate["origin"] == "created" and gate["observed_edit"]
    assert gate["restoration"] == "preserve"
    assert path.read_text() == "team policy"
    review = (tmp_path / "GOVKIT_SETUP_REVIEW.md").read_text()
    assert "Reporting selected. Authority selected." in review
    assert "Files preserved for review" in review
    assert "No file changes needed" in apply(*args)
    doc = yaml.safe_load((tmp_path / ".govkit/profile.yaml").read_bytes())
    assert doc["authority"]["source"] == "pdg"
    assert doc["integrations"]["pdg"]["publishing"]
    assert (
        yaml.safe_load((tmp_path / ".govkit/skill_context.yaml").read_bytes())["authority"]
        == doc["authority"]
    )


def test_genai_rejects_data_and_flags_require_preset(tmp_path, apply):
    apply("--preset", "genai", "--type", "data", "--detect", preset=False, code=1)
    for flag in ("--pdg", "--pdg-authority", "--agent-architecture"):
        apply("--target", ".", "--level", "4", flag, preset=False, code=2)
    assert not list(tmp_path.iterdir())


def test_explicit_agent_architecture_and_reapply_preserve_readiness(apply, tmp_path):
    from cli.pack_store import verified_lock_document

    token = tmp_path / ".govkit/tokens/cancel.json"
    token.parent.mkdir(parents=True)
    token.write_text('{"decision":"blocked"}')
    args = ["--preset", "genai", "--type", "api", "--stack", "go-gin", "--ci", "github"]
    apply(*args, preset=False)
    initial = verified_lock_document(tmp_path)
    optional = "skill-oriented-agent-architecture"
    assert not any(p["id"] == optional for p in initial["packs"])
    change = [*args, "--agent-architecture"]
    preview = apply(*change, "--detect", preset=False)
    assert optional in preview
    apply(*change, preset=False, code=2)
    assert verified_lock_document(tmp_path) == initial
    apply(*change, *approval(preview), preset=False)
    apply(*args, preset=False)
    lock = verified_lock_document(tmp_path)
    for name in ("llm-application", optional):
        assert sum(p["id"] == name for p in lock["packs"]) == 1
    assert token.read_text() == '{"decision":"blocked"}'
    assert "govkit upgrade" in apply("--target", ".", "--level", "4", preset=False, code=1)


def test_reviewed_expansion_preserves_policy_and_never_downgrades(apply, tmp_path):
    from cli.pack_store import verified_lock_document

    args = ["--type", "api", "--stack", "python-fastapi", "--ci", "github"]
    apply(*args)
    prior = verified_lock_document(tmp_path)
    expand = ["--preset", "genai", *args]
    preview = apply(*expand, "--detect", preset=False)
    assert "Add capabilities:" in preview
    apply(*expand, *approval(preview), preset=False)
    expanded = verified_lock_document(tmp_path)
    assert expanded["profile"]["policy"] == prior["profile"]["policy"]
    assert any(p["id"] == "genai-operations" for p in expanded["packs"])
    apply(*args)
    assert verified_lock_document(tmp_path) == expanded
    assert yaml.safe_load((tmp_path / ".govkit/skill_context.yaml").read_bytes())["llm"]


def test_review_detects_new_framework_signals_before_install(tmp_path, apply):
    args = ["--type", "api", "--stack", "python-fastapi", "--ci", "github"]
    approved = approval(apply(*args, "--detect"))
    (tmp_path / "requirements.txt").write_text("fastapi")
    assert "exact reviewed" in apply(*args, *approved, code=1)
    assert not (tmp_path / ".govkit").exists()
