"""`govkit baseline publish`: ask the graph to index a baseline tag (B4, #311).

The tests drive the client through its `opener` seam. No test opens a
connection, and nothing here shows that a real graph indexes a baseline.
"""

import io
import json
import urllib.error
from pathlib import Path

import pytest

from cli import baseline_publish as bp
from tests.test_verification_run import _commit, _git, repo  # noqa: F401

URL = "https://graph.example.invalid"
TOKEN = "service-token-value"
REPOSITORY = "acme/claims"
TAG = "baseline/2026-12-01"
COMMIT = "a" * 40


def _report(**changes) -> dict:
    report = {
        "repository": REPOSITORY,
        "tag": TAG,
        "commit": COMMIT,
        "packages": 3,
        "scenarios": 12,
        "nfrs": 4,
        "criteria": 5,
        "unchanged": 0,
        "dangling": 1,
        "resolved": 0,
        "derived_ids": 2,
        "revised": 0,
        "retired": 0,
        "failed": [],
        "duration_ms": 41,
        "schema_version": 1,
    }
    report.update(changes)
    return report


class _Response:
    def __init__(self, status: int, body) -> None:
        self.status = status
        self._body = body if isinstance(body, bytes) else json.dumps(body).encode()

    def read(self, limit=-1):
        return self._body if limit < 0 else self._body[:limit]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _Graph:
    """Stands in for the graph: records the call and answers as told."""

    def __init__(self, status=200, body=None, raises=None, **changes) -> None:
        self.status, self.body, self.raises, self.calls = status, body, raises, []
        self.changes = changes

    def __call__(self, request, timeout):
        self.calls.append(request)
        if self.raises is not None:
            raise self.raises
        if self.status >= 300:
            raise urllib.error.HTTPError(
                request.full_url,
                self.status,
                "refused",
                {},
                io.BytesIO(json.dumps(self.body).encode()),
            )
        body = self.body if self.body is not None else {"data": _report(**self.changes)}
        return _Response(self.status, body)


def _publish(graph, repository=REPOSITORY, tag=TAG, url=URL, token=TOKEN):
    return bp.publish(url, repository, tag, token=token, opener=graph)


class TestPublish:
    def test_the_repository_and_the_tag_are_sent_and_nothing_else(self):
        graph = _Graph()
        _publish(graph)
        (call,) = graph.calls
        assert call.full_url == URL + "/v1/requirements/ingest"
        assert call.get_method() == "POST"
        assert json.loads(call.data) == {"repository": REPOSITORY, "tag": TAG}
        assert call.get_header("Authorization") == f"Bearer {TOKEN}"
        assert call.get_header("Content-type") == "application/json"

    def test_the_report_holds_the_commit_and_the_counts(self):
        report = _publish(_Graph())
        assert report.commit == COMMIT
        assert report.counts["packages"] == 3 and report.counts["scenarios"] == 12
        assert tuple(report.counts) == bp.COUNTS
        assert report.failed == () and report.failures == 0

    def test_a_baseline_already_indexed_is_reported_unchanged(self):
        assert _publish(_Graph(unchanged=3)).unchanged is True
        assert _publish(_Graph(unchanged=1)).unchanged is False

    def test_a_baseline_with_no_package_is_not_called_unchanged(self):
        assert _publish(_Graph(packages=0, unchanged=0)).unchanged is False

    def test_the_repository_is_sent_in_lower_case(self):
        # The graph registers a repository in lower case and matches it exactly;
        # a Git host compares the name without case.
        graph = _Graph()
        report = _publish(graph, repository="Acme/Claims")
        (call,) = graph.calls
        assert json.loads(call.data)["repository"] == "acme/claims"
        assert report.repository == "acme/claims"

    @pytest.mark.parametrize("repository", ["claims", "acme/claims/extra", "", "acme/ claims"])
    def test_a_repository_that_is_not_owner_and_name_sends_nothing(self, repository):
        graph = _Graph()
        with pytest.raises(bp.PublishError, match="owner/name"):
            _publish(graph, repository=repository)
        assert graph.calls == []

    @pytest.mark.parametrize("tag", ["", "x" * 256, "baseline/a b", "baseline/\n1"])
    def test_a_tag_the_graph_would_not_take_sends_nothing(self, tag):
        graph = _Graph()
        with pytest.raises(bp.PublishError, match="tag"):
            _publish(graph, tag=tag)
        assert graph.calls == []

    def test_an_address_that_is_not_https_sends_nothing(self):
        graph = _Graph()
        with pytest.raises(bp.PublishError, match="https"):
            _publish(graph, url="http://graph.example.invalid")
        assert graph.calls == []

    def test_a_token_that_could_not_be_a_header_sends_nothing(self):
        graph = _Graph()
        with pytest.raises(bp.PublishError, match="not a token"):
            _publish(graph, token="two words")
        assert graph.calls == []


class TestRefusals:
    @pytest.mark.parametrize(
        "status, code",
        [
            (404, "BASELINE_TAG_NOT_FOUND"),
            (409, "BASELINE_TAG_MOVED"),
            (409, "INGEST_IN_PROGRESS"),
            (413, "PAYLOAD_TOO_LARGE"),
            (422, "REQUEST_INVALID"),
        ],
    )
    def test_a_4xx_is_a_refusal_with_the_graphs_code(self, status, code):
        graph = _Graph(status=status, body={"data": None, "error": {"code": code, "message": "m"}})
        with pytest.raises(bp.Refused) as refused:
            _publish(graph)
        assert (refused.value.status, refused.value.code) == (status, code)

    def test_the_role_checks_refusal_is_read_from_its_own_body(self):
        graph = _Graph(status=403, body={"detail": {"code": "INSUFFICIENT_SCOPE"}})
        with pytest.raises(bp.Refused) as refused:
            _publish(graph)
        assert refused.value.code == "INSUFFICIENT_SCOPE"

    @pytest.mark.parametrize("body", [{"error": {"code": "::set-output x"}}, "<html>", {}, None])
    def test_a_code_that_is_not_plain_is_never_repeated(self, body):
        with pytest.raises(bp.Refused) as refused:
            _publish(_Graph(status=400, body=body))
        assert refused.value.code == "UNSPECIFIED"

    @pytest.mark.parametrize("status", [500, 502, 503])
    def test_a_5xx_is_no_answer(self, status):
        body = {"error": {"code": "REQUIREMENTS_UNCONFIGURED"}}
        with pytest.raises(bp.Unanswered) as silent:
            _publish(_Graph(status=status, body=body))
        assert silent.value.status == status

    def test_a_redirect_is_no_answer(self):
        with pytest.raises(bp.Unanswered):
            _publish(_Graph(status=302, body={}))

    def test_a_timeout_is_no_answer(self):
        with pytest.raises(bp.Unanswered):
            _publish(_Graph(raises=TimeoutError()))


class TestTheAnswerIsNotTrusted:
    @pytest.mark.parametrize(
        "body",
        [b"<html>", {"data": None}, {"data": []}, {"report": _report()}],
    )
    def test_a_body_that_is_not_the_published_report_is_no_answer(self, body):
        with pytest.raises(bp.Unanswered, match="published"):
            _publish(_Graph(body=body))

    @pytest.mark.parametrize(
        "changes",
        [
            {"packages": -1},
            {"scenarios": "12"},
            {"criteria": True},
            {"unchanged": None},
            {"unchanged": 4},
            {"commit": "main"},
            {"commit": 7},
            {"failed": "none"},
            {"failed": ["a"]},
        ],
    )
    def test_a_report_with_a_field_of_the_wrong_kind_is_no_answer(self, changes):
        with pytest.raises(bp.Unanswered, match="published"):
            _publish(_Graph(**changes))

    def test_a_report_without_a_count_is_no_answer(self):
        report = _report()
        del report["retired"]
        with pytest.raises(bp.Unanswered, match="published"):
            _publish(_Graph(body={"data": report}))

    @pytest.mark.parametrize("changes", [{"repository": "acme/other"}, {"tag": "baseline/other"}])
    def test_a_report_about_another_baseline_is_no_answer(self, changes):
        with pytest.raises(bp.Unanswered, match="another baseline"):
            _publish(_Graph(**changes))

    def test_a_failed_package_is_named_by_package_and_reason_only(self):
        failed = [
            {"package": "claim_intake", "path": "features/claim_intake", "reason": "parse_error"},
            {"package": "::warning ::x", "path": "p", "reason": "slug_collision"},
            {"package": "payout", "path": "p", "reason": "a reason nobody published"},
        ]
        report = _publish(_Graph(failed=failed))
        assert report.failed == (
            ("claim_intake", "parse_error"),
            ("(unnamed)", "slug_collision"),
            ("payout", "unspecified"),
        )
        assert report.failures == 3

    def test_a_reason_that_is_not_text_is_unspecified(self):
        failed = [{"package": ["x"], "path": "p", "reason": ["parse_error"]}, {}]
        report = _publish(_Graph(failed=failed))
        assert report.failed == (("(unnamed)", "unspecified"), ("(unnamed)", "unspecified"))

    def test_only_the_first_failed_packages_are_kept_and_all_are_counted(self):
        failed = [{"package": f"p{n}", "path": "p", "reason": "parse_error"} for n in range(30)]
        report = _publish(_Graph(failed=failed))
        assert len(report.failed) == bp.NAMED and report.failures == 30


class TestFindings:
    def test_the_same_commit_and_no_failed_package_is_clean(self):
        assert bp.findings(_publish(_Graph()), COMMIT) == ()

    def test_another_commit_than_the_local_tags_is_a_finding(self):
        assert bp.findings(_publish(_Graph()), "b" * 40) == (bp.COMMIT_DIFFERS,)

    def test_a_failed_package_is_a_finding(self):
        failed = [{"package": "claim_intake", "path": "p", "reason": "parse_error"}]
        assert bp.findings(_publish(_Graph(failed=failed)), COMMIT) == (bp.PACKAGE_FAILED,)

    def test_the_codes_are_the_public_set(self):
        assert bp.CODES == ("commit-differs", "package-failed")


class TestRender:
    def test_the_counts_the_report_gives_are_printed(self):
        text = bp.render(_publish(_Graph()))
        assert text.splitlines()[0] == f"The graph indexed baseline {TAG} at commit {COMMIT[:12]}."
        assert "3 package(s), 0 already indexed at this commit" in text
        assert "12 scenario(s), 4 NFR section(s), 5 criterion(s)" in text
        assert "1 reference(s) the graph does not hold" in text
        assert "2 scenario identifier(s) derived from a title" in text

    def test_a_baseline_already_indexed_says_nothing_changed(self):
        text = bp.render(_publish(_Graph(unchanged=3)))
        assert text.splitlines()[0] == (
            f"The graph already held baseline {TAG} at commit {COMMIT[:12]}. Nothing changed."
        )

    def test_failed_packages_are_listed_with_what_was_left_out(self):
        failed = [{"package": f"p{n}", "path": "p", "reason": "parse_error"} for n in range(30)]
        text = bp.render(_publish(_Graph(failed=failed)))
        assert "30 package(s) were not indexed:" in text
        assert "  p0: parse_error" in text
        assert f"  and {30 - bp.NAMED} more" in text


# --- the command -------------------------------------------------------------


@pytest.fixture
def tagged(repo) -> Path:  # noqa: F811
    _git(repo, "tag", TAG)
    return repo


def _head(repo) -> str:  # noqa: F811
    return _git(repo, "rev-parse", "HEAD").strip()


def _run(monkeypatch, capsys, repo, graph=None, *arguments, url=URL, token=TOKEN, **settings):  # noqa: F811
    from cli import govkit, pdg_signin

    names = pdg_signin.SERVICE
    cleared = dict.fromkeys(
        (names.client_id, names.client_secret, pdg_signin.TOKEN_URL_ENV, pdg_signin.SCOPE_ENV)
    )
    for name, value in ((bp.URL_ENV, url), (names.token, token), *{**cleared, **settings}.items()):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    graph = graph if graph is not None else _Graph(commit=_head(repo))
    monkeypatch.setattr(bp, "_open", graph)
    stated = arguments or ("--repository", REPOSITORY)
    monkeypatch.setattr(
        "sys.argv", ["govkit", "baseline", "publish", "--target", str(repo), *stated]
    )
    with pytest.raises(SystemExit) as stopped:
        govkit.main()
    captured = capsys.readouterr()
    return stopped.value.code, captured.out, captured.err, graph


class TestCommand:
    def test_the_nearest_baseline_tag_is_published(self, tagged, monkeypatch, capsys):
        code, out, err, graph = _run(monkeypatch, capsys, tagged)
        assert code == 0 and err == ""
        assert json.loads(graph.calls[0].data) == {"repository": REPOSITORY, "tag": TAG}
        assert out.startswith(f"The graph indexed baseline {TAG} at commit ")

    def test_a_baseline_already_indexed_exits_0(self, tagged, monkeypatch, capsys):
        graph = _Graph(commit=_head(tagged), unchanged=3)
        code, out, _, _ = _run(monkeypatch, capsys, tagged, graph)
        assert code == 0 and "Nothing changed." in out

    def test_a_stated_baseline_is_published(self, tagged, monkeypatch, capsys):
        _git(tagged, "tag", "baseline/other")
        graph = _Graph(commit=_head(tagged), tag="baseline/other")
        code, _, _, graph = _run(
            monkeypatch, capsys, tagged, graph,
            "--repository", REPOSITORY, "--baseline", "baseline/other",
        )
        assert code == 0
        assert json.loads(graph.calls[0].data)["tag"] == "baseline/other"

    def test_no_baseline_exits_2_and_sends_nothing(self, repo, monkeypatch, capsys):  # noqa: F811
        code, out, err, graph = _run(monkeypatch, capsys, repo, _Graph())
        assert code == 2 and out == "" and graph.calls == []
        assert "no baseline/* tag" in err

    def test_a_stated_name_that_is_not_a_tag_exits_2(self, tagged, monkeypatch, capsys):
        code, _, err, graph = _run(
            monkeypatch, capsys, tagged, _Graph(),
            "--repository", REPOSITORY, "--baseline", "main",
        )
        assert code == 2 and graph.calls == [] and "no tag named" in err

    def test_a_repository_is_required(self, tagged, monkeypatch, capsys):
        code, _, err, graph = _run(monkeypatch, capsys, tagged, _Graph(), "--baseline", TAG)
        assert code == 2 and graph.calls == [] and "--repository" in err

    def test_no_address_exits_2_and_names_the_settings(self, tagged, monkeypatch, capsys):
        code, _, err, graph = _run(monkeypatch, capsys, tagged, _Graph(), url=None)
        assert code == 2 and graph.calls == []
        assert "GOVKIT_PDG_URL" in err and "GOVKIT_PDG_SERVICE_TOKEN" in err
        assert "GOVKIT_PDG_SERVICE_CLIENT_ID" in err

    def test_no_credential_exits_2(self, tagged, monkeypatch, capsys):
        code, _, _, graph = _run(monkeypatch, capsys, tagged, _Graph(), token=None)
        assert code == 2 and graph.calls == []

    def test_a_token_and_client_credentials_together_exit_2(self, tagged, monkeypatch, capsys):
        code, _, _, graph = _run(
            monkeypatch, capsys, tagged, _Graph(),
            GOVKIT_PDG_SERVICE_CLIENT_ID="client", GOVKIT_PDG_SERVICE_CLIENT_SECRET="secret",
        )
        assert code == 2 and graph.calls == []

    def test_another_commit_than_the_local_tags_exits_1(self, tagged, monkeypatch, capsys):
        code, out, err, _ = _run(monkeypatch, capsys, tagged, _Graph(commit="b" * 40))
        assert code == 1
        assert "commit-differs" in err and _head(tagged)[:12] in err and "b" * 12 in err
        assert "indexed baseline" in out

    def test_a_failed_package_exits_1_and_is_named(self, tagged, monkeypatch, capsys):
        failed = [{"package": "claim_intake", "path": "p", "reason": "parse_error"}]
        graph = _Graph(commit=_head(tagged), failed=failed)
        code, out, err, _ = _run(monkeypatch, capsys, tagged, graph)
        assert code == 1 and "package-failed" in err
        assert "  claim_intake: parse_error" in out

    def test_a_refusal_exits_1_with_the_status_and_code_only(self, tagged, monkeypatch, capsys):
        body = {"error": {"code": "BASELINE_TAG_MOVED", "message": "secret text"}}
        code, out, err, _ = _run(monkeypatch, capsys, tagged, _Graph(status=409, body=body))
        assert code == 1 and out == ""
        assert "409 BASELINE_TAG_MOVED" in err and "secret text" not in err
        assert "tag a new baseline" in err

    def test_a_tag_the_graph_cannot_find_says_to_push_it(self, tagged, monkeypatch, capsys):
        body = {"error": {"code": "BASELINE_TAG_NOT_FOUND"}}
        code, _, err, _ = _run(monkeypatch, capsys, tagged, _Graph(status=404, body=body))
        assert code == 1 and "push the tag" in err

    def test_a_repository_the_graph_does_not_know_says_to_register_it(
        self, tagged, monkeypatch, capsys
    ):
        body = {"error": {"code": "REQUIREMENTS_REPOSITORY_UNKNOWN"}}
        code, out, err, _ = _run(monkeypatch, capsys, tagged, _Graph(status=404, body=body))
        assert code == 1 and out == ""
        assert "404 REQUIREMENTS_REPOSITORY_UNKNOWN" in err and "not registered" in err

    def test_no_answer_exits_3_and_says_running_again_is_safe(self, tagged, monkeypatch, capsys):
        code, out, err, _ = _run(monkeypatch, capsys, tagged, _Graph(status=503, body={}))
        assert code == 3 and out == ""
        assert "again is safe" in err

    def test_a_refused_sign_in_exits_1_and_sends_nothing(self, tagged, monkeypatch, capsys):
        from cli import pdg_signin

        def refuse(*_args, **_kwargs):
            raise pdg_signin.SignInRefused(401, "invalid_client")

        monkeypatch.setattr(bp, "service_token", refuse)
        code, out, err, graph = _run(monkeypatch, capsys, tagged, _Graph())
        assert code == 1 and out == "" and graph.calls == []
        assert "401 invalid_client" in err and "was not sent" in err

    def test_no_answer_while_signing_in_exits_3_and_sends_nothing(
        self, tagged, monkeypatch, capsys
    ):
        def silent(*_args, **_kwargs):
            raise bp.Unanswered("the graph answered 503", status=503)

        monkeypatch.setattr(bp, "service_token", silent)
        code, _, err, graph = _run(monkeypatch, capsys, tagged, _Graph())
        assert code == 3 and graph.calls == [] and "was not sent" in err

    def test_client_credentials_sign_in_through_the_shared_sign_in(
        self, tagged, monkeypatch, capsys
    ):
        from cli import pdg_signin

        asked = []

        def issue(base_url, names, environment, **_kwargs):
            asked.append((base_url, names))
            return "issued-token"

        monkeypatch.setattr(pdg_signin, "token", issue)
        code, _, _, graph = _run(
            monkeypatch, capsys, tagged, None, token=None,
            GOVKIT_PDG_SERVICE_CLIENT_ID="client", GOVKIT_PDG_SERVICE_CLIENT_SECRET="secret",
        )
        assert code == 0 and asked == [(URL, pdg_signin.SERVICE)]
        assert graph.calls[0].get_header("Authorization") == "Bearer issued-token"

    def test_the_token_is_never_printed(self, tagged, monkeypatch, capsys):
        for graph in (None, _Graph(status=409, body={}), _Graph(status=500, body={})):
            _, out, err, _ = _run(monkeypatch, capsys, tagged, graph)
            assert TOKEN not in out + err

    def test_check_still_opens_no_connection(self, tagged, monkeypatch, capsys):
        from cli import govkit

        graph = _Graph()
        monkeypatch.setattr(bp, "_open", graph)
        monkeypatch.setattr("sys.argv", ["govkit", "baseline", "check", "--target", str(tagged)])
        with pytest.raises(SystemExit) as stopped:
            govkit.main()
        assert stopped.value.code == 0 and graph.calls == []


class TestWhatEnginePackages38And39Added:
    """The ancestry refusal and the revision digest contract version (B5, #312)."""

    def test_the_report_holds_the_digest_contract_version(self):
        assert _publish(_Graph(revision_digest_contract_version=2)).digest_version == 2

    def test_a_report_without_the_version_is_still_read(self):
        """A graph before its package 39 states none."""
        assert _publish(_Graph()).digest_version is None

    @pytest.mark.parametrize("value", [0, -1, "2", True, 2.0])
    def test_a_version_that_is_not_a_positive_integer_is_not_the_report(self, value):
        with pytest.raises(bp.Unanswered):
            _publish(_Graph(revision_digest_contract_version=value))

    @pytest.mark.parametrize("value", [3, 10])
    def test_a_version_this_command_does_not_know_is_not_the_report(self, value):
        """ADR 0044: outside 1 and 2 is no usable answer, never a success."""
        with pytest.raises(bp.Unanswered):
            _publish(_Graph(revision_digest_contract_version=value))

    def test_the_account_states_the_version(self):
        text = bp.render(_publish(_Graph(revision_digest_contract_version=1)))
        assert "Indexed under revision digest contract version 1." in text
        assert "version" not in bp.render(_publish(_Graph()))

    def test_a_refusal_names_the_latest_baseline_when_the_graph_does(self):
        body = {"error": {"code": "BASELINE_NOT_DESCENDANT", "message": "words",
                          "details": {"latest_tag": "baseline/2026-11-30"}}}  # fmt: skip
        with pytest.raises(bp.Refused) as refused:
            _publish(_Graph(status=409, body=body))
        assert refused.value.code == "BASELINE_NOT_DESCENDANT"
        assert refused.value.latest_tag == "baseline/2026-11-30"

    @pytest.mark.parametrize("value", ["two words", "x\ny", 7, None, "t" * 300])
    def test_a_latest_tag_that_is_not_one_plain_word_is_dropped(self, value):
        body = {"error": {"code": "BASELINE_NOT_DESCENDANT", "details": {"latest_tag": value}}}
        with pytest.raises(bp.Refused) as refused:
            _publish(_Graph(status=409, body=body))
        assert refused.value.latest_tag is None

    def test_the_command_says_what_to_do_about_a_tag_off_the_line(
        self, tagged, monkeypatch, capsys
    ):
        body = {"error": {"code": "BASELINE_NOT_DESCENDANT", "message": "secret words",
                          "details": {"latest_tag": "baseline/2026-11-30"}}}  # fmt: skip
        code, out, err, _ = _run(monkeypatch, capsys, tagged, _Graph(status=409, body=body))
        assert code == 1
        assert "409 BASELINE_NOT_DESCENDANT" in err
        assert "baseline/2026-11-30" in err and "Do not publish it again" in err
        assert "secret words" not in out + err

    def test_a_credential_for_another_repository_is_explained(self, tagged, monkeypatch, capsys):
        body = {"detail": {"code": "INSUFFICIENT_SCOPE", "message": "x"}}
        code, _, err, _ = _run(monkeypatch, capsys, tagged, _Graph(status=403, body=body))
        assert code == 1
        assert "bound to this repository" in err and "the tag its job ran on" in err
