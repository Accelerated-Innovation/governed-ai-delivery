# ADR 0042: A verification run may carry the agent's self-reported run record

Status: Proposed with the PR for #305. Merging that PR accepts the contract below.

## Context

The `loop-engineering` pack has an agent write a run record after every round: the round, the state and reason codes GovKit printed, and why the work stopped. The record stayed on the developer's machine. The Product Definition Graph learned that a revision passed, and not that it took six rounds or that the agent stopped at its round limit.

The graph's package `34_engine_agent_runs` (ADR-AIG-047 there, sections 2.5 and 2.6) accepts an optional `agent_runs` list on the verification run request from contract version 3. It stores the entries with the run, labels them self-reported and changes no verification status because of one. This ADR was written against that package as merged (discovery-engine aef5c656).

Until now `CLAUDE.md` said no GovKit command reads a run record. The maintainer decided on 2026-12-09 that `verification-run build` may read one. That rule changes with this ADR.

## Decision

1. **`govkit verification-run build --run-record FILE` reads a run record.** A person names the file. There is no default path and no search. The option may be given more than once, and the records are used in the order given.
2. **It is the one reader.** No other command reads a record, and none checks that a record is true. GovKit still writes no record.
3. **The record is validated against the pack's own schema,** read from the bundled `extensions/loop-engineering/schemas/run-record.schema.json`. The schema is not copied into `governance/schemas/`. The two times are also checked to be a date and time.
4. **An unusable record stops the build with status 2.** A missing file, a link, a file that is not a regular file, a file over 1 MiB, a file that is not a document or one outside the schema. It is never read as empty. The message names where the record differs and repeats no value from it.
5. **One agent run for each feature a record names** (the graph's Q3). Each holds `feature_id`, `kind` (the record's `loop`), `agent`, `rounds` (the round number, state and reason codes of each answer for that feature), `stop` and `self_reported: true`. `started_at` is the record's, and `ended_at` is the record's `updated_at`: the record has stopped, so its last update is when the work ended.
6. **Only for a feature the run sends a result for.** Another feature is listed as `feature-not-sent`. The graph would accept an agent run for any package of the baseline; GovKit sends less, because a feature with no result to send is one whose evidence did not hold.
7. **An agent run the graph would refuse is left out, and the results are still sent.** The reasons are `not-stopped` (the graph takes a stop code and no empty one), `agent-not-accepted` (the record's schema allows a name that starts with a digit and the graph's pattern does not) and `round-repeated` (two answers for one feature under one round number). `agent_runs.CODES` is a public contract.
8. **The two totals stop the build with status 2:** more than 50 agent runs or 5 000 rounds to send in one run. So do more than 50 records in one build, GovKit's own bound: with at most 50 features in a record it keeps `agent_runs_left_out` at 2 500 entries or fewer, so leaving an agent run out never stops a build. Which record to drop is the caller's choice.
9. **Nothing else may depend on a record.** No result, reason code or exit status of `build` changes with one. Without the option the document is byte-identical to what it was: `request.agent_runs`, `agent_runs_left_out` and `summary.agent_runs` exist only when a record was given.
10. **The entry is an allowlist.** A pull request record's `check`, `pushed`, `pushes` and `limit` are not sent. The graph refuses an unknown key.
11. **`contract_version` does not change.** Every request already states 3 (ADR 0041), the version from which the graph takes agent runs.
12. **`push` sends the agent runs to a graph on version 3 or later** and removes them for an older one, saying so. It counts them in its last line. A refusal that names one key (`details.field`) or a bound (`details.budget`, `count`, `limit`) is printed as that key, or the bound with its two numbers, and nothing else from the body.

## Questions from refinement

- **Split a pull request record that names several features?** Yes, one agent run for each (the graph's Q3).
- **Send a record whose `stopped` is false?** No. The graph requires a stop code. It is left out as `not-stopped`.
- **Check reason codes against a list?** The graph checks the pattern only (its Q2). GovKit checks the record against the pack's schema, which is the closed list.

## Consequences

- A run that carries agent runs is immutable in the graph with them: a later push of the same run reference with another record is a conflict.
- A feature record and a pull request record for one feature are both sent, as the graph allows (its Q8).
- The record guide in both loop skills, the pack README, the pack's schema description and the capability pack guide now name the one reader. The pack's version is unchanged: no skill instruction changed what the agent does.

## Not verified

- No test reaches a real graph.
- No run of an agent produced the record these tests use; they use the pack's examples.
