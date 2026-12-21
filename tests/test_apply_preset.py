"""The spec-driven preset resolves choices before invoking the bundle installer."""

import json
import sys

import pytest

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


def marker(root):
    return json.loads((root / ".govkit/marker.json").read_text())


def test_empty_directory_has_no_silent_defaults(apply, tmp_path):
    out = apply("--detect")
    assert all(f"--{key}" in out for key in ("type", "stack", "ci"))
    assert "No files written" in out
    assert "No files written" in apply(answers=["api", "python-fastapi", "github", "n"])
    assert not list(tmp_path.iterdir())
    apply(answers=["1", "go-gin", "azure", "yes"])
    data = marker(tmp_path)
    assert data["level"] == "4"
    assert data["options"] == {"type": "api", "ci": "azure", "stack": "go-gin"}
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
    assert marker(tmp_path)["assumptions"][0]["source"] == "detected"
    assert ci.read_text() == "name: tests"


def test_ambiguous_signals_prompt_and_explicit_values_win(apply, tmp_path):
    (tmp_path / "requirements.txt").write_text("fastapi")
    (tmp_path / "dbt_project.yml").touch()
    (tmp_path / "azure-pipelines.yml").touch()
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / ".github/workflows/ci.yml").touch()
    apply(answers=["data", "azure", "y"])
    assert marker(tmp_path)["options"] == {"type": "data", "stack": "python-dbt", "ci": "azure"}


def test_multiple_stacks_and_language_only_require_a_choice(apply, tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]")
    out = apply("--type", "cli", "--ci", "github", "--detect")
    assert "--stack" in out and "(detected)" not in out
    (tmp_path / "requirements.txt").write_text("fastapi")
    (tmp_path / "package.json").write_text('{"dependencies":{"fastify":"*"}}')
    apply("--ci", "github", answers=["nodejs-fastify", "y"])
    assert marker(tmp_path)["stack"]["id"] == "nodejs-fastify"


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
    assert marker(tmp_path)["options"] == {"type": expected, "ci": "github"}


@pytest.mark.parametrize("agent", ["codex", "claude-code", "copilot"])
def test_explicit_preset_matches_existing_bundle_and_stays_scoped(apply, tmp_path, agent):
    args = ["--type", "api", "--stack", "go-gin", "--ci", "github"]
    roots = [tmp_path / "orders api", tmp_path / "legacy"]
    for root in roots:
        root.mkdir()
        (root / "requirements.txt").write_text("fastapi")
        (root / "azure-pipelines.yml").touch()
    apply(*args, "--target", str(roots[0]), agent=agent)
    apply("--level", "4", *args, "--target", str(roots[1]), agent=agent, preset=False)
    assert not (tmp_path / ".govkit").exists()
    assert (
        marker(roots[0])["options"]
        == marker(roots[1])["options"]
        == {"type": "api", "stack": "go-gin", "ci": "github"}
    )
    assert {p.relative_to(roots[0]) for p in roots[0].rglob("*")} == {
        p.relative_to(roots[1]) for p in roots[1].rglob("*")
    }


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
    assert marker(tmp_path)["options"] == {"type": "cli", "stack": "go-gin", "ci": "github"}


def test_explicit_ui_install_skips_prompts_and_ignores_backend(apply, tmp_path):
    (tmp_path / "requirements.txt").write_text("fastapi")
    apply("--type", "ui-angular", "--ci", "azure", answers=[])
    assert marker(tmp_path)["options"] == {"type": "ui-angular", "ci": "azure"}


def test_data_only_stack_resolves_one_type_without_an_extra_question(apply, tmp_path):
    output = apply("--stack", "python-dbt", "--ci", "github", answers=["yes"])
    assert "--type data (from --stack)" in output
    assert marker(tmp_path)["options"]["type"] == "data"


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


@pytest.mark.parametrize("flags", [("--preset", "genai"), ("--pdg",), ("--pdg-authority",)])
def test_new_inputs_stay_out_of_the_public_install_until_cutover(apply, tmp_path, flags):
    apply("--type", "ui-react", "--ci", "github", *flags, preset=flags[0] != "--preset", code=2)
    assert not list(tmp_path.iterdir())
