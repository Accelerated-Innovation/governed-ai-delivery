# ADR 0040: `govkit baseline publish` asks the graph to index a baseline

Status: Proposed with the PR for #311. Merging that PR accepts the contract below.

## Context

Nothing in GovKit asked the Product Definition Graph to index a baseline. A person sent a hand-written request from a runbook. When the tag was not indexed, or was indexed at another commit, the first sign was a refused verification run.

ADR 0032 called `verification-run push` the one write GovKit makes to the graph. This is a second.

The graph already has the route: `POST /v1/requirements/ingest`, for the `service` role, which takes `repository` and `tag` and answers with a report (`discovery-engine` at commit 07d597a, `src/engine/api/requirements_router.py`).

## Decision

1. **A separate module** (`baseline_publish.py`). `baseline_tag.py`, `baseline_drift.py` and `baseline_tree.py` still open no connection, and `govkit baseline check` is unchanged. `pdg_client.py` stays read-only.
2. **The request is the repository and the tag, and nothing else.** The graph reads the tag and the files from the Git host. GovKit sends no file, digest, count or commit.
3. **The tag is the resolved baseline** (ADR 0037): the nearest `baseline/*` ancestor, or the tag stated with `--baseline`. It is read from `refs/tags/` only. No baseline is exit 2 with nothing sent.
4. **The repository is stated** with `--repository OWNER/NAME`. It is never read from a Git remote: a remote's address can hold a credential, and it is not always the name the graph knows.
5. **GovKit creates no tag and pushes none.** It does not ask the Git host whether the tag is there. A tag that was not pushed is the graph's refusal `BASELINE_TAG_NOT_FOUND`, and the command then says to push it.
6. **The shared transport and sign-in** (ADR 0036), with the write credential of `verification-run push`: `GOVKIT_PDG_URL`, and `GOVKIT_PDG_SERVICE_TOKEN` or the client identifier and secret. No option and no repository file holds any of them.
7. **Exit statuses follow `push`.** 0: the graph indexed the tag at the local tag's commit and left no package out. 1: the graph refused, or its report has a finding. 2: the request could not start. 3: no usable answer.
8. **Two findings on an answered request,** as the public set `CODES`: `commit-differs`, when the report's commit is not the local tag's, and `package-failed`, when the report names a package the graph did not index. Either is exit 1.
9. **Publishing an indexed baseline again is exit 0.** The graph reports every package as unchanged, and the command says that nothing changed.
10. **The answer is read as data.** A count must be a non-negative integer, the commit a hash, and the repository and tag the ones sent. Anything else is no answer (exit 3). A failed package is printed as a plain name and a reason from the graph's closed set; its path is not printed.
11. **A refusal prints the status and the graph's code only,** never the response body. For four published codes the command adds what a person does next.
12. **Agent guidance.** The baseline tag section says, identically for all three agents: never run `govkit baseline publish` unless the person says so. The section still names no graph.

## Questions from refinement

- **Counts are not compared with what GovKit reads at the tag.** The graph indexes every package under its own configured package root and counts NFR sections, which GovKit does not read. A difference would not show that either side read a file wrongly. `govkit verification-run build` already compares each result's digest with the tag.
- **The graph's refusal codes are passed through, not copied into a set.** They are the graph's contract. GovKit's own public set is the two findings above.
- **The revision digest contract version is not printed.** The graph's report does not state it. Print it when the report does.
- **A 5xx is no answer, including `REQUIREMENTS_UNCONFIGURED` (503) and `REQUIREMENTS_SOURCE_UNAVAILABLE` (502).** The transport decides refused against unanswered once (ADR 0036). The status is printed; the code in a 5xx body is not read.

## Alternatives considered

- **Publish from `verification-run push` when the graph refuses a run.** One command would then make two different writes, and a person could not run either alone.
- **Read the repository from `origin`.** See decision 4.
- **Check the Git host for the tag first.** It is a second connection with its own credential, and the graph gives the same answer.
- **Retry while an ingest is in progress.** No call to the graph retries (ADR 0036). Running the command again is safe.

## Consequences

- GovKit makes two writes to the graph. Both are explicit commands, and nothing else calls either.
- `CODES`, the option names and the exit statuses are public contracts: add, never rename.
- The pipeline templates do not publish yet (#312).
- The command is useful only to a project that has a graph. A project without one is unaffected.

## Not verified

No test reaches a real graph: the tests drive the client through its `opener` seam with the report shape copied from the engine. The command was not tried against a deployed engine.
