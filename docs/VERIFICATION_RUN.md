# Verification run

`govkit verification-run build` turns a build's recorded results into a verification run for the Product Definition Graph. It writes one document and sends nothing. `govkit verification-run push` is the separate step that posts that document to the graph.

A verification run tells the graph what one build's tests and evaluations found. Each result names a scenario or a criterion and the exact revision that ran. An evaluation result also carries its measured score.

```bash
pytest --junitxml=junit.xml
govkit evidence --target . --record
govkit verification-run build --target . \
  --repository acme/invoices \
  --run-reference github:1234567890-1 \
  --build-ref https://ci.example.invalid/runs/1234567890 \
  --artifact https://ci.example.invalid/runs/1234567890/artifacts/1 \
  --output ../run.json
```

```
Verification run: 5 result(s) to send from 1 feature(s); 3 left out.
  3 left out: no-result
  2 score(s) to send; 0 sent as an outcome only.
```

**A feature whose definition changed since the baseline sends nothing, and the command exits 3.** See [A definition that changed since the baseline](#a-definition-that-changed-since-the-baseline).

The command reads every feature under `features/`, apart from starter features. It needs the target to be inside a Git repository that holds a baseline tag: without `--baseline`, the nearest `baseline/*` tag the current commit descends from. No such tag, or several equally near, is an error and exits 2. See [baseline check](BASELINE_CHECK.md#what-a-baseline-is). It opens no connection and writes nothing in the target.

Sending the document is a separate step: see [Posting the run](#posting-the-run).

## What you state

GovKit cannot observe these, so the caller gives them. Each is held to the rule the graph applies.

| Option | Meaning |
|---|---|
| `--baseline TAG` | Optional. The baseline tag to build against, in place of the nearest `baseline/*` tag behind the current commit. Only a tag is accepted, not a branch or a commit |
| `--digest-contract VERSION` | The revision digest contract version the graph indexed the baseline under: 1 or 2. The default is 2. See [the baseline's digest contract](#the-baselines-digest-contract) |
| `--repository OWNER/NAME` | The repository as the graph knows it. The document holds it in lower case, which is how the graph registers a repository |
| `--run-reference SYSTEM:RUN-ID` | The run's own name in the graph. Lowercase system, then an identifier of up to 128 characters |
| `--build-ref REF` | The CI run's identifier or address |
| `--artifact URL` | An `https://` address of this run's report. The graph stores it and never fetches it |
| `--output FILE` | A new file outside the target. Without it the document goes to standard output |

The build commit and the execution time are not options. They come from the evidence record: the commit that was checked out, and the time the record was written straight after the tests.

## The baseline's digest contract

The graph computes a scenario's revision digest under a contract version, and a baseline keeps the version it was indexed under.

| Version | A scenario's digest covers | The graph uses it for |
|---|---|---|
| 1 | The scenario's own text | A baseline indexed before the graph adopted version 2 |
| 2 | The feature's `Background`, its `Rule`'s `Background`, then the scenario's own text | Every baseline indexed since |

- **GovKit cannot read the version here.** The build opens no connection, so you state it. The default is 2.
- **Find it in the graph.** `govkit baseline publish` prints the version the graph indexed a baseline under, and `govkit baseline indexed` exits 1 with `digest-contract-differs` when it is not the one you state. See [baseline publish](BASELINE_PUBLISH.md#ask-whether-the-graph-holds-a-baseline).
- **The whole build uses it.** The working tree's digests and the tag's are both computed under the stated version, so the comparison is the one the graph makes for that baseline.
- **Under version 1 a `Background` edit is not seen,** here or in the graph. Under version 2 it changes every scenario below it: each is `revised`, and the feature sends nothing until the next baseline.
- **Under version 2 a misplaced `Background` is refused.** A feature file with a second `Background` at one level, or one after that level's first scenario, cannot be identified. See [scenario identity](EVIDENCE_REPORT.md#scenario-identity).
- **A graph on verification run contract version 3 refuses a wrong version.** The request states the version, and the graph answers `VERIFICATION_DIGEST_CONTRACT_MISMATCH` with the baseline's. `push` prints it.
- **An older graph refuses a wrong version only where it changes a digest.** Where a `Background` in the baseline's feature file governs a scenario in the run (the feature's own, or the one in that scenario's `Rule`), the graph answers `VERIFICATION_REVISION_MISMATCH` and records nothing. A scenario that no `Background` governs has the same digest under both versions, so for a run of such scenarios the graph cannot tell.
- **Stating 1 for a version 2 baseline can hide a change.** If a `Background` that governs a scenario was added since the baseline, version 1 does not see it. GovKit sends the result and the graph accepts it, for a scenario that version 2 holds as changed. Stating 2 for a version 1 baseline has no such case: the result is left out or the run is refused. Leave the setting unset unless the graph reports version 1 for the baseline.
- **A new baseline is version 2.** The pipeline template builds under version 2 only. For a baseline the graph indexed under version 1, tag and publish a new baseline. Scenarios under a `Background` then show as `stale` in the graph once, because their digests changed.

The document states the version it was built under as `revision_digest_contract_version`, and so does `request`.

## What the document holds

The document is `govkit.verification-run` (`governance/schemas/verification-run.schema.json`).

- **`request`** is the body the graph accepts, and the only part that may be sent. It holds the facts above and, for each result, the identifier, the revision digest, the kind (`test` or `evaluation`) and the outcome (`passed`, `failed`, `skipped` or `error`). An evaluation result may also hold a `measurement`: see [Scores](#scores). The request is null when no result can be sent. It also states its definition: see [The stated definition](#the-stated-definition).
- **`contract_version`** is the lowest verification run contract version of the graph that accepts the request. Every request states its definition, so it is 3. A document with no request states 1.
- **`left_out`** lists what is not in the request, with a reason. An entry without an identifier covers a whole feature.
- **`scores_left_out`** lists results that are in the request with an outcome and no score, with a reason.
- **`drift`** lists every scenario and criterion added, revised or removed since the baseline tag, by identifier. A feature named there sent nothing.
- **`features`** lists every feature that was read, with how many of its results are sent and left out.
- **`summary`** counts results, scores, reasons and what the definition states.
- **`agent_runs_left_out`** and `summary.agent_runs` are present only when a run record was given: see [Agent runs](#agent-runs).

The request holds no scenario title, file path or failure message. A failure's detail stays at the artifact link.

## The stated definition

A graph on verification run contract version 3 requires every run to state the definition it was built against, and refuses the whole run when that differs from the baseline it indexed.

- **`request.definition`** lists each feature the results report, by its folder name, with every scenario and criterion the feature holds: the identifier, the kind and the revision digest. A requirement with no result is stated too.
- **`request.revision_digest_contract_version`** is the version those digests were computed under.
- **Only a feature with a result to send is stated.** The graph refuses a stated feature that has no result, and a reported feature that is not stated.
- **It holds references only.** No title, step or file text.
- **A statement that is not the baseline's is never built.** `build` already withholds a feature that drifted. A feature whose report differs from the baseline tag in any other way sends nothing and is left out as `definition-changed`.
- **At most 5 000 requirements** are stated in one run, which is the graph's limit. More stops the build with status 2.
- **It is your checkout's word.** The graph compares the statement with what it indexed. Nothing shows the graph that the build held it.

## Scores

The graph accepts one measurement on a result: a metric, a value, a unit and, when known, a sample size. Where the criterion declares a target, the graph compares the value itself and refuses the whole run if the outcome disagrees.

GovKit sends the measurement of an evaluation result when all of these hold:

- The outcome is `passed` or `failed`. The graph takes no measurement with `skipped` or `error`.
- The evaluation results files hold exactly one measurement for the criterion.
- The measurement is inside the graph's bounds, as the table below lists them.

Any other score is not sent. The result still travels with its outcome, and the document lists it in `scores_left_out`.

| Reason | Meaning | What to do |
|---|---|---|
| `several-measurements` | The results files hold more than one measurement for the criterion. The graph takes one, and GovKit does not choose | Write one measurement for each criterion |
| `metric-or-unit-not-stated` | The measurement states no `metric` or no `unit` | State both in the results file |
| `metric-not-accepted` | The metric is not a lowercase name of 3 to 64 letters, digits and underscores that starts with a letter | Rename the metric, in the target as well if the criterion declares one |
| `currency-not-stated` | The unit is `currency`. The graph requires a currency code with it, and the results file has no field for one | None yet. The score is not sent |
| `value-not-accepted` | A duration or a count below zero, a count that is not a whole number, or a value too large to be a number | Check the evaluation's output |

- **The outcome is GovKit's and the comparison is the graph's.** GovKit compares a value with a target by the graph's rule, so the two agree. If they do not, the graph answers `VERIFICATION_OUTCOME_CONTRADICTS_TARGET` and records nothing.
- **A criterion without a target can still send a score.** The graph stores it and compares it with nothing.
- **A test result carries no score.**
- **A score is the project's data.** The metric name and the value leave the repository when the run is posted. Nothing else from the results file does.

## Agent runs

An agent that works in rounds can keep a run record: the rounds it took on a feature, the state and reason codes GovKit printed each time, and why it stopped. The `loop-engineering` pack describes the record and ships its schema. `build` can send that record's codes and counts beside the results, so the graph shows what a passing revision cost.

```bash
govkit verification-run build ... --run-record ../feature-run.json --run-record ../pull-request-run.json
```

- **A person names the file.** There is no default path and nothing is searched for. The option may be given more than once; the records are sent in the order given.
- **One agent run for each feature a record names.** A record that names several features is split. Each agent run holds the rounds that answered its feature: the round number, the state and the reason codes. It also holds the record's kind (`feature` or `pull-request`), the agent's name, the stop code and, when the record has them, the start time and the time of its last update as the end.
- **Only for a feature the run sends a result for.** Any other feature the record names is listed in `agent_runs_left_out` as `feature-not-sent`.
- **Codes, counts and times only.** The record holds no free text and none is added. A pull request record's check results and push count are not sent.
- **It is self-reported and never evidence.** GovKit does not check that a record is true. No result, reason or exit status of `build` depends on one, and the graph changes no verification status because of one.
- **An unusable record stops the build** with status 2: a file that is missing, a link, over 1 MiB, not a document or outside the pack's schema. It is never read as empty. The message names where the record differs and repeats no value from it.
- **Without the option nothing changes.** The document holds no `agent_runs` key at all.

| Reason in `agent_runs_left_out` | Meaning |
|---|---|
| `feature-not-sent` | The run sends no result for the feature, so there is nothing to carry its agent run |
| `not-stopped` | The record's `stopped` is false. The graph takes a stop code and no empty one |
| `agent-not-accepted` | The agent's name does not start with a letter, which the graph requires |
| `round-repeated` | Two answers for the feature carry the same round number. The graph refuses the whole run for that |

The graph accepts at most 50 agent runs and 5 000 rounds in one run. More than that to send stops the build with status 2, and so do more than 50 records in one build: give fewer records. Leaving an agent run out never stops a build.

## A definition that changed since the baseline

Results are recorded against the baseline's definition. When a feature's `acceptance.feature` or `eval_criteria.yaml` differs from the baseline tag, the baseline no longer describes what was built, so `build` treats the feature as drifted:

- **Every feature is compared,** whether or not it has results. A scenario added since the baseline may have no test yet, and no result would name it.
- **The comparison is by identifier and revision digest,** under the stated revision digest contract version. It is the comparison of [`govkit baseline check`](BASELINE_CHECK.md). A comment or a reordering is not a change.
- **A drifted feature sends nothing.** It is left out whole with `definition-changed`, and `drift` lists each requirement as `added`, `revised` or `removed`. The list holds identifiers and codes, never a step or a title.
- **A feature that is new since the baseline is drift,** and so is one the baseline holds and the tree does not.
- **The command exits 3,** even when other features were built. Their results are still in `request`.
- **What to do:** a person tags a new baseline, the graph indexes it, and the build runs against it. GovKit creates no tag.

```
Verification run: 5 result(s) to send from 2 feature(s); 1 left out.
  1 left out: definition-changed
1 feature(s) changed since the baseline baseline/2026-12-05 and send nothing:
  08_refunds: 2 added, 1 revised
A definition that changed after the baseline needs a new baseline before its results are sent. A person tags it; GovKit creates no tag.
```

The check does not judge the change. Any difference is drift, whether it strengthens or weakens the feature. A side that cannot be read is not drift: the feature keeps `feature-unreadable` or `baseline-unreadable`.

## Why a result is left out

The graph refuses a whole run when one result names a scenario or criterion that its baseline does not hold, or holds at another revision. GovKit therefore compares each feature with the baseline tag in your checkout first.

| Reason | Meaning | What to do |
|---|---|---|
| `no-result` | The scenario or criterion has no result: it is missing or owed | Run the test or the evaluation |
| `definition-changed` | The feature's scenarios or criteria differ from the baseline tag. The whole feature is left out | A person tags a new baseline. See the section above |
| `not-in-baseline` | The baseline tag does not hold this scenario or criterion | `build` now reports this as `definition-changed`. The code remains for a caller of the projection |
| `revision-changed` | The baseline holds it with different text | The same |
| `results-not-current` | The results are stale, unrecorded or cannot be checked | Run the tests and `govkit evidence --record` again |
| `tree-not-clean` | The results were recorded from a tree with uncommitted changes | Commit, then run the tests and record again |
| `skips-unmarked` | A result file counts skipped tests it does not mark, so a pass cannot be told from a skip | Make the runner mark skipped tests |
| `feature-unreadable` | The feature's report ended in an error before its results were checked | Run `govkit evidence --feature` for the detail |
| `baseline-unreadable` | The feature's files at the baseline cannot be identified, or are not regular files | Check the tagged files |

A criterion's revision is the digest of the whole `eval_criteria.yaml`. Editing any part of that file changes the revision of every criterion in it.

In the graph, a scenario that was left out shows as `unverified`, or as `stale` when an earlier revision has results.

## Exit status of `build`

| Status | Meaning |
|---|---|
| 0 | A request was built |
| 1 | Nothing can be sent. The document is still written, with `request` null |
| 2 | The run could not start: a stated fact was refused, the tag does not exist, or the output could not be written |
| 3 | A feature's definition changed since the baseline. The document is still written; `request` holds the other features' results, or is null |

Status 3 comes before 0 and 1. Posting a document built with status 3 sends only the features that did not drift; the pipeline templates do not post it.

## Posting the run

```bash
export GOVKIT_PDG_URL=https://graph.example.invalid
export GOVKIT_PDG_SERVICE_CLIENT_ID=...
export GOVKIT_PDG_SERVICE_CLIENT_SECRET=...
govkit verification-run push --run ../run.json
```

```
The graph recorded run github:1234567890-1 with 3 result(s).
```

The command validates the document again and posts its `request`, and nothing else, to `/v1/verification-runs` under the graph's address.

A request that states its definition needs a graph on verification run contract version 3, and one that holds a score needs version 2. So the command first reads the graph's `/health`, which needs no token and is sent none.

- **Version 3 or later:** the request is posted as built.
- **Version 2:** the request is posted without `definition`, `revision_digest_contract_version` and `agent_runs`, and the command says so. A graph before version 3 refuses a request that holds them. `build` has already compared the definition with the baseline tag.
- **Version 1, or a body that states no version:** the request is also posted without its measurements.
- **No usable answer:** nothing is posted and the status is 3.

A request built by an earlier GovKit, with no score and no stated definition, is posted without that read. A graph on version 3 refuses it: build the run again.

A refusal that names the agent runs, such as `VERIFICATION_INVALID` with `agent_runs.stop` or `PAYLOAD_TOO_LARGE` with a bound, is printed with that key and, for a bound, its two numbers. To send the results alone, build the run again without `--run-record`.

The graph can change version while it is being released. If its refusal states another version than `/health` reported, the command says so: push the same run again. It does not retry by itself.

- **The address and the credential come from the environment.** Neither is read from the repository or an option. An address from the repository, with a credential from the environment, would let a change send the credential anywhere.
- **The credential is for the `service` role.** The graph accepts a run only from that role. These settings are separate from `GOVKIT_PDG_TOKEN`, the read-only credential of the authority gate, so a pull request job never holds a credential that can write.
- **The address must be plain `https://`.** A redirect is not followed.
- **A run is immutable in the graph.** Decide before you post. A run posted without its scores cannot gain them later under the same run reference.

| Status | Meaning |
|---|---|
| 0 | The graph recorded the run, already held the same run, or there was nothing to send |
| 1 | The graph refused the run, or the identity provider refused the sign-in. Nothing was recorded |
| 2 | The push could not start: the file is not a verification-run document, or the address or a credential setting is missing or unusable. Nothing was sent |
| 3 | The graph or the identity provider gave no usable answer: an outage, a timeout, a redirect, or a body that is not its published answer. When the post itself went unanswered, whether the run was recorded is not known; posting the same run again is safe. When `/health` or the sign-in went unanswered, nothing was posted |

A document with nothing to send passes without an address or a credential, because nothing is sent.

### Signing in

A graph behind an identity provider accepts tokens that live an hour at most, so a token stored with a pipeline is dead by the next build. Give the command a client identifier and secret instead, and each run exchanges them for a fresh token. The exchange is the OAuth 2.0 client credentials grant. Nothing is specific to one identity provider.

| Setting | Meaning |
|---|---|
| `GOVKIT_PDG_SERVICE_CLIENT_ID` | The identifier of a client your identity provider gives the `service` role |
| `GOVKIT_PDG_SERVICE_CLIENT_SECRET` | That client's secret |
| `GOVKIT_PDG_TOKEN_URL` | Optional. The identity provider's token address, `https://` only. The secret is sent there without the issuer check |
| `GOVKIT_PDG_SCOPE` | Optional. A scope to ask for, when your identity provider requires one |
| `GOVKIT_PDG_SERVICE_TOKEN` | A token to use as given, in place of the client identifier and secret |

- **The token address is found, not configured.** The graph publishes its issuer at `/.well-known/oauth-protected-resource/mcp`, and the issuer publishes its token address. Neither read is sent a credential.
- **A discovered token address must be the issuer's.** A discovered token address that is not `https://`, or not on the issuer's own origin, is not used and nothing is sent.
- **Set `GOVKIT_PDG_TOKEN_URL` when discovery cannot work:** the issuer publishes no metadata, its token address is on another origin, or the graph names several issuers.
- **A stated token address is trusted as you state it.** With `GOVKIT_PDG_TOKEN_URL` set, nothing is discovered and the issuer-origin check does not run: the client secret is sent to that `https://` address, exactly as written. Set it only to an address you trust.
- **A stated token address gets HTTP Basic.** The client is sent in the `Authorization` header (`client_secret_basic`). An identity provider that accepts the client only in the request body (`client_secret_post`) refuses it; use discovery for that provider, or give a token directly.
- **Set a token or the client, not both.** With both set, the command stops with status 2.
- **The sign-in happens just before the post,** after `/health` when that is read. The token is kept in memory for the run and written nowhere.
- **A refused sign-in prints the status and a standard error code,** such as `401 invalid_client`, and nothing else from the answer.
- **A graph with no identity provider publishes no metadata.** The command stops with status 2. Give a token directly.

When the graph refuses a run, the command prints the status, the graph's reason code and the identifiers or keys the graph named. It prints no other text from the response. A code or a name that holds anything but letters, digits and `_ . # : / -`, or that could start a CI log command, is not printed.

| Reason code | Meaning |
|---|---|
| `REQUIREMENT_NOT_FOUND` | The graph's baseline does not hold a named scenario or criterion. Your tag and the graph's index differ |
| `VERIFICATION_REVISION_MISMATCH` | The graph holds it at another revision. The command also names the digest contract version the run was built under: check it against the baseline's |
| `VERIFICATION_RUN_CONFLICT` | A different run is stored under this run reference. A correction needs a new reference |
| `VERIFICATION_DEFINITION_DRIFT` | The stated definition is not the one the graph indexed for the baseline. Each feature is named with how many identifiers it added, revised and retired. Your tag and the graph's index differ: a person runs [`govkit baseline publish`](BASELINE_PUBLISH.md), or tags a new baseline |
| `VERIFICATION_DIGEST_CONTRACT_MISMATCH` | The run was built under another revision digest contract version than the baseline's. The command names the baseline's: build again with `--digest-contract` |
| `VERIFICATION_INVALID`, `REQUEST_INVALID` | The graph's rules for the request differ from the copy GovKit holds. The fields the graph names are printed. A run built before the definition was stated is refused this way by a graph on version 3, naming `definition`: build it again |
| `VERIFICATION_MEASUREMENT_MISMATCH` | A score's metric or unit is not the one the graph holds as the criterion's target |
| `VERIFICATION_OUTCOME_CONTRADICTS_TARGET` | A passed or failed outcome disagrees with the graph's own comparison of the score and the target |
| `PAYLOAD_TOO_LARGE` | Over the graph's limit of results |
| `INVALID_TOKEN`, `INSUFFICIENT_SCOPE` | The token is not valid, or does not have the `service` role |

## In CI

`ci/github/verification-run.yml` and `ci/azure/verification-run.yml` run the tests, record, build, ask the graph about the baseline and post. Copy one only if you have a Product Definition Graph. It is not a gate.

- It runs on pushes to the default branch only. A pull request build would record results for code that may never merge.
- If your default branch is not `main`, replace `main` in the file with its name before you enable the job.
- A build that is not a push to that branch is skipped. On Azure this includes a pull request build started by a branch policy, and a manual run. On GitHub the job also checks that the branch is the repository's default.
- It is skipped until `GOVKIT_GRAPH_REPOSITORY` is set.
- No setting names the baseline. The build reads the nearest `baseline/*` tag the commit descends from. A repository with no such tag fails the build step.
- Before it posts, the last step runs `govkit baseline indexed`. A baseline the graph does not hold at the same commit, complete and under version 2, fails the job and nothing is posted. Publishing the baseline is the separate `baseline.yml`: see [baseline publish](BASELINE_PUBLISH.md#in-ci).
- Only the last step receives a credential. On GitHub, with `GOVKIT_PDG_AUDIENCE` set, it is the job's own identity token and no secret is stored. Otherwise, and on Azure, it is the client identifier and secret. No token is stored.
- Failing tests do not stop the run: a failed result is still a result.
- Nothing to send passes with a notice, and the graph is not asked anything.
- A refusal, a refused sign-in or a wrong setting fails the job.
- No usable answer from the graph passes with a warning. If the question about the baseline got no answer, nothing is sent for that build. If the post got none, the graph may have recorded the run. Run the job again in either case. A rerun is a new attempt, so it posts a new run under a new reference, and a run the graph already recorded stays. The graph being away does not stop a build.
- A definition that changed since the baseline fails the build step, and nothing is posted: the step sets the run aside as `verification-run.not-posted.json`, so the post step finds none. The job summary names the features.

| Setting | Kind | Meaning |
|---|---|---|
| `GOVKIT_GRAPH_REPOSITORY` | variable | The repository as the graph knows it, as owner/name. The job is skipped until it is set |
| `GOVKIT_PDG_URL` | secret | The graph's address |
| `GOVKIT_PDG_AUDIENCE` | variable | GitHub only. The audience the graph expects in a pipeline's identity token. When it is set, the client settings below are not used |
| `GOVKIT_PDG_SERVICE_CLIENT_ID` | secret | The identifier of a client with the `service` role |
| `GOVKIT_PDG_SERVICE_CLIENT_SECRET` | secret | That client's secret |
| `GOVKIT_PDG_TOKEN_URL` | variable | Optional. The identity provider's token address |
| `GOVKIT_PDG_SCOPE` | variable | Optional. A scope to ask for |

The run reference is the provider's run identifier and attempt, such as `github:1234567890-1`. Re-running the same attempt posts the same run. A new attempt after a new test run posts a new one.

## Building twice

Two builds from the same record give the same document, because the commit and the time come from the record. The graph answers an identical re-send with the stored run, and a different run under the same reference with a conflict. A correction is a new run with a new reference.

## What this does not show

- **It is not proof that tests ran.** The request is a projection of result files that an evidence record ties to a commit. See [feature evidence report](EVIDENCE_REPORT.md).
- **The graph still decides.** GovKit reads the baseline from the tag in your checkout. What the graph indexed is its own record, and it may refuse the run.
- **The build states the baseline's digest contract version and does not read it.** `govkit baseline indexed` is the separate step that compares it with the graph's.
- **Not every score is sent.** See [Scores](#scores). A score in the `currency` unit is never sent, and a test result carries none.
- **A sent score is not authenticated.** It is the value a results file states. The graph checks it against the target, not where it came from.
- **Data-form criteria are not sent.** They are not compared, as in the evidence report.
- **The limits are the graph's.** A run holds at most 5,000 results, and a commit must be a 40-character SHA-1 name. A run over either limit is refused with status 2.

The rules for the request are copied from `discovery-engine`. There is no published schema to validate against yet. The digest rules are the engine's published revision digest contract, and its fixture set is copied into GovKit's tests.

- **No run against a real graph is part of GovKit's tests.** The post is tested against a stand-in. The templates have not run on GitHub Actions or Azure Pipelines.

See [ADR 0031](../plans/decisions/0031-verification-run-document.md), [ADR 0032](../plans/decisions/0032-verification-run-push.md), [ADR 0034](../plans/decisions/0034-revision-digest-contract-versions.md), [ADR 0035](../plans/decisions/0035-verification-run-measurements.md), [ADR 0036](../plans/decisions/0036-graph-transport-and-sign-in.md) and [ADR 0044](../plans/decisions/0044-unattended-baseline-pipeline.md).
