# ADR 0034: Revision digests follow the graph's contract version

Status: Proposed with the PR for #295. Merging that PR accepts the contract below.

## Context

GovKit computes a scenario's revision digest itself, and the Product Definition Graph refuses a whole verification run when one digest differs from the one it indexed (ADRs 0022 and 0031). Until now the rule was copied from the engine's source.

On 2026-12-04 the engine published the rule as a versioned contract with a fixture set, and put version 2 into production (discovery-engine#302, its ADR-AIG-046):

- **Version 1.** A scenario's digest covers its own span. A `Background` is in no digest.
- **Version 2.** The digest also covers the feature-level `Background` and the `Background` of the scenario's `Rule`. A second `Background` at a level, or one after that level's first scenario, refuses the file.
- **A baseline keeps its version.** A new baseline is indexed under version 2. One indexed earlier keeps version 1 and its digests. The engine reads under both.

GovKit computed version 1 only. Run over the engine's 24 published feature files, it equalled every version 1 expectation and 14 of the version 2 expectations. A run against a version 2 baseline that named a scenario under a `Background` would have been refused whole.

The maintainer decided on 2026-12-04:

- Local reports use version 2.
- The baseline's version is a stated setting that defaults to 2. A narrow engine read for the service token is proposed separately.
- `change:definition` stays as it is.
- Proof is the engine's fixture set at a pinned commit. No connection is made.

## Decision

1. **`scenario_identity.read_scenarios` takes a contract version, 1 or 2.** The default is 2. Another value is a `ValueError`, not a refusal of the file.
2. **The engine's fixture set is copied unchanged** at the commit `revision_digest_fixtures_source.json` names. The tests require every expectation under both versions, and the wheel smoke requires the version 2 expectations through `govkit evidence --feature`. The folder is `-text`, because two files depend on their bytes.
3. **The evidence report uses version 2 and states it** as `revision_digest_contract_version`. The field is optional in the schema: a report saved earlier has none, and its digests are version 1.
4. **`verification-run build --digest-contract` states the baseline's version.** The working tree's digests and the tag's are both computed under it, so GovKit's comparison is the graph's for that baseline. The document states the version beside `request`, never inside it: the request stays the engine's allowlist.
5. **Both CI templates read `GOVKIT_BASELINE_DIGEST_CONTRACT`.** Not set means 2. A person maintains it with the baseline tag.
6. **A revision mismatch names the version.** When the graph refuses a run with `VERIFICATION_REVISION_MISMATCH`, `push` prints the version the run was built under.
7. **`change:definition` reads version 1 on purpose.** It compares a scenario's own span and its shared steps separately, so a `Background` edit stays one `shared-steps-changed` finding for each scenario and its reports do not change. It never compares with the graph.

## Alternatives considered

- **Ask the graph for the baseline's version.** The engine's reads need a `pm` token and refuse the service token. A CI job would hold two credentials, and the build would no longer be offline. Deferred until the engine offers the service role a read of that one number.
- **Open the engine's reads to the service token.** They return product definition. A token held in CI would expose all of it. Not proposed.
- **No default.** Every project that pushes would have to set it once. The engine indexes every new baseline under version 2, so 2 is right for any baseline indexed from now on. A wrong 2 is never accepted as a result that should not be: the result is left out or the run is refused.
- **Build both digests and let `push` choose.** The request names one digest for each result, and choosing needs the read above.
- **Keep version 1 for local reports.** A local digest would then differ from the graph's for every new baseline.
- **Move `change:definition` to version 2.** One `Background` edit would add a `scenario-altered` finding for every scenario below it, and existing reports would change.

## Consequences

- Digests change once for scenarios under a `Background`. Nothing stored locally holds a scenario digest, so no evidence record goes stale for it.
- A feature file with a misplaced or repeated `Background` is now an error in `govkit evidence --feature` and `govkit conform --feature`, where it was read before.
- A saved evidence report from an earlier GovKit has version 1 digests and no field to say so. `govkit telemetry build` exports what the report holds.
- A project whose baseline was indexed before the engine's change must set version 1 until its next baseline.
- The setting can be wrong, and the graph refuses the run only where the wrong version changes a digest that is sent.
  - Where a `Background` in the baseline's file governs a scenario in the run (the feature's own, or the one in that scenario's `Rule`), the run is refused and nothing is recorded.
  - A scenario that no `Background` governs has the same digest under both versions, and for a run of such scenarios the graph cannot tell. Version 1 stated for a version 2 baseline then does not see a governing `Background` added since the baseline, and the result is recorded for a scenario that version 2 holds as changed.
  - Version 2 stated for a version 1 baseline has no such case.

## Not verified

- No run has been posted to a real graph. Agreement with the engine rests on its published fixtures.
- The templates have not run on GitHub Actions or Azure Pipelines.
- The derived slug rule is still pinned by a copied fixture; aipos-plugins#108 is open.
