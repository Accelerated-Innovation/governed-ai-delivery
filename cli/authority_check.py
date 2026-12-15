"""Is this contract currently authorized? — increment 11.

**Three outcomes, never two.** Authorized, not authorized, and *could not
determine*. The third exists because conflating it with rejection tells
someone their approval is bad when their network is bad, and conflating it
with approval is worse. The acceptance criteria name the distinction
directly: network failure and unsupported contract versions must be
distinguishable from rejection.

**This asks the PDG every time.** No caching, and the reason is not
performance: an invalidation is precisely what a cache would hide. The whole
point of the invalidation path is that authority can be withdrawn, and a
cached "yes" makes withdrawal take effect never.

**Authority is not consistency.** `govkit validate-contract` answers whether
the working tree still says what was approved — entirely locally, no PDG
needed, which is what an open-source adopter without one still gets. This
answers whether that approval is still current, and nothing local can.

**One answer for each repository.** Since engine package 41 a commitment
binds, in each repository it touches, a baseline tag, the commit that tag
names and the selected requirement identifiers, and the graph derives from
its index whether the commitment authorizes work there. A caller that names
its repository is answered for that repository alone; one that does not is
answered for the whole commitment, which authorizes only when every
repository does. The answer's text is data: a code is repeated only when it
reads as one, and a requirement identifier never.

**The contract names no decision.** Increment 01 rejects a contract that
asserts its own approval, so a local pointer names the commitment and the PDG
adjudicates it. Forging the pointer does not forge authority: it yields a
commitment that either does not exist or binds something other than this
contract, which is why the comparison below is of the binding and not merely
of the status.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from cli.behavior_contract import compute_digest

SUPPORTED_CONTRACT_VERSIONS = (1,)


class Outcome(Enum):
    AUTHORIZED = "authorized"
    NOT_AUTHORIZED = "not_authorized"
    UNDETERMINED = "undetermined"


class PdgUnreachable(RuntimeError):
    """The PDG could not be asked — not an answer about authority."""


@dataclass(frozen=True)
class Result:
    """`baseline_tag` and `commit` are set only for an authorized answer about
    one named repository: what the commitment binds there."""

    outcome: Outcome
    detail: str
    baseline_tag: str | None = None
    commit: str | None = None


#: How the graph writes a repository: `owner/name`, in lower case (engine package 42).
REPOSITORY = re.compile(r"[a-z0-9_.-]{1,100}/[a-z0-9_.-]{1,100}")
_CODE = re.compile(r"[A-Z][A-Z0-9_]{0,63}")
_COMMIT = re.compile(r"[0-9a-f]{40}")
#: The two codes of a commitment that was withdrawn as a whole.
WITHDRAWN = frozenset({"COMMITMENT_INVALIDATED", "COMMITMENT_SUPERSEDED"})
_TAG_MAX = 200


REPOSITORY_HELP = (
    "This repository as the PDG registers it, owner/name. With it the answer is "
    "this repository's own; without it every repository the commitment binds must "
    "authorize. Never read from a Git remote."
)


def stated_repository(value: object) -> str | None:
    """The `--repository` value in the graph's form. None when none was given.

    Raises `ValueError` for a value that is not `owner/name`.
    """
    if value is None:
        return None
    name = value.lower() if isinstance(value, str) else ""
    if not REPOSITORY.fullmatch(name):
        raise ValueError("--repository must be owner/name, as the PDG registers this repository")
    return name


def _code(value: object) -> str:
    """A reason as the graph states it, or a fixed word when it is not a code."""
    return value if isinstance(value, str) and _CODE.fullmatch(value) else "no reason stated"


def _usable_tag(value: object) -> bool:
    return (
        isinstance(value, str)
        and 0 < len(value) <= _TAG_MAX
        and value.isprintable()
        and not any(character.isspace() for character in value)
    )


def _repositories(status: dict) -> dict[str, dict] | None:
    """Each repository's answer by name, or None when the answer cannot be read.

    The graph names a repository once. An answer with none, with one named
    twice or with an entry that is not an object with a name is not read.
    """
    listed = status.get("repositories")
    if not isinstance(listed, list) or not listed:
        return None
    found: dict[str, dict] = {}
    for entry in listed:
        name = entry.get("repository") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not REPOSITORY.fullmatch(name) or name in found:
            return None
        found[name] = entry
    return found


def authorizes(status: dict, repository: str | None) -> bool | None:
    """Whether the commitment authorizes work: in `repository`, or as a whole
    when none is named. None when the answer cannot be read.

    A repository the commitment does not bind is not authorized by it.
    """
    answers = _repositories(status)
    if answers is None or not _readable_reason(status):
        return None
    if status.get("reason") in WITHDRAWN:
        return False
    if repository is None:
        return _flag(status.get("authorizes_work"))
    entry = answers.get(repository.lower())
    if entry is None:
        return False
    return _flag(entry.get("authorizes_work"))


def _flag(value: object) -> bool | None:
    """The flag when the graph stated one. Anything but a boolean is unknown:
    a False from here lets a commitment's file be removed."""
    return value if isinstance(value, bool) else None


def _readable_reason(status: dict) -> bool:
    """A reason is text or absent. A list or an object cannot be looked up."""
    reason = status.get("reason")
    return reason is None or isinstance(reason, str)


def _binding_mismatch(contract: dict, status: dict) -> str | None:
    """Whether the commitment the pointer names actually binds *this* contract.

    Checked field by field rather than as a whole, because the useful thing to
    report is which part disagrees: a wrong opportunity is a pointer to someone
    else's decision, and a wrong digest is another contract, or this one at
    another revision. The digest covers the contract's sources and their
    revisions; the graph no longer answers a scope or a revision of its own
    (ADR 0043).

    **A field that is absent is a mismatch, not a match.** Treating missing
    values as nothing-to-compare meant a near-empty document plus any real
    commitment id passed as authorized — an incomplete contract borrowing
    someone else's approval.
    """
    sources = contract.get("sources") or []
    expected_opportunity = (contract.get("opportunity") or {}).get("opportunity_ref")

    if not expected_opportunity or not sources:
        return (
            "this contract does not declare the opportunity and sources a commitment "
            "binds, so there is nothing to verify it against"
        )

    if status.get("opportunity_ref") != expected_opportunity:
        return (
            f"the commitment binds opportunity {status.get('opportunity_ref')!r}, "
            f"and this contract is for {expected_opportunity!r}"
        )
    # The digest of the *whole contract artifact*, which is what the PDG
    # binds — `compute_digest`, not a per-element `content_digest`. Comparing
    # against the element digests rejected every valid approval, and the first
    # tests hid it by feeding one constant into both sides.
    expected_digest = compute_digest(contract)
    if status.get("baseline_digest") != expected_digest:
        return "the commitment binds a different contract digest than this contract computes"
    return None


def verify(
    contract: dict,
    *,
    commitment_id: str | None,
    fetch: Callable[[str], dict],
    repository: str | None = None,
) -> Result:
    """Ask the PDG, then check that its answer is about *this* contract.

    `repository` is this repository as the graph registers it, `owner/name`.
    With it the answer is that repository's; without it, the whole commitment's.

    `fetch` is the bounded client seam: it either returns the status payload
    or raises `PdgUnreachable`. Keeping the HTTP out of here is what lets the
    interesting cases — a replayed revision, a superseded commitment, a forged
    pointer — be tested without a server.
    """
    if not commitment_id:
        # Nothing was looked up and nothing failed. No recorded approval is a
        # definite answer, not an inability to reach one.
        return Result(
            Outcome.NOT_AUTHORIZED,
            "no commitment is recorded for this contract, so nothing authorizes work",
        )

    try:
        status = fetch(commitment_id)
    except PdgUnreachable as unreachable:
        return Result(
            Outcome.UNDETERMINED,
            f"the PDG could not be reached, so authority is unknown: {unreachable}",
        )

    version = status.get("schema_version")
    if version not in SUPPORTED_CONTRACT_VERSIONS:
        # An answer this checker cannot read is not evidence that authority is
        # absent, and treating it as rejection would block a pipeline over a
        # version skew.
        return Result(
            Outcome.UNDETERMINED,
            f"the PDG answered with contract version {version!r}, which this checker "
            f"does not understand; authority is unknown",
        )

    mismatch = _binding_mismatch(contract, status)
    if mismatch:
        return Result(Outcome.NOT_AUTHORIZED, mismatch)

    answers = _repositories(status)
    if answers is None:
        return Result(
            Outcome.UNDETERMINED,
            "the PDG's answer does not state the repositories the commitment binds, "
            "so this checker cannot read it; authority is unknown",
        )

    if not _readable_reason(status):
        return Result(
            Outcome.UNDETERMINED,
            "the PDG's answer states a reason that is not text, so this checker "
            "cannot read it; authority is unknown",
        )

    if status.get("reason") in WITHDRAWN:
        return Result(
            Outcome.NOT_AUTHORIZED,
            f"the commitment does not currently authorize work ({status['reason']})",
        )

    if repository is None:
        # Identity, not truthiness. A type-invalid `"false"` is a non-empty
        # string, and generic truthiness let it exit an enforced gate zero.
        if status.get("authorizes_work") is not True:
            return Result(
                Outcome.NOT_AUTHORIZED,
                f"the commitment does not currently authorize work in every repository "
                f"it binds ({_code(status.get('reason'))})",
            )
        return Result(Outcome.AUTHORIZED, f"commitment {status.get('commitment_id')} is current")

    name = repository.lower()
    entry = answers.get(name)
    if entry is None:
        return Result(
            Outcome.NOT_AUTHORIZED,
            f"the commitment binds no baseline in repository {name}",
        )
    if entry.get("authorizes_work") is not True:
        missing = entry.get("missing")
        lacking = (
            f"; {len(missing)} selected requirement(s) are not in the indexed baseline"
            if isinstance(missing, list) and missing
            else ""
        )
        return Result(
            Outcome.NOT_AUTHORIZED,
            f"the commitment does not currently authorize work in repository {name} "
            f"({_code(entry.get('code'))}{lacking})",
        )
    tag, commit = entry.get("baseline_tag"), entry.get("commit")
    if not _usable_tag(tag) or not isinstance(commit, str) or not _COMMIT.fullmatch(commit):
        return Result(
            Outcome.UNDETERMINED,
            "the PDG's answer does not state a usable baseline tag and commit for this "
            "repository; authority is unknown",
        )
    return Result(
        Outcome.AUTHORIZED,
        f"commitment {status.get('commitment_id')} authorizes work in repository {name} "
        f"at baseline {tag}",
        baseline_tag=tag,
        commit=commit,
    )


def exit_status(outcome: Outcome, *, enforced: bool) -> int:
    """What a caller should exit with.

    Enforcement is a property of the call site, not of configuration. A
    marker field named `enforce` is one line to flip in a pull request, and it
    would flip a gate while reading as a setting.

    An enforced check fails closed on **both** rejection and inability to
    determine: a gate that passes when the PDG is unreachable is not a gate.
    """
    if not enforced:
        return 0
    return 0 if outcome is Outcome.AUTHORIZED else 1
