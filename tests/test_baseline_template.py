"""The baseline templates ask the graph to index a pushed baseline tag (B5, #312).

Each template's own publish script is run with stand-ins for `govkit` and
`curl`. No test reaches a graph, a Git host or a provider's token endpoint,
and neither template has run on its provider.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from cli import paths, pdg_signin, verification_push

PROVIDERS = ["github", "azure"]
PUBLISH = "Publish the baseline"
TAG = "baseline/2026-12-01"
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the templates run bash")


def _path(provider) -> Path:
    return paths.REPO_ROOT / "ci" / provider / "baseline.yml"


def _document(provider) -> dict:
    return yaml.safe_load(_path(provider).read_text(encoding="utf-8"))


def _steps(provider):
    document = _document(provider)
    if provider == "github":
        return document["jobs"]["baseline"]["steps"]
    return document["stages"][0]["jobs"][0]["steps"]


def _publish(provider):
    key = "name" if provider == "github" else "displayName"
    return next(step for step in _steps(provider) if step.get(key) == PUBLISH)


def _script(step):
    return step.get("run") or step.get("bash") or step.get("script") or ""


def _stand_ins(tmp_path, status=0) -> dict:
    directory = tmp_path / "bin"
    directory.mkdir()
    log = tmp_path / "calls.log"
    (directory / "govkit").write_text(
        "#!/bin/sh\n"
        f'echo "govkit $*" >> "{log}"\n'
        f"env | grep '^GOVKIT_PDG_' | sort >> \"{log}\"\n"
        f"exit {status}\n",
        encoding="utf-8",
    )
    (directory / "curl").write_text(
        f'#!/bin/sh\necho "curl $*" >> "{log}"\necho \'{{"value": "job-identity-token"}}\'\n',
        encoding="utf-8",
    )
    for name in ("govkit", "curl"):
        (directory / name).chmod(0o755)
    return {
        "PATH": f"{directory}{os.pathsep}{os.environ['PATH']}",
        verification_push.URL_ENV: "https://graph.example.invalid",
        pdg_signin.SERVICE.client_id: "pipeline",
        pdg_signin.SERVICE.client_secret: "a-secret",
    }


def _run(provider, tmp_path, ref=f"refs/tags/{TAG}", **variables):
    environment = {
        **{k: v for k, v in os.environ.items() if not k.startswith(("GOVKIT_", "ACTIONS_"))},
        "BASELINE_REF": ref,
        "GOVKIT_GRAPH_REPOSITORY": "acme/invoices",
        **variables,
    }
    return subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", _script(_publish(provider))],
        cwd=tmp_path, env=environment, capture_output=True, text=True,
    )  # fmt: skip


def _calls(tmp_path) -> list[str]:
    log = tmp_path / "calls.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


# --- what the file is ----------------------------------------------------------


@pytest.mark.parametrize("provider", PROVIDERS)
def test_the_template_ships_for_both_providers_and_is_listed(provider):
    assert _path(provider).is_file()
    readme = (paths.REPO_ROOT / "ci" / "README.md").read_text(encoding="utf-8")
    assert "baseline.yml" in readme


def test_a_pushed_baseline_tag_starts_it_and_nothing_else_does():
    github = _document("github")
    # PyYAML reads the key `on` as the boolean true.
    assert github[True] == {"push": {"tags": ["baseline/**"]}, "workflow_dispatch": None}
    azure = _document("azure")
    assert azure["trigger"] == {"tags": {"include": ["baseline/*"]}}
    assert azure["pr"] == "none"
    assert "refs/tags/baseline/" in azure["stages"][0]["condition"]


def test_it_is_skipped_until_the_repository_is_named():
    assert "vars.GOVKIT_GRAPH_REPOSITORY != ''" in _document("github")["jobs"]["baseline"]["if"]
    condition = _document("azure")["stages"][0]["condition"]
    assert "ne(variables['GOVKIT_GRAPH_REPOSITORY'], '')" in condition


def test_the_job_may_read_the_repository_and_ask_for_its_own_token_only():
    assert _document("github")["permissions"] == {"contents": "read", "id-token": "write"}


@pytest.mark.parametrize("provider", PROVIDERS)
def test_it_creates_and_pushes_no_tag(provider):
    """GovKit creates no tag, and neither does a template of its."""
    for step in _steps(provider):
        script = _script(step)
        assert "git tag" not in script and "git push" not in script
    checkout = _steps(provider)[0]
    settings = checkout.get("with") or checkout
    assert settings.get("persist-credentials", settings.get("persistCredentials")) is False


@pytest.mark.parametrize("provider", PROVIDERS)
def test_only_the_publish_step_receives_a_credential_and_no_token_is_stored(provider):
    credentials = (pdg_signin.SERVICE.client_id, pdg_signin.SERVICE.client_secret)
    for step in _steps(provider):
        env = step.get("env") or {}
        assert verification_push.TOKEN_ENV not in env
        if step is not _publish(provider) and step != _publish(provider):
            assert not any(name in env for name in credentials)
    assert all(name in _publish(provider)["env"] for name in credentials)
    text = _path(provider).read_text(encoding="utf-8")
    assert f"secrets.{verification_push.TOKEN_ENV}" not in text
    assert f"$({verification_push.TOKEN_ENV})" not in text
    # The read-only credential of the authority check is never used to write.
    assert "GOVKIT_PDG_TOKEN:" not in text


def test_both_providers_run_the_same_script():
    def shared(provider):
        own = ("::warning", "##vso")
        lines = _script(_publish(provider)).splitlines()
        return [line.strip() for line in lines if not any(mark in line for mark in own)]

    assert shared("github") == shared("azure")


@pytest.mark.parametrize("provider", PROVIDERS)
def test_it_is_in_no_manifest(provider):
    """It is opt-in: a project with no graph must never receive it."""
    for agent in ("claude-code", "codex", "copilot"):
        manifest = (paths.REPO_ROOT / "agents" / agent / "manifest.json").read_text("utf-8")
        assert "baseline.yml" not in manifest
    table = paths.REPO_ROOT / "governance" / "ci" / "legacy-selection.json"
    assert "baseline.yml" not in table.read_text(encoding="utf-8")
    assert json.loads(table.read_text(encoding="utf-8"))


# --- what the script does -------------------------------------------------------


@pytest.mark.parametrize("provider", PROVIDERS)
def test_it_publishes_the_tag_the_job_ran_on(provider, tmp_path):
    done = _run(provider, tmp_path, **_stand_ins(tmp_path))
    assert done.returncode == 0, done.stderr
    commands = [line for line in _calls(tmp_path) if line.startswith("govkit ")]
    assert commands == [
        f"govkit baseline publish --target . --repository acme/invoices --baseline {TAG}"
    ]


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("ref", ["refs/heads/main", "refs/tags/v1.0.0", "refs/tags/baseline/", ""])
def test_a_job_that_did_not_run_on_a_baseline_tag_publishes_nothing(provider, tmp_path, ref):
    done = _run(provider, tmp_path, ref=ref, **_stand_ins(tmp_path))
    assert done.returncode == 2
    assert "did not run on one" in done.stdout
    assert _calls(tmp_path) == []


@pytest.mark.parametrize("provider", PROVIDERS)
def test_no_answer_from_the_graph_passes_with_a_warning(provider, tmp_path):
    """D17: the graph being away stops no build."""
    done = _run(provider, tmp_path, **_stand_ins(tmp_path, status=3))
    assert done.returncode == 0, done.stdout + done.stderr
    assert "may not be indexed" in done.stdout
    assert ("::warning" if provider == "github" else "type=warning") in done.stdout


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("status", [1, 2])
def test_a_refusal_or_a_wrong_setting_fails_the_job(provider, tmp_path, status):
    done = _run(provider, tmp_path, **_stand_ins(tmp_path, status=status))
    assert done.returncode == status


JOB_TOKEN = {
    "GOVKIT_PDG_AUDIENCE": "https://graph.example.invalid",
    "ACTIONS_ID_TOKEN_REQUEST_URL": "https://token.actions.example.invalid/id?api-version=2",
    "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "request-token",
}


@pytest.mark.parametrize("provider", PROVIDERS)
def test_with_an_audience_the_jobs_own_identity_token_is_the_credential(provider, tmp_path):
    done = _run(provider, tmp_path, **_stand_ins(tmp_path), **JOB_TOKEN)
    assert done.returncode == 0, done.stderr
    calls = _calls(tmp_path)
    (asked,) = [line for line in calls if line.startswith("curl ")]
    assert "audience=https://graph.example.invalid" in asked
    settings = [line for line in calls if line.startswith("GOVKIT_PDG_")]
    assert "GOVKIT_PDG_SERVICE_TOKEN=job-identity-token" in settings
    assert not any("CLIENT" in line for line in settings)
    assert "::add-mask::job-identity-token" in done.stdout


@pytest.mark.parametrize("provider", PROVIDERS)
def test_without_an_audience_the_job_signs_in_with_its_client(provider, tmp_path):
    unset = {**JOB_TOKEN, "GOVKIT_PDG_AUDIENCE": "$(GOVKIT_PDG_AUDIENCE)"}
    done = _run(provider, tmp_path, **_stand_ins(tmp_path), **unset)
    assert done.returncode == 0, done.stderr
    calls = _calls(tmp_path)
    assert not any(line.startswith("curl ") for line in calls)
    assert "GOVKIT_PDG_SERVICE_CLIENT_ID=pipeline" in calls
    assert not any(line.startswith("GOVKIT_PDG_SERVICE_TOKEN") for line in calls)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_token_request_that_fails_stops_the_step_before_anything_is_sent(provider, tmp_path):
    settings = _stand_ins(tmp_path)
    (tmp_path / "bin" / "curl").write_text("#!/bin/sh\nexit 22\n", encoding="utf-8")
    done = _run(provider, tmp_path, **settings, **JOB_TOKEN)
    assert done.returncode != 0
    assert _calls(tmp_path) == []


def test_only_github_maps_the_audience():
    assert "GOVKIT_PDG_AUDIENCE" in _publish("github")["env"]
    assert "GOVKIT_PDG_AUDIENCE" not in _publish("azure")["env"]
    assert "GitHub Actions" in _path("azure").read_text(encoding="utf-8")
