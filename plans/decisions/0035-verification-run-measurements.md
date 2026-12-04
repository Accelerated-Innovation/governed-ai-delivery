# ADR 0035: A verification run carries the measured score

Status: Proposed with the PR for #299. Merging that PR accepts the contract below.

## Context

A verification run held outcomes only (ADR 0031). The evidence report already compares a criterion with a measured value (ADR 0023), but the value reached the Product Definition Graph by no route.

On 2026-12-02 the engine put verification-run contract version 2 into production (discovery-engine#303, its ADR-AIG-045):

- **A result may carry one `measurement`:** metric, value, unit, an optional sample size, and a currency code with the `currency` unit.
- **The engine compares it.** Where the criterion declares a target, the metric and unit must equal the target's, and `passed` must be exactly "the value meets the target". Otherwise the whole run is refused.
- **A result without a measurement is accepted,** even when its criterion declares a target.
- **A measurement outside the bounds, or on a `skipped` or `error` result, refuses the whole run.**
- **`/health` reports `verification_run_contract_version`,** with no token. A body without the field means version 1, and version 1 refuses a request that holds a measurement.

The maintainer decided on 2026-12-04:

- `push` asks `/health`. `build` stays offline and there is no setting.
- Several measurements for one criterion: the outcome is sent without a score.
- A score the graph would not accept: the outcome is sent without it, with a reason. A currency code in the results file waits for a criterion that needs it.

## Decision

1. **`build` adds the measurement to an evaluation result** that passed or failed, when the results files hold exactly one measurement for the criterion and it is inside the engine's bounds. It sends the metric, the value, the unit and the sample size when stated. It sends nothing else from the results file.
2. **Any other score travels as an outcome only.** The document lists the requirement in `scores_left_out` with one of `several-measurements`, `metric-or-unit-not-stated`, `metric-not-accepted`, `currency-not-stated` or `value-not-accepted`. `SCORE_CODES` is a public contract.
3. **The bounds are copied from the engine** (`measurement_violation` in `findings.py`): the metric pattern, a finite value, no negative duration or count, a whole count.
4. **The outcome is not recomputed.** `criterion_identity` already mirrors the engine's comparison, pinned by a copied fixture, and the evidence report refuses a measurement whose metric or unit differs from the target's. A result that is sent with a score therefore agrees with the engine's own comparison.
5. **The document states the lowest contract version that accepts its request** as `contract_version`: 2 when a result carries a measurement, otherwise 1.
6. **`push` reads `/health` before it posts a version 2 request,** without the token. Where the graph reports version 1 or no version, it posts the request without its measurements and says so. Where `/health` gives no usable answer, it posts nothing and exits 3.
7. **A request without a score is posted as before,** with no read.

## Alternatives considered

- **A stated setting, as for the digest contract.** A person would maintain one more number, and a wrong one refuses every run. Here the engine publishes the number to anyone, so nothing has to be stated.
- **Always send scores.** An older or self-hosted graph would refuse every run until it was upgraded.
- **`build` asks the graph.** The build would no longer be offline, and the answer could change before the post.
- **Refuse to post when the graph is on version 1.** The outcomes are still true and the graph accepts them. Failing the job would hold them back for a number the graph cannot store.
- **Send the measurement that decided the outcome when there are several.** The graph would hold one number with no sign that others existed.
- **Leave a result out when its score cannot be sent.** A gap in a results file would hide a real pass or failure.
- **Add a currency code to the results file now.** No criterion needs it yet, and it changes two schemas and their examples.

## Consequences

- The metric name and the measured value now leave the repository when a run is posted. The request is still an allowlist.
- `push` makes one more request, to an unauthenticated route, for a run that carries a score. It can now exit 3 before anything is posted.
- A run posted without its scores to a version 1 graph cannot gain them later under the same run reference: the graph answers a different payload with a conflict.
- A score in the `currency` unit is never sent.
- A document written by an earlier GovKit has no `scores_left_out` and states `contract_version` 1. `push` still posts it.
- If GovKit's comparison ever differed from the engine's, the graph would refuse the whole run with `VERIFICATION_OUTCOME_CONTRADICTS_TARGET`. The copied fixture is what guards against that.

## Not verified

- No run has been posted to a real graph, with or without a score. `/health` and the post are tested against a stand-in.
- The engine's bounds are copied by reading its source at one commit. There is no published fixture set for measurements.
- The templates have not run on GitHub Actions or Azure Pipelines.
