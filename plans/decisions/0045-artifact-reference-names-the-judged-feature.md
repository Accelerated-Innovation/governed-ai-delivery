# ADR 0045: An artifact reference may stand for the feature being judged

Status: Proposed with the PR for #319. Merging that PR accepts the contract below.

## Context

The `artifacts` section of the accepted conformance configuration maps an artifact to literal paths (ADR 0007). A reference such as `features/f002-claims/plan.md` names one feature's file, so each new feature needed an edit to the accepted policy. This was found on the harborlight-claims recordings (govkit 0.24.0).

The maintainer decided on 2026-12-15 (plan decision D25) to allow a placeholder for the judged feature.

## Decision

1. **One placeholder: `{feature}`.** In an artifact reference, a path segment that is exactly `{feature}` stands for the feature the run judges. `features/{feature}/plan.md` is the usual form.
2. **It must be one whole path segment, used once.** `features/x{feature}/plan.md` and a reference with two placeholders make the configuration unusable, as any other invalid reference does. The rest of the path is held to the literal path rule of ADR 0007.
3. **Only artifact references.** Impact rules, constraints, the `protected` section and contract scopes stay literal. This amends ADR 0007 for artifact references and nothing else.
4. **The feature names are the run's own.** They are the feature `--feature` names, or the features the captured change touches when the run judges those (ADR 0030). They are never read from the configuration, the request or a file in the inspected tree. The workflow request has no feature field, so it supplies none.
5. **Several judged features each need the artifact.** The reference is read once for every judged feature, and the check passes only when each file is present. The check keeps its one identifier, `artifact:<id>`.
6. **No judged feature is unknown.** A reference with the placeholder in a run that judges no feature gives `UNKNOWN` with the finding code `feature-not-selected`. It is never read as absent, and the artifact's other references do not make it pass.
7. **A name that is not one plain path segment resolves nothing.** The result is the same `UNKNOWN`. Each resolved path is still read through the contained, bounded read the literal references use.
8. **A configuration with no placeholder is unchanged.** Braces that are not exactly `{feature}` remain an ordinary part of a name.
9. **`artifact_references.py` is pure.** It validates and expands references and opens no file.

## Consequences

- One accepted policy can serve every feature in a repository.
- A run without `--feature` and without the changed-features setting cannot satisfy such a reference. A project that uses the placeholder runs conformance for a feature.
- A changed-features run that touches several features fails the artifact for all when one feature lacks the file. The message names the missing path.
- The `fix-record` artifact accepts the placeholder. Defect eligibility still needs exactly one fix record: a defect run that judges no feature finds none, and one that judges several features finds several, so both stay unknown. Use the placeholder there only with `--feature`. When a fix-record reference is unresolved, eligibility is unknown too, and no literal fix record beside it is read.
- Three artifacts never read their configured references, with or without a placeholder: `change-record` reflects the request, `test-evidence` is the project-test provider's result, and `experiment-record` reads the records the request references (ADR 0020). A placeholder in a reference of one of these changes nothing and resolves nothing.
- References keep their order and number. Nothing is merged, so a literal configuration reads exactly what it read before.
- Evidence and findings name the resolved paths, so a saved report shows which feature's file was read.

## Not verified

- No pipeline template or recording was rerun with the placeholder. The harborlight-claims policy was not changed.
- No test shows that an agent or a person writes the placeholder correctly.
