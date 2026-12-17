# ADR 0049: A project file may be for some stacks, chosen by the profile

Status: Proposed with the PR for increments C2 to C5 of #352. Merging that PR accepts the contract below.

## Context

ADR 0048 left out the files that vary by stack: the documents a stack overlay writes and the boundary-check references. A profile-only project with a stack therefore did not hold the same contracts as a level 4 install of that stack.

The maintainer decided on 2026-12-16 that these are chosen by the accepted profile's `repository.stack`, with no detection and no default (plan decision C-D4). The plan left open whether the stack documents move into the pack or are copied.

## Decision

1. **A resource entry may state `stacks`,** only together with `install_to`: one or more stack identifiers, lower case with hyphens. The file is written only when the profile's `repository.stack` is one of them.
2. **Both keys must select the file.** A resource that states `project_types` and `stacks` is written only for a profile that matches both.
3. **One pack may state a destination more than once only for stacks that do not overlap.** The profile has one stack, so at most one of them is selected. A second entry for the same destination with no `stacks`, or with a shared stack, is refused when the manifest is read.
4. **No stack, or a stack no entry names, selects no stack file.** The preview states which destinations were not written and why: `the profile states no stack`, or `no file is for the profile's stack <id>`. Nothing is detected and there is no default stack.
5. **GovKit does not check the identifier against its bundled stacks.** A local pack may name its own. A stack that selects nothing is reported by item 4.
6. **`duplicate-project-file` considers the stack.** Two packs that write one destination collide only when both select it for the profile.
7. **No key, no change.** A pack that states no `stacks` produces the same lock and preview as before, for a profile with or without a stack.
8. **The stack documents are copies.** `extensions/architecture-contracts/stacks/<id>/` holds a copy of each document in `cli/stacks/<id>/`, kept equal by a test. `govkit stack apply` reads each document from its overlay's folder, next to `overlay.yaml` and the stack's rule overrides. Moving the documents would split each overlay between two folders and need a second lookup; copies need neither. This settles the item the plan left open.
9. **A document only some stacks replace is written for the others.** `docs/data/architecture/PIPELINE_CONTRACT.md` is replaced by `databricks-lakehouse`, so the default text is stated for `python-dbt`. The six backend documents every backend stack replaces stay pinned only.
10. **The five boundary-check references moved into the pack** and are stated for their stack, the same choice the level install makes with its boundary gate. The level install reads them through `bundled_source`.
11. **For every project type and bundled stack, the pack writes what `govkit apply --level 4 --stack <id>` writes** under `docs/` and `governance/`, less `governance/approval_policy.yaml`. The bytes differ only by the editable header. A test runs both installs for all three agents.

## Consequences

- A profile whose stack changes keeps the files of the earlier stack: a project file is never deleted (ADR 0047). The new stack's document at the same destination is then `left` unless the file is unedited since the pack wrote it, in which case it is updated.
- A stack document exists twice in this repository. Change `cli/stacks/<id>/` and copy it.
- A backend profile with no stack holds no `TECH_STACK.md`. The planning skills name a missing contract and do not invent one.

## Not decided here

- CI workflow templates, which also vary by stack. `govkit pipeline` generates the pipeline on the profile route.
- A stack's rule overrides for an agent. They are agent files of the level install.

## Not verified

- No test shows that an agent reads a stack document.
