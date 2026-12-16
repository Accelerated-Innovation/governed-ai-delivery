# ADR 0048: The architecture contracts install through a pack

Status: Proposed with the PR for increment C2 of #352. Merging that PR accepts the contract below.

## Context

A project set up with `govkit profile` and `govkit pack` had no architecture or evaluation contracts, planning templates or their schemas. Only `govkit apply --level` installed them. `plans/CONTRACTS_THROUGH_PACKS_PLAN.md` plans to install them through a pack (#352), and ADR 0047 added the mechanism: a pack resource that is a project file.

The maintainer decided on 2026-12-16 that the pack is new and selected on its own (C-D2, C-D6), that the sources move into it (C-D3), that a file the CLI loads at run time does not move (C-D9), and that level commands leave a file the pack lock lists (C-D11).

## Decision

1. **The pack is `architecture-contracts`,** for all three agents. It holds no skill. No other pack requires it.
2. **The pack folder is the one source** of the contract documents and planning templates: `docs/backend/`, `docs/data/`, `docs/ui/`, `governance/backend/templates/` and `governance/ui/templates/` moved to `extensions/architecture-contracts/` with the same relative paths.
3. **The level install reads them from there and writes the same destinations.** `install_common.bundled_source` looks for a governed or shared entry in the pack folder first, then under the bundle root. The agent manifests did not change: their governed and shared entries name destinations, and only the place the bytes are read from moved. The 258 frozen selections are unchanged.
4. **The pack holds each entry of the bundled manifests whole or not at all.** A test keeps this. A custom manifest may name a folder above the moved ones, such as `governance/` or `docs/`; a folder that exists both in the pack and under the bundle root is copied from both (`bundled_sources`).
5. **Nine schemas stay under `governance/` and the pack holds a copy:** the three `eval_criteria` schemas, `guardrails_config`, `approval_policy`, `evaluation_prediction`, `experiment-set`, `fix_record` and `preflight-outcome`. The CLI loads them from `governance/` at run time, and moving them would change a run-time path. A test keeps each copy equal.
6. **Each file is a project file written at the path the level install uses,** chosen by the profile's `repository.project_type`: backend files for `api` and `cli`, data files for `data`, the common UI files for the three UI types and each framework's folder for its own type. Four shared schemas are written for every profile. For each project type the set equals what `govkit apply --level 4` writes, less the files of item 7.
7. **Not written by the pack:**
   - The seven documents a stack overlay writes (six backend documents and the data `PIPELINE_CONTRACT.md`). The pack pins their default text and states no destination. Choosing them by `repository.stack` is increment C3.
   - The boundary-check references under `governance/backend/`, which depend on the stack. They did not move.
   - `governance/approval_policy.yaml`, CI workflows, feature starters and `.govkit/skill_context.yaml`.
   - `docs/ui/architecture/README.md` and `NFRS_CONVENTIONS.md`, which the level install does not write either.
8. **`govkit apply`, `govkit upgrade` and `govkit stack apply` do not write a destination the pack lock lists in `project_files`,** also with `--force`. The file is reported as left. This covers governed and shared files, stack documents and agent files. It does not cover what `post_install_finalize` derives afterwards (`GOVKIT_SETUP_REVIEW.md`, the skill context, and the rendering of installed skills and rules). Without this, `upgrade` would overwrite an edited contract, because a project file carries no editable header.
9. **The lock is read as data for that** (`pack_left.py`). It need not verify. A lock that is there and cannot be read stops the command before it writes anything; it is never read as listing nothing. A project with no pack lock is unchanged, and so is one whose `.govkit` is still the flat legacy marker file.
10. **The pack needs GovKit 0.25.0,** the first version that reads `install_to`.
11. **`migration-preview.schema.json` and `discovery.schema.json` accept `write`, `current` and `left`** as operation names. Both previews carry the pack preview's operations, and a discovery preview of a profile that selected a pack with a project file was refused by its own schema.

## Consequences

- A profile-only project can hold the stack-neutral contracts with no marker.
- A project with both a marker and the pack keeps its contracts as they are: a level-installed Markdown contract carries the editable header, so it is `left` by the pack, and a pack-written contract is left by the level commands.
- A bundled source file has a new path in this repository. Installed paths did not change.
- In the wheel the files are under `cli/ext/architecture-contracts/`. The longest member path stays inside the Windows budget.

## Not decided here

- Whether the stack documents move into the pack or are copied (plan Section 5.5). The lookup of item 3 would serve a move. That is for C3.
- Removing the level install.

## Not verified

- No test shows that an agent reads a contract.
- The pack was not installed on Windows outside the wheel jobs.
