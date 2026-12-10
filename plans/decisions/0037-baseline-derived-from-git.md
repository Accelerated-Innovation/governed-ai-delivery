# ADR 0037: The baseline is derived from Git

Status: Proposed with the PR for #309. Merging that PR accepts the contract below.

## Context

"The baseline" was four unconnected things: a tag a person cuts, an ingest a person triggers, the `GOVKIT_BASELINE_TAG` variable a person keeps in step, and the `--base` commit given to `conform`. On 2026-12-09 a feature's scenarios changed after the baseline tag, results were pushed against the old baseline, and nothing stopped it.

ADR 0031 stated that the baseline tag is never guessed from the tags in Git. That rule changes here.

The maintainer decided on 2026-12-09 (`plans/BASELINE_AND_CONTRACT_PLAN.md`, D1, D2 and D15):

- "Baseline" means the `baseline/*` Git tag. The commitment side is renamed "contract" in its own increment.
- The current baseline is derived from Git and replaces the `GOVKIT_BASELINE_TAG` variable.
- GovKit is complete without the Product Definition Graph. A baseline tag needs no graph.

## Decision

1. **One resolver** (`baseline_tag.py`). The current baseline is the nearest `baseline/*` tag whose commit the judged commit descends from. The order is Git's ancestry, never a tag's name or date. Only `refs/tags/` is read.
2. **Nothing is chosen between.** Two tags on the nearest commit, or tags on two sides of a merge, are the error `several-baselines`, which names them. No tag is the error `no-baseline`, never an empty answer.
3. **A person may state the tag** with `--baseline TAG`. It overrides the derived one and must be a tag; a branch or a commit hash is `not-a-tag`.
4. **One comparer** (`baseline_drift.py`), pure. It compares a feature's `acceptance.feature` and `eval_criteria.yaml` in the working tree with the same files at the tag, and reports each scenario and criterion as `added`, `revised` or `removed`, by identifier, under a stated revision digest contract version (default 2).
5. **Identity is reused, not copied.** Identifiers and digests come from `scenario_identity.py` and `evidence_report.criteria_in`; neither changes. `verification_run.baseline_of` now uses the comparer's index, with the same result.
6. **`govkit baseline check`** is offline and read-only. It exits 0 when every selected feature equals its baseline, 1 when any differs and 2 when the check could not start. `--feature NAME` narrows it. Its output holds identifiers and codes, never a step, a title or a value.
7. **The tree is not trusted.** A definition that is a link, is not a regular file or is over 1 MiB is `unreadable`, which is not equal.
8. **The check does not judge.** Any difference is drift. Whether an edit weakens is a person's call.
9. **GovKit creates no tag.** A new baseline is a person's step, and the agent guidance says so for all three agents.

## Questions from refinement

- **The tag pattern is fixed: `baseline/*`.** A setting would have to live in accepted policy, and the check must work in a project that has none. A pattern is never read from the inspected tree.
- **The files compared are `acceptance.feature` and `eval_criteria.yaml`.** `nfrs.md` has no identifiers to compare by.
- **A feature in the tree and not at the tag is `added`.** A new feature needs a new baseline before it equals one.
- **`definition_change.py` is left alone.** It stays on digest contract version 1 and compares with `--base` (ADR 0026); its reports must not change.

## Alternatives considered

- **Keep the stated variable.** A person keeps one more value in step, and the failure of 2026-12-09 was exactly that value falling behind.
- **Order tags by name or date.** A tag's name is free text and its date can be set. Ancestry cannot disagree with the history that is being judged.
- **Pick the newest of several nearest tags.** The choice would be silent, and a wrong one compares against the wrong definition.
- **Treat no tag as "nothing drifted".** A caller that asked for a baseline would read a pass where there was no comparison.
- **Compare file bytes only.** A person needs to know which scenario changed, and a comment or a reordering is not a change to a scenario.

## Consequences

- `CODES` in `baseline_tag.py` and `baseline_drift.py`, the command's option names and its exit statuses are public contracts: add, never rename.
- A change to `eval_criteria.yaml` revises every criterion in it, because a criterion's digest is its file's, as the graph holds it.
- Criteria in the data form have no identifiers, so a change to them is not seen.
- A project with no `baseline/*` tag is unaffected. The guidance tells an agent to skip the section and not to mention it.
- `verification-run build` (#306) and `conform --feature` (#307) are built on the comparer in later increments. Until then they behave as before, and the pipeline templates still read `GOVKIT_BASELINE_TAG` (#312 removes it).
- The check is not a gate. An equal answer says the definitions match the tag; it does not say that anyone reviewed the tag or that tests ran.

## Not verified

No test shows that an agent follows the guidance. The wheel smoke shows the command and the installed text for all three agents on a synthetic repository.
