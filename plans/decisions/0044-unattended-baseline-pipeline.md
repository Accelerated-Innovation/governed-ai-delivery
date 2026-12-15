# ADR 0044: The pipeline templates need no person to name the baseline or store a token

Status: Proposed with the PR for #312. Merging that PR accepts the contract below.

## Context

`verification-run.yml` read the baseline from a variable, `GOVKIT_BASELINE_TAG`, and its digest contract version from another. A person had to move both whenever a new baseline was indexed. A variable left behind sent less than it should, and a wrong version could hide a change (ADR 0034). No template published a baseline.

Three engine packages changed what a pipeline can do. This ADR was written against them as merged (discovery-engine 9d523d4b):

- `38_engine_baseline_ancestry`: the graph refuses a new tag whose commit is not the latest baseline's or a descendant of it (`409 BASELINE_NOT_DESCENDANT`, naming the latest tag).
- `39_engine_repository_bound_service`: a `service` credential is bound to one repository; `GET /v1/baselines` lists a repository's baselines with each one's commit, digest contract version and whether it is partial; the ingest report states the version.
- `40_engine_pipeline_identity`: the graph accepts a GitHub Actions job's own identity token as a `service` credential for the job's repository. It takes a baseline only from a job that ran on that tag, and a run only from the default branch.

The maintainer decided on 2026-12-15 to use the job's own identity token on GitHub, with publishing in a workflow of its own that the tag push starts, and to have `verification-run.yml` check that the tag is indexed and not publish it.

## Decision

1. **`verification-run build --baseline` is optional.** Without it the baseline is the nearest `baseline/*` tag the current commit descends from, through `baseline_tag.resolve` (ADR 0037). No tag, or several equally near, exits 2. A stated tag behaves as before.
2. **`govkit baseline indexed` asks whether the graph holds a baseline as the clone does.** It reads `GET /v1/baselines` for the repository, at most 10 pages of 100 (when the graph lists more and the tag is not among those read, that is no usable answer), and compares one entry: the tag's commit with the local tag's, the digest contract version with the stated one (default 2), and that it is not partial. Exit 0 holds, 1 does not or was refused, 2 could not start, 3 no usable answer. The codes `not-indexed`, `commit-differs`, `digest-contract-differs` and `partial` are a public contract.
3. **It uses the write credential.** `pdg_signin.SERVICE`, never the read-only `GOVKIT_PDG_TOKEN`: the pipeline that posts the run is the caller, and the graph lets a bound `service` credential read its own repository's baselines. It sends the repository's name in lower case and nothing else.
4. **`baseline_index.py` is a second module in the baseline group that opens a connection,** through `pdg_transport` only. `baseline check` stays offline.
5. **`publish` prints the digest contract version when the report states it,** and names the latest baseline on `BASELINE_NOT_DESCENDANT`. A report with a version outside 1 and 2 is no usable answer.
6. **`verification-run.yml` names no baseline.** `GOVKIT_BASELINE_TAG` and `GOVKIT_BASELINE_DIGEST_CONTRACT` are removed. The build runs with neither option, so it is built under version 2 against the tag Git gives. The job is skipped until `GOVKIT_GRAPH_REPOSITORY` is set; on GitHub the repository's own name is no longer a default.
7. **The post step asks before it posts.** It runs `baseline indexed`, then `push`. A baseline the graph does not hold as the clone does fails the job with nothing posted. The check is in the post step so that one step holds a credential, and the version is compared inside the command so that no value passes between steps.
8. **No usable answer passes with a warning** (plan decision D17), from either command. From `indexed`, nothing is sent for that build; from `push`, the graph may have recorded the run, and the warning says so. A refusal, a refused sign-in or a wrong setting still fails the job. Nothing to send asks the graph nothing.
9. **`baseline.yml` is new, for both providers.** A pushed `baseline/*` tag starts it, and it runs `baseline publish` for the tag the job ran on. It refuses any other ref with status 2. It is not a gate and is in no manifest.
10. **No template creates a tag.** #312 asked for a job that tags the commit on merge. It was not built: GovKit creates no tag (ADR 0037), a tag pushed with a workflow's own `GITHUB_TOKEN` starts no workflow, and the graph takes a baseline only from a job that ran on the tag. A person tags; the push publishes.
11. **On GitHub the credential can be the job's own identity token.** With the variable `GOVKIT_PDG_AUDIENCE` set, the step asks GitHub's token endpoint for a token with that audience, masks it, and hands it to GovKit as `GOVKIT_PDG_SERVICE_TOKEN` for that step only, with the client identifier and secret removed. Nothing is stored. The workflow gains `id-token: write`.
12. **The request for that token is in the template, not in the CLI.** `pdg_signin.py` stays standards only, with no branch for one provider (ADR 0036). The same script ships in the Azure file, where the endpoint's variables are never set and it does nothing.
13. **Azure signs in with a client identifier and secret,** as before. The graph takes a pipeline's own identity token from GitHub Actions only.

## Consequences

- A project that set `GOVKIT_BASELINE_TAG` must set `GOVKIT_GRAPH_REPOSITORY` instead and have a `baseline/*` tag. A tag of another name is no longer usable from the template; `build --baseline` still accepts one.
- A baseline the graph indexed under digest contract version 1 cannot be used from the template. The fix is a new baseline. The graph is not public yet, so no such baseline is expected.
- The run's build step fails in a repository with no `baseline/*` tag. Before, the job was skipped until the variable was set; now the skip is the repository variable.
- Whoever can push a `baseline/*` tag decides what the graph indexes. The template says to restrict it and cannot enforce it.
- A build whose baseline is not yet indexed fails until `baseline.yml` has run for the tag. The two workflows are not ordered against each other.

## Not verified

- No test reaches a real graph, a Git host or GitHub's token endpoint. The token request is tested with a stand-in `curl`.
- Neither template has run on its provider. The trigger on a pushed tag, the `id-token` permission and the masking were not seen working.
- That the graph accepts the job token as built here was read from the engine's code, not tried.
- `baseline indexed` was not tried against a deployed graph.
