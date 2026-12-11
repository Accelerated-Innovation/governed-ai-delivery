# ADR 0039: `conform --feature` compares the definition with the baseline tag

Status: Proposed with the PR for #307. Merging that PR accepts the contract below.

## Context

`govkit conform --feature` answers done, continue or escalate. Its definition guard, `change:definition`, compares with `--base`, a commit. It could not say whether the definition is the one that was baselined. On 2026-12-09 a feature reached `done` on scenarios that had changed since its baseline tag.

ADR 0037 gave GovKit one resolver for the baseline tag and one comparer. The plan (`plans/BASELINE_AND_CONTRACT_PLAN.md`, D2 and Section 5.7) says the baseline is derived from Git, and that a project with no `baseline/*` tag behaves as it did.

## Decision

1. **One more check for a judged feature,** `baseline:definition`, required. It compares the feature's definition files in the working tree with the same files at the baseline tag, through `baseline_tree` and `baseline_drift`. Nothing is copied.
2. **The baseline is the resolver's:** the nearest `baseline/*` tag behind the judged commit. `--baseline TAG` names another, must be a tag and needs `--feature`.
3. **No tag, no check.** With no such tag and no stated tag, no check is added, and the report, the output and the exit status are what they were.
4. **Any difference fails,** an addition too, because results are counted against the baseline. The reason is the new code `definition-not-baselined`.
5. **It escalates first.** The code is in the group a person acts on now, beside `definition-changed`. An agent cannot clear it by changing code, and work done on a definition that is not baselined may be done against the wrong definition.
6. **Unknown is not a pass.** Several nearest tags, or a side that cannot be read, leave the check unknown, which the answer reports as `check-not-satisfied`.
7. **Without `--base`, the baseline's commit is the base.** With no baseline, `--base` is required as before.
8. **Every judged feature.** With `changed_features`, each touched feature gets `baseline:definition[<name>]`.
9. **Offline.** Git and files only. No graph is read, and no message names one.
10. **The loop-engineering feature and goal skills** (Claude Code only, D14) name the new code in the group the code gives it, and pass `--baseline` only when the person names a tag.

## Questions from refinement

- **Does the baseline come only from the option, or also from a setting?** Neither alone: it is derived from Git (D2), and the option overrides. It is never read from a file in the inspected tree.
- **Escalate, or a stop state of its own?** Escalate, with a code of its own. No state is added.
- **Does one comparison serve `build` too?** Yes. `verification-run build` (#306, ADR 0038) and this check both use `baseline_drift`.

- **A shallow clone.** A shallow clone that holds a `baseline/*` tag which is not on the history it has leaves the check unknown: the tag may be behind that history. A shallow clone that holds no `baseline/*` tag adds no check, because nothing local tells it from a project without a baseline, and that project must stay unaffected. A pipeline that judges against a baseline must fetch the tags. This is a maintainer decision to confirm.
- **A reachable tag does not settle it in a shallow clone.** When the clone also holds a `baseline/*` tag off its history, the derived baseline is not used and the check is unknown: a cut-off parent may hide a second nearest tag. A stated tag is used as given.
- **A configured check named in the per-feature form is refused** in a run that judges a feature, for all three reserved names. Its result was left out of the answer as another feature's, which could read done over a failed required check. This also closes that case for `evidence:feature[...]` and `feature:...[...]`, where it existed before this change.
- **The identifier is reserved only in a run that adds the check,** so a project with no baseline keeps a configured check of that name.

## Consequences

- A repository that has a baseline tag gets a new required check on its next `conform --feature` run, with no change to how it calls the command. That is the purpose, and it is a change in behavior for such a repository.
- `CODES` gains `definition-not-baselined`. The three schemas that list the codes gain it.
- A tag is Git state that whoever can write to the repository can create. The check is a local comparison, not a gate, as `conform --feature` already is.

## Not verified

- No test shows that an agent follows the skill text.
- The generated pipeline has not run with a baseline tag on either provider.
