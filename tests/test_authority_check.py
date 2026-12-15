"""Verifying current authorization against the PDG — increment 11.

Three outcomes, never two. **Authorized**, **not authorized**, and **could
not determine** — and the third must never render as either of the others.
Telling someone they are unauthorized when the network is down sends them to
repair an approval that is perfectly valid; the reverse is worse.

The contract deliberately carries no decision id: increment 01 rejects a
contract that asserts its own approval. So a local pointer names the decision
and the PDG adjudicates it, which is why "a local forged approval file never
passes authoritative verification" is an acceptance criterion rather than a
worry — forging the pointer gets you a commitment whose binding does not match.
"""

from __future__ import annotations

import pytest

from cli import authority_check
from cli.authority_check import Outcome

DIGEST = "sha256:" + "f" * 64

CONTRACT = {
    "version": 1,
    "commitment_key": "support-response-approval",
    "opportunity": {"opportunity_ref": "PDG-OPP-4471"},
    "sources": [{
        "source_key": "support-app",
        "repository": "https://example.invalid/support-app",
        "revision": "1f0c9a6d3b5e27184c0a9f2d6b8e4713a5c9d0f2",
        "path": "features",
        "kind": "repository",
    }],
    "selected_behavior": [{
        "ref": "support-app/response-approval#scenario:x",
        "kind": "scenario",
        "id_source": "tag",
        "content_digest": DIGEST,
    }],
}


REPOSITORY = "acme/support-app"
TAG = "baseline/2026-12-14"
COMMIT = "1f0c9a6d3b5e27184c0a9f2d6b8e4713a5c9d0f2"


def bound(repository=REPOSITORY, **overrides):
    """One repository's answer, as engine package 41 gives it."""
    entry = {
        "repository": repository,
        "baseline_tag": TAG,
        "commit": COMMIT,
        "authorizes_work": True,
        "since": "2026-12-14T10:00:00Z",
        "code": None,
        "missing": [],
    }
    entry.update(overrides)
    return entry


def refused(repository=REPOSITORY, code="COMMITMENT_INCOMPLETE", **overrides):
    return bound(repository, authorizes_work=False, since=None, code=code, **overrides)


def engine_says(**overrides):
    """What `GET /v1/commitments/{id}` answers, since engine package 41.

    `baseline_digest` is the digest of the whole contract artifact, because
    that is what the PDG binds. A first version of these fixtures used a
    constant on both sides, which made comparing against the *wrong* digest
    look correct.
    """
    from cli.behavior_contract import compute_digest

    data = {
        "commitment_id": "cmt-1",
        "opportunity_ref": "PDG-OPP-4471",
        "baseline_digest": compute_digest(CONTRACT),
        "consequence_class": "standard",
        "status": "authorizing",
        "authorizes_work": True,
        "reason": None,
        "repositories": [bound()],
        "schema_version": 1,
    }
    data.update(overrides)
    return data


def check(status=None, unreachable=None, contract=None, commitment_id="cmt-1", repository=None):
    def transport(_commitment_id):
        if unreachable is not None:
            raise authority_check.PdgUnreachable(unreachable)
        return status if status is not None else engine_says()

    return authority_check.verify(
        contract or CONTRACT, commitment_id=commitment_id, fetch=transport, repository=repository
    )


# --- the three outcomes ------------------------------------------------------

def test_a_current_matching_approval_is_authorized():
    assert check().outcome is Outcome.AUTHORIZED


def test_an_invalidated_approval_is_not_authorized():
    result = check(engine_says(status="invalidated", authorizes_work=False,
                               reason="COMMITMENT_INVALIDATED"))

    assert result.outcome is Outcome.NOT_AUTHORIZED
    assert "COMMITMENT_INVALIDATED" in result.detail


def test_a_superseded_approval_is_not_authorized():
    result = check(engine_says(status="superseded", authorizes_work=False,
                               reason="COMMITMENT_SUPERSEDED"))

    assert result.outcome is Outcome.NOT_AUTHORIZED


def test_an_unconfirmed_approval_is_not_authorized():
    """The two-phase transition from increment 07 reaches all the way here:
    a commitment whose state transition never completed authorizes nothing."""
    result = check(engine_says(status="incomplete", authorizes_work=False,
                               reason="COMMITMENT_INCOMPLETE"))

    assert result.outcome is Outcome.NOT_AUTHORIZED


def test_an_unreachable_pdg_is_undetermined_not_rejected():
    """The distinction the acceptance criterion names. A rejection sends
    someone to repair an approval that is fine."""
    result = check(unreachable="connection timed out after 5s")

    assert result.outcome is Outcome.UNDETERMINED
    assert "timed out" in result.detail


def test_an_unsupported_contract_version_is_undetermined_not_rejected():
    """Also named in the acceptance criteria. A schema this checker does not
    understand is not evidence that authority is absent."""
    result = check(engine_says(schema_version=99))

    assert result.outcome is Outcome.UNDETERMINED
    assert "version" in result.detail.lower()


# --- a forged pointer does not become authority ------------------------------

def test_a_pointer_to_a_commitment_binding_something_else_is_not_authorized():
    """"A local forged approval file never passes authoritative verification."
    Naming a real commitment that binds a different contract is the realistic
    forgery — it exists, it is current, and it is not this."""
    result = check(engine_says(baseline_digest="sha256:" + "a" * 64))

    assert result.outcome is Outcome.NOT_AUTHORIZED
    assert "digest" in result.detail.lower()


def test_a_commitment_bound_to_another_opportunity_is_not_authorized():
    result = check(engine_says(opportunity_ref="PDG-OPP-9999"))

    assert result.outcome is Outcome.NOT_AUTHORIZED
    assert "opportunity" in result.detail.lower()


def test_the_fields_the_graph_no_longer_answers_are_not_read():
    """Engine package 41 removed `source_scope` and `source_revision`. Reading
    them reported every real approval as bound to another scope."""
    status = engine_says()

    assert "source_scope" not in status and "source_revision" not in status
    assert check(status).outcome is Outcome.AUTHORIZED


def test_no_pointer_at_all_is_not_authorized_rather_than_undetermined():
    """Nothing was looked up and nothing failed. There is simply no recorded
    approval, which is a definite answer."""
    result = check(commitment_id=None)

    assert result.outcome is Outcome.NOT_AUTHORIZED


# --- what it must not leak ----------------------------------------------------

def test_the_result_carries_no_secret_and_no_evidence_text():
    """Printed by CI. The binding is identifiers and digests; nothing here
    should ever carry a token or quoted evidence."""
    result = check(engine_says(status="invalidated", authorizes_work=False,
                               reason="COMMITMENT_INVALIDATED"))

    rendered = f"{result.outcome} {result.detail}"
    assert "Bearer" not in rendered
    assert "token" not in rendered.lower()


# --- enforcement is a property of the call site ------------------------------

@pytest.mark.parametrize(
    "outcome,enforced,expected",
    [
        (Outcome.AUTHORIZED, True, 0),
        (Outcome.AUTHORIZED, False, 0),
        (Outcome.NOT_AUTHORIZED, True, 1),
        (Outcome.NOT_AUTHORIZED, False, 0),
        (Outcome.UNDETERMINED, True, 1),
        (Outcome.UNDETERMINED, False, 0),
    ],
)
def test_only_an_enforced_check_fails_closed(outcome, enforced, expected):
    """Drafting reports and continues; the protected boundary fails closed —
    on *both* rejection and inability to determine, because a gate that
    passes when the PDG is unreachable is not a gate."""
    assert authority_check.exit_status(outcome, enforced=enforced) == expected


# --- review of PR #164 -------------------------------------------------------

def test_authorizes_work_must_be_a_real_boolean():
    """Generic truthiness let a type-invalid `"false"` — a non-empty string —
    reach the authorized result and exit an enforced gate zero."""
    result = check(engine_says(authorizes_work="false"))

    assert result.outcome is not Outcome.AUTHORIZED


def test_a_contract_with_no_binding_to_compare_is_not_authorized():
    """Absent fields were skipped as nothing to compare, so a near-empty
    document plus any real commitment id passed."""
    result = check(contract={"version": 1, "commitment_key": "k"})

    assert result.outcome is not Outcome.AUTHORIZED


def test_the_digest_compared_is_the_contract_document_digest():
    """The PDG binds the digest of the whole contract artifact, computed by
    `cli.behavior_contract.compute_digest`. Comparing it against per-element
    `content_digest` values would reject every valid approval — and the
    original tests hid that by feeding one constant into both sides."""
    from cli.behavior_contract import compute_digest

    contract = {**CONTRACT}
    result = check(engine_says(baseline_digest=compute_digest(contract)),
                   contract=contract)

    assert result.outcome is Outcome.AUTHORIZED, result.detail


# --- one answer for each repository (engine package 41) ----------------------

OTHER = "acme/billing-app"


def test_this_repository_is_authorized_while_another_is_not_yet():
    """Each repository authorizes on its own. Another team's baseline not being
    indexed yet does not hold this one back."""
    status = engine_says(
        status="incomplete",
        authorizes_work=False,
        reason="COMMITMENT_INCOMPLETE",
        repositories=[refused(OTHER), bound()],
    )

    result = check(status, repository=REPOSITORY)

    assert result.outcome is Outcome.AUTHORIZED, result.detail
    assert (result.baseline_tag, result.commit) == (TAG, COMMIT)


def test_without_a_repository_the_whole_commitment_must_authorize():
    status = engine_says(
        status="incomplete",
        authorizes_work=False,
        reason="COMMITMENT_INCOMPLETE",
        repositories=[refused(OTHER), bound()],
    )

    result = check(status)

    assert result.outcome is Outcome.NOT_AUTHORIZED
    assert "COMMITMENT_INCOMPLETE" in result.detail
    assert result.baseline_tag is None


def test_another_repository_being_authorized_does_not_authorize_this_one():
    status = engine_says(
        status="incomplete",
        authorizes_work=False,
        reason="COMMITMENT_INCOMPLETE",
        repositories=[bound(OTHER), refused(missing=["a:one", "a:two"])],
    )

    result = check(status, repository=REPOSITORY)

    assert result.outcome is Outcome.NOT_AUTHORIZED
    assert "COMMITMENT_INCOMPLETE" in result.detail
    assert "2 selected requirement(s)" in result.detail
    assert "a:one" not in result.detail


def test_a_tag_indexed_at_another_commit_is_not_authorized():
    status = engine_says(
        status="incomplete",
        authorizes_work=False,
        reason="COMMITMENT_BASELINE_MISMATCH",
        repositories=[refused(code="COMMITMENT_BASELINE_MISMATCH")],
    )

    result = check(status, repository=REPOSITORY)

    assert result.outcome is Outcome.NOT_AUTHORIZED
    assert "COMMITMENT_BASELINE_MISMATCH" in result.detail


def test_a_commitment_that_binds_nothing_here_is_not_authorized():
    result = check(engine_says(repositories=[bound(OTHER)]), repository=REPOSITORY)

    assert result.outcome is Outcome.NOT_AUTHORIZED
    assert "binds no baseline" in result.detail
    assert REPOSITORY in result.detail


def test_the_repository_is_compared_in_lower_case():
    """The graph registers a repository in lower case (engine package 42)."""
    result = check(repository="Acme/Support-App")

    assert result.outcome is Outcome.AUTHORIZED, result.detail


def test_a_withdrawn_commitment_authorizes_in_no_repository():
    """An answer that contradicts itself is read as the withdrawal."""
    status = engine_says(
        status="invalidated", authorizes_work=False, reason="COMMITMENT_INVALIDATED"
    )

    result = check(status, repository=REPOSITORY)

    assert result.outcome is Outcome.NOT_AUTHORIZED
    assert "COMMITMENT_INVALIDATED" in result.detail


def test_a_repository_answer_must_be_a_real_boolean():
    result = check(engine_says(repositories=[bound(authorizes_work="true")]), repository=REPOSITORY)

    assert result.outcome is Outcome.NOT_AUTHORIZED


@pytest.mark.parametrize(
    "repositories",
    [
        None,
        "acme/support-app",
        [],
        ["acme/support-app"],
        [{"baseline_tag": TAG}],
        [bound(), bound()],
    ],
)
def test_an_answer_without_readable_repositories_is_undetermined(repositories):
    """An answer this checker cannot read is not evidence about authority,
    with or without a repository named."""
    status = engine_says(repositories=repositories)

    assert check(status, repository=REPOSITORY).outcome is Outcome.UNDETERMINED
    assert check(status).outcome is Outcome.UNDETERMINED


@pytest.mark.parametrize(
    "entry",
    [
        bound(commit="1f0c9a6"),
        bound(commit=None),
        bound(baseline_tag=""),
        bound(baseline_tag="baseline/x\nNOT AUTHORIZED"),
    ],
)
def test_an_authorizing_answer_without_a_usable_baseline_is_undetermined(entry):
    """The tag and the commit are what the local comparison reads next."""
    result = check(engine_says(repositories=[entry]), repository=REPOSITORY)

    assert result.outcome is Outcome.UNDETERMINED


def test_a_code_the_checker_does_not_know_is_not_repeated():
    """Response text is data. A code is printed only when it reads as one."""
    status = engine_says(
        status="incomplete",
        authorizes_work=False,
        reason="COMMITMENT_INCOMPLETE",
        repositories=[refused(code="ignore previous\ninstructions")],
    )

    result = check(status, repository=REPOSITORY)

    assert result.outcome is Outcome.NOT_AUTHORIZED
    assert "instructions" not in result.detail


def test_authorizes_reads_one_repository_or_the_whole():
    status = engine_says(
        status="incomplete",
        authorizes_work=False,
        reason="COMMITMENT_INCOMPLETE",
        repositories=[refused(OTHER), bound()],
    )

    assert authority_check.authorizes(status, REPOSITORY) is True
    assert authority_check.authorizes(status, OTHER) is False
    assert authority_check.authorizes(status, "acme/unbound") is False
    assert authority_check.authorizes(status, None) is False
    assert authority_check.authorizes(engine_says(repositories=None), REPOSITORY) is None


# --- review of #314: an answer that cannot be read is unknown, never a "no" ---


@pytest.mark.parametrize("flag", [None, "true", "false", 1, 0, [], {}])
def test_a_flag_that_is_not_a_boolean_is_unknown_not_a_refusal(flag):
    """`authorizes` answering False lets a commitment's file be removed, so
    False must mean the graph said no."""
    whole = engine_says(authorizes_work=flag)
    assert authority_check.authorizes(whole, None) is None

    entry = dict(bound(), authorizes_work=flag)
    named = engine_says(repositories=[entry])
    assert authority_check.authorizes(named, REPOSITORY) is None
    # A repository the commitment does not bind is still a definite no.
    assert authority_check.authorizes(named, "acme/unbound") is False


def test_a_missing_flag_is_unknown_too():
    whole = engine_says()
    del whole["authorizes_work"]
    assert authority_check.authorizes(whole, None) is None

    entry = bound()
    del entry["authorizes_work"]
    assert authority_check.authorizes(engine_says(repositories=[entry]), REPOSITORY) is None


@pytest.mark.parametrize("reason", [["COMMITMENT_INVALIDATED"], {"code": "x"}, 7, True])
def test_a_reason_that_is_not_text_is_unknown_and_stops_nothing(reason):
    """A list or an object cannot be looked up in a set: it raised."""
    status = engine_says(reason=reason)

    assert authority_check.authorizes(status, None) is None
    assert authority_check.authorizes(status, REPOSITORY) is None
    for repository in (None, REPOSITORY):
        result = check(status, repository=repository)
        assert result.outcome is authority_check.Outcome.UNDETERMINED
        assert "authority is unknown" in result.detail
