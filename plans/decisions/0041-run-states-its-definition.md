# ADR 0041: A verification run states the definition it was built against

Status: Proposed with the PR for #313. Merging that PR accepts the contract below.

## Context

A verification run carried results only. The Product Definition Graph could not see a requirement that exists at the build commit and not in the baseline, so a client that did not make GovKit's own comparison (ADR 0038) could post results against a definition the baseline does not hold.

The graph's package `37_engine_run_definition` (ADR-AIG-047 there) raises its verification run contract to version 3. From that version every request states `definition` and `revision_digest_contract_version`. The graph compares the statement with its baseline and refuses the whole run when they differ. It checks the statement and does not store it. Version 3 has no older path: a request without the two fields is refused.

This ADR was written against the graph's branch `feat/37-contract-version-3`, increments 1 to 3, before that branch merged. The graph's plan merges its increment 3 only once GovKit can state a definition.

## Decision

1. **Every request states its definition.** For each feature that sends a result, `request.definition` holds the feature's folder name as `feature_id` and every scenario and criterion the feature holds: `requirement_id`, `kind` and `revision_digest`. A requirement with no result is stated.
2. **The statement comes from the evidence report,** which already lists every scenario and criterion of the feature with the digest the working tree gave it. No file is read a second time.
3. **Only a feature with a result to send is stated.** The graph refuses a stated feature with no result and a reported feature that is not stated.
4. **`request.revision_digest_contract_version` is the version the caller stated** with `--digest-contract`, which every digest in the request was computed under.
5. **A statement that is not the baseline's is never built.** In `project`, a feature with results to send whose stated definition differs from the baseline index sends nothing and is left out as `definition-changed`. `build` reaches this only through `drift` (ADR 0038); the rule keeps the pure function from building a request the graph would refuse whole.
6. **At most 5 000 requirements are stated in one run** (`DEFINITION_BUDGET`, the graph's bound). More stops the build with status 2, as more than 5 000 results does.
7. **`contract_version` is 3 for every document with a request,** and 1 for a document with none. `CONTRACT_VERSION` is 3.
8. **`push` reads `/health` for a request that states its definition,** as it does for one with a score. For a graph before version 3 it posts the request without `definition` and `revision_digest_contract_version`, and says so. For a graph on version 1 it also removes the measurements. These two removals are the only changes `push` makes.
9. **`push` does not retry.** When a refusal states another contract version than `/health` reported, the command says the graph may be between two releases and that the same run can be pushed again.
10. **A refusal about the definition is read as data.** `VERIFICATION_DEFINITION_DRIFT` prints each feature's name with three counts and never an identifier it lists beyond the existing bound. `VERIFICATION_DIGEST_CONTRACT_MISMATCH` prints the baseline's version. `VERIFICATION_INVALID` prints the field names.

## Questions from refinement

- **For a graph on an older contract version, drop the statement or refuse to send?** Drop it. Production runs version 2 until the graph's packages 37 and 34 are dispatched together, and a version 2 graph refuses a request that holds the two fields. Nothing is skipped: `build` compared the definition with the baseline tag before the request existed. The maintainer has not confirmed this choice; it is the one that keeps today's pipelines working.
- **Bounds on the statement.** The graph's: 5 000 requirements across the run.
- **Built together with #305?** No. Agent runs (#305) wait for the graph's package 34, which has a plan and no code. The graph adds `agent_runs` at the same contract version, so no second version change follows.

## Alternatives considered

- **State the baseline index instead of the report's.** The two are equal for any feature that sends a result. The report is what the build held, which is what the graph asks for.
- **Refuse locally a document with no stated definition when the graph is on version 3.** The graph's refusal already names the missing fields, and `push` adds what to do. A local rule would be a second copy of the graph's.
- **Retry during a rolling deploy.** The graph's plan names it as GovKit's follow-up (its N9). `pdg_transport` forbids a retry (ADR 0036), and changing that is a separate decision. This ADR prints what happened and leaves the second push to the caller.
- **Make the two fields required in the document schema.** A document built by an earlier version must still be read, and `push` removes the fields for an older graph.

## Consequences

- **A changed request.** Every built request holds two new keys, and `contract_version` is 3 where it was 1 or 2. The changelog says so.
- **`push` now reads `/health` for every newly built request,** not only for one with a score. A graph whose health route does not answer gets nothing (status 3).
- **A graph on version 3 refuses a document built by an earlier GovKit.** Build the run again.
- **A graph on version 3 refuses a wrong `--digest-contract` in every case,** where an older graph refused it only where it changed a digest.
- The request is still an allowlist: identifiers, kinds and digests. The statement adds no title, path or text.
- The pipeline templates need no change beyond their description of what is sent.
- The bundled examples change: the first states eight requirements for five results.

## Not verified

- No test reaches a real graph. The contract was read from the graph's branch before it merged; if that branch changes, this follows.
- The templates have not run on either provider.
- The retry the graph's plan asks of GovKit during a rolling deploy is not built.
