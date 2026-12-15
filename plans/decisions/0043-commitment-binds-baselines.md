# ADR 0043: The authority check reads a commitment that binds baselines

Status: Proposed with the PR for #314. Merging that PR accepts the contract below.

## Context

`govkit verify-authority` and `govkit verify-contract` ask the Product Definition Graph whether a commitment still authorizes work. They compared three things the graph answered with what the contract declares: the opportunity, the contract's digest, and one `source_scope` with its `source_revision`.

The graph's package `41_engine_commitment_baseline_binding` (the 2026-12-14 amendment of ADR-AIG-029 there; discovery-engine 9ea5dd9a) changed what a commitment binds:

- For each repository it touches, a `baseline/*` tag, the commit that tag names and the selected requirement identifiers. `source_scope` and `source_revision` are gone.
- No client confirms a commitment. The graph derives from its index whether the commitment authorizes work in each repository: once that repository's named baseline is indexed at the named commit and holds every selected identifier.
- `GET /v1/commitments/{id}` answers `repositories`: for each one the tag, the commit, `authorizes_work`, a `code` when it does not and the `missing` identifiers. The top-level `authorizes_work` is true only when every repository authorizes. The answer does not list the selected identifiers.

Against that graph the old check read two fields that no longer exist, and reported every commitment whose contract declares a source as bound to another scope. This ADR was written against the package as merged.

## Decision

1. **The two removed fields are not read.** The opportunity and the digest of the whole contract are still compared, and a mismatch is still not authorized. The digest covers the contract's sources and their revisions, so a contract at another revision is still refused.
2. **`--repository OWNER/NAME` names this repository** on both commands, as the graph registers it. It is compared in lower case (engine package 42). It is an option and is never read from a Git remote or from a file in the tree. A value that is not `owner/name` is a bad invocation, status 2.
3. **With it, the answer is this repository's own.** Authorized when its entry authorizes. Not authorized when its entry does not, with the entry's code and a count of missing requirements, or when the commitment binds nothing in this repository.
4. **Without it, the whole commitment must authorize.** That is every repository the commitment binds. It is the stricter reading and it keeps a single-repository project's invocation unchanged.
5. **A commitment withdrawn as a whole authorizes nowhere.** `COMMITMENT_INVALIDATED` or `COMMITMENT_SUPERSEDED` as the top-level reason is not authorized, whatever an entry says.
6. **An answer that cannot be read is unknown, never a verdict.** No `repositories` list, an empty one, an entry without a repository name, or a repository named twice. So is an authorizing entry without a usable tag and a full commit. Unknown fails an enforced gate and advises an unenforced one, as before.
7. **Response text is data.** A code is repeated only when it reads as a code. A missing requirement is counted and never named. A tag is printed only when it is one printable word.
8. **`verify-contract` then compares the tree with the bound baseline.** For a package the graph authorizes in a named repository, the features its contract selects in this checkout are compared with the bound tag through `baseline_tree` and `baseline_drift`, as `govkit baseline check` does. `contract_baseline.py` holds this. `verify-authority` does not: it answers about authority only.
9. **The whole feature is compared.** The graph's answer does not list the selected identifiers, and the contract's references use another identity scheme than the graph's. Any difference from the baseline is drift: a requirement added, revised or removed.
10. **The tag is read from this checkout and must name the bound commit.** Only `refs/tags/` is read. A tag that is not in the checkout is `tag-not-here`; a tag that names another commit there is `tag-differs`. Neither is equal.
11. **Selected behavior outside `features/<name>/acceptance.feature` is `outside-baseline`.** A baseline holds no other file, so nothing the graph indexed can vouch for it. A contract that selects nothing in this checkout is `nothing-here`, and a comparison that itself fails is `unavailable`. None is equal.
12. **A package that is not equal to its baseline is not ok.** It fails an enforced gate and is reported by an unenforced one. `contract_baseline.CODES` is a public contract.
13. **A reference into another checkout is skipped.** That repository has its own binding, and its own gate reads it.
14. **A removed package is asked about in the same way.** With `--repository`, a package deleted from the tree is refused only while its commitment authorizes work in this repository. An answer that cannot be read refuses the removal.
15. **Both `pdg-authority-gate.yml` templates pass `--repository`.** GitHub's takes the base repository from the provider. Azure's takes the pipeline variable `GOVKIT_GRAPH_REPOSITORY`, because Azure Repos does not name a repository as `owner/name`. Both clones fetch the repository's tags.
16. **GovKit still never approves, invalidates or replaces a commitment.** The credential stays the read-only `GOVKIT_PDG_TOKEN`. The comparison opens no connection.

## Questions from refinement

- **Read the repository from the contract's `sources[].repository`?** No. It is a URL or a package name, for identity only, and the tree a pull request proposes holds it.
- **Compare only the selected requirements?** Not possible from the commitment's status read, which lists none. Engine package 39's `GET /v1/baselines/requirements` lists a baseline's identifiers, but it needs `pm` scope or a write credential bound to the repository, and this check holds neither.
- **Under which revision digest contract version?** Version 2, GovKit's default. Both sides are read from this checkout under the same version, so the answer does not depend on the version the graph indexed the baseline under.
- **Require the contract's `sources[].revision` to be the bound commit?** No. The contract pins the revision its text was approved at; the baseline tag may name a later commit. `validate-contract` still compares the selected clauses with the pinned revision.

## Consequences

- A project whose contract selects a flat feature file, such as `features/<name>.feature`, cannot pass the gate once it names its repository. No baseline can hold that file.
- A clone without tags fails the gate with `tag-not-here`. The templates fetch tags.
- An invocation without `--repository` behaves as before for a commitment that binds one repository, apart from the two removed comparisons.
- `scripts/aipos_pilot.py` approves with the old request and posts a confirmation. It no longer runs against the graph. Rewriting it needs a registered repository with an indexed baseline and is not part of this change.

## Not verified

- No test reaches a real graph. The status shape is copied from the engine's schema (`CommitmentStatusResponse`, `RepositoryAuthorizationResponse`).
- Nothing approves a commitment outside the engine's own tests: the approving skill (the engine's #149 item 5) does not exist yet. So no real approval has passed this check.
- Neither template has run on its provider. That `fetch-depth: 0` and `fetchTags: true` bring the tags into a pull request's clone was not observed.
