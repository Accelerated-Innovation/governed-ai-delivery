# ADR 0036: One transport and a sign-in for calls to the graph

Status: Proposed with the PR for #308. Merging that PR accepts the contract below, except the three items marked open, which the maintainer decides before B3 ships (`plans/BASELINE_AND_CONTRACT_PLAN.md`, Section 6).

## Context

Two things stood between a pipeline and the Product Definition Graph.

- **The token.** `ci/{github,azure}/verification-run.yml` read a stored `GOVKIT_PDG_SERVICE_TOKEN`. An engine behind an identity provider issues tokens that live at most an hour. On the harborlight-claims recordings a person fetched a fresh token before every online step, and an expired token stopped a push on 2026-12-09.
- **Two copies of the HTTP rules.** `pdg_client.py` and `verification_push.py` each handled requests their own way, and `pdg_client.py` followed redirects with its credential attached. Baseline publishing (B4) would have been a third copy.

The maintainer decided on 2026-12-09 (D9) that a pipeline's credential needs no person and uses standards-based sign-in only, with nothing specific to one identity provider.

What the engine publishes was read from `discovery-engine` `main` on 2026-12-10:

- Its protected-resource metadata (RFC 9728) is served at `/.well-known/oauth-protected-resource/mcp` and names one issuer in `authorization_servers`.
- The issuer serves OpenID Connect Discovery, which names its token address.
- Its runbook has operators and services sign in with client credentials.

## Decision

1. **One transport, `cli/pdg_transport.py`.** HTTPS only. No redirect is followed. Nothing is retried. At most 1 MiB of a body is read. A 4xx is `Refused`; a 5xx, a redirect, a timeout, a broken connection or an oversized body is `Unanswered`. It knows no route, credential or setting.
2. **Callers keep their meaning and their exit statuses.** `pdg_client.py` still reads a 404 as "no such commitment" and a 401 as its own credential's problem. `verification_push.py` still reads a 4xx as the graph's refusal. No message or exit status of either changed.
3. **`pdg_client.py` no longer follows a redirect.** It reports the graph as unreachable. It also refuses an address that holds a credential, a query or a fragment, as the push already did.
4. **One sign-in, `cli/pdg_signin.py`.** A client identifier and secret from the environment are exchanged for a token by the OAuth 2.0 client credentials grant (RFC 6749 section 4.4), once per run. The token is held in memory and written nowhere.
5. **The token address is discovered.** The graph's metadata names the issuer. The issuer's OpenID Connect Discovery document names the token address; RFC 8414 metadata is read when there is no such document. No read carries a credential.
6. **The secret goes only to the issuer.** A discovered token address must be `https://` and on the issuer's origin, and the issuer's metadata must name that issuer; only a trailing slash may differ, because a URL type adds one to an issuer with no path. When the graph's metadata names several issuers, nothing is chosen and the command asks for the address.
7. **`GOVKIT_PDG_TOKEN_URL` states the token address instead,** for an issuer that publishes no metadata or whose token address is on another origin. It must be `https://`. It is used exactly as stated, the issuer-origin check does not apply to it, and the client secret is sent there: the person who sets it vouches for it.
8. **Client authentication follows the issuer's metadata:** HTTP Basic when it is listed or nothing is listed (the default of RFC 8414), the request body when only that is listed. A stated token address gets Basic.
9. **`GOVKIT_PDG_SCOPE` is optional.** RFC 6749 makes the scope optional, and some identity providers require one for this grant.
10. **A token given directly still works.** `GOVKIT_PDG_SERVICE_TOKEN` is used as given. A token and client credentials together are refused, because which one the run used would not be visible.
11. **`push` signs in just before the post, after `/health` when that route is read.** `/health` is read only for a request that carries a score (ADR 0035). For such a request a graph that does not answer costs no sign-in; for a request without a score the sign-in comes first, after the graph's address was checked. A run with nothing to send signs in to nothing.
12. **Exit statuses of `push` are unchanged in meaning.** A refused sign-in is 1, no answer from the graph or the identity provider is 3, and a wrong setting is 2. A graph that publishes no sign-in metadata is a wrong setting.
13. **A refused sign-in prints the status and one of the six error codes of RFC 6749 section 5.2,** or `UNSPECIFIED`. The field is the identity provider's text, so nothing else from it is printed.
14. **Both templates take the client identifier and secret, and no stored token.** A setting that is not defined arrives empty on GitHub and as its own unexpanded name on Azure; the post step treats both as not set.

## Open, for the maintainer

1. **The names.** Proposed: `GOVKIT_PDG_SERVICE_CLIENT_ID`, `GOVKIT_PDG_SERVICE_CLIENT_SECRET`, `GOVKIT_PDG_TOKEN_URL` and `GOVKIT_PDG_SCOPE`. The first two follow `GOVKIT_PDG_SERVICE_TOKEN`.
2. **The read credential.** `verify-authority`, `verify-contract` and `pdg-authority-gate.yml` still take `GOVKIT_PDG_TOKEN` as given. The sign-in takes the names of a credential as an argument, so giving the read path `GOVKIT_PDG_CLIENT_ID` and `GOVKIT_PDG_CLIENT_SECRET` is a small change. It is not made here: the issue lists it as a question.
3. **The `resource` value.** RFC 9728 section 3.3 has a client compare the metadata's `resource` with the resource it asked about. This is not checked. The document is read over HTTPS from the address in `GOVKIT_PDG_URL`, and how a deployed engine spells its own resource address was not confirmed.

## Alternatives considered

- **A longer-lived stored token.** The lifetime is the identity provider's setting, and a long-lived bearer token in a pipeline is what D9 rules out.
- **A token address in a setting only.** Every project would copy an address the engine already publishes, and a changed issuer would break each one.
- **Read the issuer from the `WWW-Authenticate` challenge of a 401.** It is the other route RFC 9728 gives. It needs a request that is certain to be refused, and the well-known address gives the same document directly.
- **An OAuth library.** The installer's runtime has three dependencies and no HTTP library. One form post and two reads do not justify a dependency that every adopter without a graph would install.
- **Keep the token between runs.** A cached token is a stored token.
- **Retry a sign-in that got no answer.** A caller decides whether asking again is safe; running the job again is.
- **Print the identity provider's `error_description`.** It is free text from another system.

## Consequences

- A pipeline holds a client secret in place of a token. The secret does not expire hourly, and it can do exactly what the token could. Engine package 40 (#339) later removes the stored secret by making the pipeline's own identity the credential.
- The templates need a GovKit release that holds the sign-in. The version each template installs is set at release.
- Two more requests precede a post that signs in, and one precedes it when the token address is stated.

## Not verified

- No test reaches a real graph or a real identity provider. The exchange was not tried against Keycloak, Microsoft Entra ID or any other.
- The templates have not run on either provider.
- Whether the deployed identity provider gives a client-credentials client the `service` role without further setup was not checked.
