"""A bounded read-only client for the PDG's commitment status — increment 11.

**Stdlib `urllib`, deliberately.** The installer's entire runtime surface is
`pyyaml`. Most adopters of this open-source tool have no PDG at all, and
making every one of them carry an HTTP library so a minority feature can
issue one GET is the wrong trade.

**Read-only by construction.** One GET, no other verb reachable from here.
The credential is a verification credential, and installing a checker must
not hand anything the authority to *make* an approval.

The distinctions this module exists to draw are all about what a failure
*means*:

- **404 is an answer.** The PDG looked and found nothing. Laundering that
  into "unreachable" would turn a definite absence of authority into a
  maybe.
- **401 is not about the commitment.** It is about this checker's
  credentials, and calling it "not authorized" would be a true sentence
  about the wrong subject — sending someone to re-approve a baseline when
  the fix is a token.
- **5xx, timeouts, redirects and unreadable bodies are outages.** A proxy
  error page is not a verdict, and a redirect is never followed: following
  one would send the credential to an address nobody stated.

The request goes through `pdg_transport`, which holds the rules every call to
the graph shares. What a failure means for authority is decided here.
"""

from __future__ import annotations

import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any

from cli import pdg_transport
from cli.authority_check import PdgUnreachable

#: Short on purpose. This runs at a protected boundary, and a check that
#: hangs is a build that hangs; an outage should be reported quickly rather
#: than waited out.
DEFAULT_TIMEOUT_SECONDS = 10


def fetch_status(
    base_url: str,
    commitment_id: str,
    *,
    token: str,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    opener: Callable[..., Any] | None = None,
) -> dict | None:
    """The commitment's current status, or None if the PDG has no such record.

    Raises `PdgUnreachable` when the answer could not be obtained at all, and
    `ValueError` before anything is sent when the address is not plain https.
    `opener` is the seam the tests drive.
    """
    # The token is read-only and still a credential. Sending it in clear
    # is not a decision this should make on a caller's behalf.
    url = pdg_transport.address(
        base_url,
        f"/v1/commitments/{urllib.parse.quote(commitment_id)}",
        name="the PDG base URL",
    )
    request = urllib.request.Request(  # noqa: S310 - scheme checked in address()
        url,
        method="GET",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )

    try:
        _, raw = pdg_transport.send(request, timeout=timeout, opener=opener)
    except pdg_transport.Refused as refused:
        if refused.status == 404:
            return None
        if refused.status in (401, 403):
            raise PdgUnreachable(
                f"the PDG refused this checker's credential ({refused.status}); "
                f"authority could not be read"
            ) from None
        raise PdgUnreachable(f"the PDG answered {refused.status}") from None
    except pdg_transport.Unanswered as silent:
        if silent.error is not None:
            raise PdgUnreachable(str(silent.error)) from None
        raise PdgUnreachable(str(silent).replace("the graph", "the PDG")) from None

    try:
        return pdg_transport.data(raw)
    except pdg_transport.Unanswered:
        # A proxy error page is not a verdict.
        raise PdgUnreachable(
            "the PDG answered something that is not the published envelope"
        ) from None
