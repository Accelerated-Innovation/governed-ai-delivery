# ADR 0038: A verification run build stops when a definition changed since the baseline

Status: Proposed with the PR for #306. Merging that PR accepts the contract below.

## Context

`govkit verification-run build` compared each result with the baseline tag and left out a result the tag did not hold (`not-in-baseline`) or held at another revision (`revision-changed`). It listed them and exited 0 when anything was built (ADR 0031).

On 2026-12-09 planning added scenarios to a feature after its baseline. The build was pushed against that baseline, the graph recorded every sent result as passed, and nothing stopped or flagged it. A scenario added since the baseline with no bound test was not even in the left-out list, because the build started from results and not from the definition.

ADR 0037 added one comparer for a feature's definition against its baseline. The maintainer's plan (`plans/BASELINE_AND_CONTRACT_PLAN.md`, sections 5.3 and 5.5) decides that `build` withholds a drifted feature whole and exits non-zero.

## Decision

1. **`build` compares every feature's definition with the baseline tag,** with `baseline_drift.py`, under the revision digest contract version already stated. Every feature under `features/` and every feature the tag holds is compared, whether or not it has a result.
2. **A drifted feature sends nothing.** It is left out whole with the new reason `definition-changed`. The definition is judged before the results.
3. **The document gains `drift`:** each requirement added, revised or removed, with its feature, identifier and kind. `summary.drift` counts the features and the changes. Both hold identifiers and codes only.
4. **`build` exits 3 when any feature drifted,** whatever else was built. The document is still written, and `request` holds the results of the features that did not drift.
5. **The pipeline templates do not post such a run.** The build step fails, sets the run aside as `verification-run.not-posted.json` and reports an error; the post step then finds no run.
6. **A side that cannot be read is not drift.** The feature keeps `feature-unreadable` or `baseline-unreadable` and the earlier exit status.
7. **The baseline is still the tag the caller states.** Deriving it in the pipeline is #312.

## Questions from refinement

- **By default, not behind an option.** A push against a stale baseline is the failure the run exists to prevent.
- **A revised scenario stops the build too,** as an added or a removed one does. The plan withholds a drifted feature whole; one rule is easier to state than three.
- **`definition_change.py` is not reused.** It reads digest contract version 1 on purpose and compares with `--base` (ADR 0026).
- **The NFR file is not compared.** It has no identifiers (ADR 0037).

## Alternatives considered

- **Leave out the changed results and send the rest of the feature.** That is the earlier behavior. The graph then shows a feature as verified against a definition the team has left, and an added scenario with no test is invisible.
- **Exit 1 for drift.** Status 1 means nothing can be sent, and the templates pass on it with a notice. Drift must fail the job.
- **Write no document on drift.** A person then cannot see what changed or what the other features would send.
- **Null the whole request on drift.** One feature's edit would hold back every other feature's results from anyone who posts by hand, with no gain: the templates already post nothing.

## Consequences

- **A changed public contract.** `build` exited 0 for a run with a changed scenario; it now exits 3, and that feature's other results are no longer sent. The changelog says so. Exit statuses, `CODES` and `DRIFT_CODES` are added to, never renamed.
- `not-in-baseline` and `revision-changed` stay in `CODES`. `build` no longer produces them, because the whole feature is left out first; a caller of `project` without drift still can.
- A new feature sends nothing until a baseline holds it.
- A change to `eval_criteria.yaml` revises every criterion in it, so any edit to that file withholds the feature.
- A document written before this change has no `drift` and no count for `definition-changed`; the schema still accepts it.
- The bundled example now equals its baseline, and a second example shows drift.
- Posting by hand a document built with status 3 sends the features that did not drift. The command does not prevent it; the document says what it holds.

## Not verified

The templates have not run on either provider. `tests/test_verification_run_template.py` runs each template's own scripts locally.
