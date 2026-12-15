"""The verification-run templates post a build's results to the graph (L09b).

Each template's own build and post scripts are run in a real repository, with
the provider's variables set as the provider sets them. No test reaches a
graph: the post step is run where there is nothing to send, and where no run
was built.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from cli import paths, pdg_signin, verification_push
from cli.schema_validation import validate_document
from tests.test_verification_run import _commit, _git, _results
from tests.test_verification_run import repo as plain_repo  # noqa: F401

#: The baseline the build reads from Git: no setting names it (B5, #312).
BASELINE = "baseline/2026-12-01"


@pytest.fixture
def repo(plain_repo):  # noqa: F811
    _git(plain_repo, "tag", BASELINE)
    return plain_repo


PROVIDERS = ["github", "azure"]
BUILD, POST = "Build the verification run", "Post the verification run"
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the templates run bash")


def _path(provider) -> Path:
    return paths.REPO_ROOT / "ci" / provider / "verification-run.yml"


def _document(provider) -> dict:
    return yaml.safe_load(_path(provider).read_text(encoding="utf-8"))


def _steps(provider):
    document = _document(provider)
    if provider == "github":
        return document["jobs"]["verification-run"]["steps"]
    return document["stages"][0]["jobs"][0]["steps"]


def _named(provider, name):
    key = "name" if provider == "github" else "displayName"
    return next(step for step in _steps(provider) if step.get(key) == name)


def _script(step):
    return step.get("run") or step.get("bash") or step.get("script") or ""


def _run(provider, name, target, scratch, **variables):
    environment = {
        **{k: v for k, v in os.environ.items() if not k.startswith("GOVKIT_")},
        "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}",
        "OUTPUT_DIRECTORY": str(scratch),
        "GITHUB_STEP_SUMMARY": str(scratch / "summary.md"),
        "GOVKIT_GRAPH_REPOSITORY": "acme/invoices",
        "RUN_REFERENCE": f"{provider}:1234567890-1",
        "RUN_ADDRESS": "https://ci.example.invalid/acme/_build/results?buildId=1234567890",
        **variables,
    }
    return subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", _script(_named(provider, name))],
        cwd=target, env=environment, capture_output=True, text=True,
    )  # fmt: skip


@pytest.fixture
def scratch(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("runner")


@pytest.mark.parametrize("provider", PROVIDERS)
def test_the_template_ships_for_both_providers_and_is_listed(provider):
    assert _path(provider).is_file()
    readme = (paths.REPO_ROOT / "ci" / "README.md").read_text(encoding="utf-8")
    assert "verification-run.yml" in readme


def test_it_runs_on_the_default_branch_only():
    github = _document("github")
    # PyYAML reads the key `on` as the boolean true.
    assert github[True] == {"push": {"branches": ["main"]}}
    azure = _document("azure")
    assert azure["trigger"] == {"branches": {"include": ["main"]}}
    assert azure["pr"] == "none"


def test_it_is_skipped_until_the_repository_is_named():
    job = _document("github")["jobs"]["verification-run"]
    assert "vars.GOVKIT_GRAPH_REPOSITORY != ''" in job["if"]
    stage = _document("azure")["stages"][0]
    assert "ne(variables['GOVKIT_GRAPH_REPOSITORY'], '')" in stage["condition"]


@pytest.mark.parametrize("provider", PROVIDERS)
def test_no_setting_names_the_baseline_or_its_digest_contract(provider):
    """Both were places where the baseline and the build could part (#312)."""
    text = _path(provider).read_text(encoding="utf-8")
    assert "GOVKIT_BASELINE_TAG" not in text
    assert "GOVKIT_BASELINE_DIGEST_CONTRACT" not in text
    build = _script(_named(provider, BUILD))
    assert "--baseline" not in build and "--digest-contract" not in build


def test_a_build_that_is_not_a_push_to_the_default_branch_is_skipped():
    # Azure Repos starts a pull request build through a branch policy, whatever
    # `pr:` says, so the stage itself has to refuse it.
    condition = _document("azure")["stages"][0]["condition"]
    assert condition.startswith("and(")
    assert "eq(variables['Build.SourceBranch'], 'refs/heads/main')" in condition
    assert "in(variables['Build.Reason'], 'IndividualCI', 'BatchedCI')" in condition
    # GitHub knows the default branch, so a `main` that is not it posts nothing.
    job = _document("github")["jobs"]["verification-run"]
    assert (
        "github.ref == format('refs/heads/{0}', github.event.repository.default_branch)"
        in (job["if"])
    )


@pytest.mark.parametrize("provider", PROVIDERS)
def test_the_setup_says_to_name_the_default_branch(provider):
    header = _path(provider).read_text(encoding="utf-8").split("\nname:")[0].split("\ntrigger:")[0]
    assert "default branch is not `main`" in header
    guide = (paths.REPO_ROOT / "docs" / "VERIFICATION_RUN.md").read_text(encoding="utf-8")
    assert "default branch is not `main`" in guide


@pytest.mark.parametrize("provider", PROVIDERS)
def test_the_clone_holds_the_tags_and_keeps_no_credential(provider):
    checkout = _steps(provider)[0]
    if provider == "github":
        settings = checkout["with"]
        assert (settings["fetch-depth"], settings["fetch-tags"]) == (0, True)
        assert settings["persist-credentials"] is False
        # `id-token` lets the job ask for its own identity token and nothing else.
        assert _document("github")["permissions"] == {"contents": "read", "id-token": "write"}
    else:
        assert (checkout["fetchDepth"], checkout["fetchTags"]) == (0, True)
        assert checkout["persistCredentials"] is False


SIGN_IN = [
    pdg_signin.SERVICE.client_id,
    pdg_signin.SERVICE.client_secret,
    pdg_signin.TOKEN_URL_ENV,
    pdg_signin.SCOPE_ENV,
]


@pytest.mark.parametrize("provider", PROVIDERS)
def test_only_the_post_step_receives_the_client_credentials(provider):
    text = _path(provider).read_text(encoding="utf-8")
    body = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    post = _named(provider, POST)
    others = [step for step in _steps(provider) if step != post]
    assert len(others) == len(_steps(provider)) - 1
    for name in [verification_push.URL_ENV, *SIGN_IN]:
        assert name in post["env"], name
        assert name not in json.dumps(others), name
    # The read-only credential of the authority gate is not used here.
    assert "GOVKIT_PDG_TOKEN:" not in body and "GOVKIT_PDG_CLIENT" not in body


@pytest.mark.parametrize("provider", PROVIDERS)
def test_no_stored_token_is_taken(provider):
    """A stored token is dead by the next build (B2, #308). The job signs in,
    or holds its own identity token for the length of one step."""
    for step in _steps(provider):
        assert verification_push.TOKEN_ENV not in (step.get("env") or {})
    text = _path(provider).read_text(encoding="utf-8")
    assert f"secrets.{verification_push.TOKEN_ENV}" not in text
    assert f"$({verification_push.TOKEN_ENV})" not in text


@pytest.mark.parametrize("provider", PROVIDERS)
def test_the_setup_names_every_sign_in_setting(provider):
    text = _path(provider).read_text(encoding="utf-8")
    comments = "\n".join(line for line in text.splitlines() if line.lstrip().startswith("#"))
    for name in SIGN_IN:
        assert name in comments, name


@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_setting_azure_left_unexpanded_is_read_as_not_set(provider, repo, scratch):  # noqa: F811
    """Azure passes `$(NAME)` for a variable that is not defined. Sent as a
    client identifier it would be a refused sign-in, and as an address a
    request to nowhere. Both templates run the same script."""
    _results(repo)
    assert _run(provider, BUILD, repo, scratch).returncode == 0
    unexpanded = {name: f"$({name})" for name in [verification_push.URL_ENV, *SIGN_IN]}
    posted = _run(provider, POST, repo, scratch, **unexpanded)
    assert posted.returncode == 2
    assert verification_push.URL_ENV in posted.stderr


@pytest.mark.parametrize("provider", PROVIDERS)
def test_the_post_step_hands_govkit_only_the_settings_that_are_set(provider, tmp_path):
    """Run with a stand-in `govkit` that prints the settings it was given."""
    stand_in = tmp_path / "bin" / "govkit"
    stand_in.parent.mkdir()
    stand_in.write_text(
        "#!/bin/sh\n[ \"$1\" = baseline ] && exit 0\nenv | grep '^GOVKIT_PDG_' | sort\n",
        encoding="utf-8",
    )
    stand_in.chmod(0o755)
    (tmp_path / "verification-run.json").write_text("{}", encoding="utf-8")
    posted = _run(
        provider, POST, tmp_path, tmp_path,
        **{
            "PATH": f"{stand_in.parent}{os.pathsep}{os.environ['PATH']}",
            verification_push.URL_ENV: "https://graph.example.invalid",
            pdg_signin.SERVICE.client_id: "pipeline",
            pdg_signin.SERVICE.client_secret: "$(a-secret-may-start-like-this",
            pdg_signin.TOKEN_URL_ENV: f"$({pdg_signin.TOKEN_URL_ENV})",
            pdg_signin.SCOPE_ENV: "",
        },
    )  # fmt: skip
    assert posted.returncode == 0, posted.stderr
    assert posted.stdout.splitlines() == [
        "GOVKIT_PDG_SERVICE_CLIENT_ID=pipeline",
        "GOVKIT_PDG_SERVICE_CLIENT_SECRET=$(a-secret-may-start-like-this",
        "GOVKIT_PDG_URL=https://graph.example.invalid",
    ]


@pytest.mark.parametrize("provider", PROVIDERS)
def test_the_steps_run_in_order_even_after_failing_tests(provider):
    steps = _steps(provider)
    scripts = [_script(step) for step in steps]
    order = [
        next(i for i, text in enumerate(scripts) if marker in text)
        for marker in (
            "Not configured",
            "govkit evidence --record --target .",
            "govkit verification-run build",
            "govkit baseline indexed",
        )
    ]
    assert order == sorted(order)
    # The run is posted only after the graph is asked about the baseline.
    post = _script(_named(provider, POST))
    assert post.index("govkit baseline indexed") < post.rindex("govkit verification-run push")
    condition = "if" if provider == "github" else "condition"
    assert all(steps[i].get(condition) for i in order[1:])


def test_the_two_templates_run_the_same_scripts():
    def commands(provider, name):
        lines = _script(_named(provider, name)).splitlines()
        # The summary and the notice are each provider's own.
        own = ("GITHUB_STEP_SUMMARY", "::notice", "::error", "::warning", "##vso", "summary")
        return [line.strip() for line in lines if not any(mark in line for mark in own)]

    assert commands("github", BUILD) == commands("azure", BUILD)
    assert commands("github", POST) == commands("azure", POST)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_the_build_step_writes_a_run_and_its_account(provider, repo, scratch):  # noqa: F811
    _results(repo)
    result = _run(provider, BUILD, repo, scratch)
    assert result.returncode == 0, result.stdout + result.stderr
    document = json.loads((scratch / "verification-run.json").read_text(encoding="utf-8"))
    validate_document(document, "verification-run")
    request = document["request"]
    assert len(request["results"]) == 5
    assert request["run_reference"] == f"{provider}:1234567890-1"
    assert request["baseline_tag"] == BASELINE and request["repository"] == "acme/invoices"
    assert "5 result(s) to send" in result.stdout
    summary = "summary.md" if provider == "github" else "verification-run.md"
    assert "3 left out: no-result" in (scratch / summary).read_text(encoding="utf-8")


@pytest.mark.parametrize("provider", PROVIDERS)
def test_nothing_to_send_passes_with_a_notice_and_posts_nothing(provider, repo, scratch):  # noqa: F811
    # No result files: the placeholder test step has not been replaced.
    built = _run(provider, BUILD, repo, scratch)
    assert built.returncode == 0, built.stdout + built.stderr
    assert "Nothing can be sent to the graph." in built.stdout
    # Run with no address and no token: nothing is sent, so none is needed.
    posted = _run(provider, POST, repo, scratch)
    assert posted.returncode == 0, posted.stdout + posted.stderr
    assert "Nothing was sent to the graph." in posted.stdout


@pytest.mark.parametrize("provider", PROVIDERS)
def test_drift_fails_the_build_step_and_posts_nothing(provider, repo, scratch):  # noqa: F811
    # Another feature is unchanged and has results, so a request is built; the
    # job must still stop before the post (#306).
    other = repo / "features" / "08_refunds"
    other.mkdir()
    (other / "acceptance.feature").write_text(
        "Feature: Refunds\n\n  Scenario: One\n    Given x\n", encoding="utf-8"
    )
    _commit(repo)
    _results(repo)
    built = _run(provider, BUILD, repo, scratch)
    assert built.returncode == 3, built.stdout + built.stderr
    assert "1 feature(s) changed since the baseline" in built.stdout
    assert "08_refunds: 1 added" in built.stdout
    assert "Nothing is posted until a person tags a new baseline" in built.stdout
    assert not (scratch / "verification-run.json").exists()
    set_aside = json.loads((scratch / "verification-run.not-posted.json").read_text())
    assert set_aside["request"]["results"] and set_aside["drift"]
    posted = _run(provider, POST, repo, scratch)
    assert posted.returncode == 1 and "No verification run was built" in posted.stdout


@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_wrong_setting_fails_the_build_step_and_then_the_post_step(provider, repo, scratch):  # noqa: F811
    _results(repo)
    built = _run(provider, BUILD, repo, scratch, GOVKIT_GRAPH_REPOSITORY="invoices")
    assert built.returncode == 2
    assert "owner/name" in built.stdout
    assert not (scratch / "verification-run.json").exists()
    posted = _run(provider, POST, repo, scratch)
    assert posted.returncode == 1 and "No verification run was built" in posted.stdout


@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_run_with_results_is_not_posted_without_its_settings(provider, repo, scratch):  # noqa: F811
    _results(repo)
    assert _run(provider, BUILD, repo, scratch).returncode == 0
    posted = _run(provider, POST, repo, scratch)
    assert posted.returncode == 2
    assert verification_push.TOKEN_ENV in posted.stderr


def test_the_azure_run_address_holds_no_project_name():
    # A project name may hold a space, which the graph refuses in an address.
    address = _named("azure", BUILD)["env"]["RUN_ADDRESS"]
    assert "System.TeamProjectId" in address and "System.TeamProject)" not in address


# --- the baseline is read from Git, and the graph is asked about it (B5) -------


@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_repository_with_no_baseline_tag_fails_the_build_step(provider, plain_repo, scratch):  # noqa: F811
    _results(plain_repo)
    built = _run(provider, BUILD, plain_repo, scratch)
    assert built.returncode == 2
    assert "no baseline/* tag" in built.stdout
    assert not (scratch / "verification-run.json").exists()


def _stand_ins(tmp_path, indexed=0, push=0) -> dict:
    """A `govkit` that records its calls and exits as told, and a `curl` that
    answers as GitHub does for a job's identity token."""
    directory = tmp_path / "bin"
    directory.mkdir()
    log = tmp_path / "calls.log"
    (directory / "govkit").write_text(
        "#!/bin/sh\n"
        f'echo "govkit $*" >> "{log}"\n'
        f"env | grep '^GOVKIT_PDG_' | sort >> \"{log}\"\n"
        f'[ "$1" = baseline ] && exit {indexed}\n'
        f"exit {push}\n",
        encoding="utf-8",
    )
    (directory / "curl").write_text(
        f'#!/bin/sh\necho "curl $*" >> "{log}"\necho \'{{"value": "job-identity-token"}}\'\n',
        encoding="utf-8",
    )
    for name in ("govkit", "curl"):
        (directory / name).chmod(0o755)
    (tmp_path / "verification-run.json").write_text("{}", encoding="utf-8")
    return {
        "PATH": f"{directory}{os.pathsep}{os.environ['PATH']}",
        verification_push.URL_ENV: "https://graph.example.invalid",
        pdg_signin.SERVICE.client_id: "pipeline",
        pdg_signin.SERVICE.client_secret: "a-secret",
    }


def _calls(tmp_path) -> list[str]:
    log = tmp_path / "calls.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


@pytest.mark.parametrize("provider", PROVIDERS)
def test_the_graph_is_asked_about_the_baseline_before_the_run_is_posted(provider, tmp_path):
    posted = _run(provider, POST, tmp_path, tmp_path, **_stand_ins(tmp_path))
    assert posted.returncode == 0, posted.stderr
    commands = [line for line in _calls(tmp_path) if line.startswith("govkit ")]
    assert commands == [
        "govkit baseline indexed --target . --repository acme/invoices",
        f"govkit verification-run push --run {tmp_path / 'verification-run.json'}",
    ]


@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_baseline_the_graph_does_not_hold_fails_the_job_and_posts_nothing(provider, tmp_path):
    posted = _run(provider, POST, tmp_path, tmp_path, **_stand_ins(tmp_path, indexed=1))
    assert posted.returncode == 1
    assert not any("verification-run push" in line for line in _calls(tmp_path))


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("silent", [{"indexed": 3}, {"push": 3}])
def test_no_answer_from_the_graph_passes_with_a_warning(provider, tmp_path, silent):
    """D17: the graph being away stops no build. A refusal still fails it."""
    posted = _run(provider, POST, tmp_path, tmp_path, **_stand_ins(tmp_path, **silent))
    assert posted.returncode == 0, posted.stdout + posted.stderr
    # A push that got no answer may still have been recorded: do not say it was not.
    assert "may not have been recorded" in posted.stdout
    assert "nothing was sent" not in posted.stdout
    mark = "::warning" if provider == "github" else "type=warning"
    assert mark in posted.stdout


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("status", [1, 2])
def test_a_refusal_or_a_wrong_setting_still_fails_the_post_step(provider, tmp_path, status):
    posted = _run(provider, POST, tmp_path, tmp_path, **_stand_ins(tmp_path, push=status))
    assert posted.returncode == status


@pytest.mark.parametrize("provider", PROVIDERS)
def test_nothing_to_send_asks_the_graph_nothing(provider, tmp_path):
    settings = _stand_ins(tmp_path)
    (tmp_path / "verification-run.nothing-to-send").write_text("", encoding="utf-8")
    posted = _run(provider, POST, tmp_path, tmp_path, **settings)
    assert posted.returncode == 0
    commands = [line for line in _calls(tmp_path) if line.startswith(("govkit ", "curl "))]
    assert commands == [f"govkit verification-run push --run {tmp_path / 'verification-run.json'}"]


JOB_TOKEN = {
    "GOVKIT_PDG_AUDIENCE": "https://graph.example.invalid",
    "ACTIONS_ID_TOKEN_REQUEST_URL": "https://token.actions.example.invalid/id?api-version=2",
    "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "request-token",
}


@pytest.mark.parametrize("provider", PROVIDERS)
def test_with_an_audience_the_jobs_own_identity_token_is_the_credential(provider, tmp_path):
    posted = _run(provider, POST, tmp_path, tmp_path, **_stand_ins(tmp_path), **JOB_TOKEN)
    assert posted.returncode == 0, posted.stderr
    calls = _calls(tmp_path)
    (asked,) = [line for line in calls if line.startswith("curl ")]
    assert "audience=https://graph.example.invalid" in asked
    assert JOB_TOKEN["ACTIONS_ID_TOKEN_REQUEST_URL"] in asked
    settings = [line for line in calls if line.startswith("GOVKIT_PDG_")]
    assert "GOVKIT_PDG_SERVICE_TOKEN=job-identity-token" in settings
    # A token and client credentials together are refused, so only one is handed on.
    assert not any("CLIENT" in line for line in settings)
    # The token is masked in the log before anything else can print it.
    assert "::add-mask::job-identity-token" in posted.stdout


@pytest.mark.parametrize("provider", PROVIDERS)
def test_without_an_audience_the_job_signs_in_with_its_client(provider, tmp_path):
    unset = {**JOB_TOKEN, "GOVKIT_PDG_AUDIENCE": "$(GOVKIT_PDG_AUDIENCE)"}
    posted = _run(provider, POST, tmp_path, tmp_path, **_stand_ins(tmp_path), **unset)
    assert posted.returncode == 0, posted.stderr
    calls = _calls(tmp_path)
    assert not any(line.startswith("curl ") for line in calls)
    assert "GOVKIT_PDG_SERVICE_CLIENT_ID=pipeline" in calls
    assert not any(line.startswith("GOVKIT_PDG_SERVICE_TOKEN") for line in calls)


def test_only_github_maps_the_audience():
    """The graph takes a pipeline's own identity token from GitHub Actions only."""
    assert "GOVKIT_PDG_AUDIENCE" in _named("github", POST)["env"]
    assert "GOVKIT_PDG_AUDIENCE" not in _named("azure", POST)["env"]
    assert "GitHub Actions" in _path("azure").read_text(encoding="utf-8")
