# Contracts through packs plan

Status: the five increments are merged (pull requests 356, 358 and 359). One pull request for C2 to C5 would have changed 293 paths, more than the 256 the source self-hosting check reads, so C2 went first. Section 9 is the record.
Plan version: 0.4.
Prepared: 2026-12-16.
Baseline inspected: govkit source version 0.24.0, commit 6e1ffef.
Issue: #352. Relates to #220. Follows #320 and ADR 0046.

## 1. Purpose and how to use this plan

This plan gives a project set up with `govkit profile` and `govkit pack` the architecture contracts and the skill context that only `govkit apply --level` installs today.

- Follow current maintainer instructions and CLAUDE.md first. Use this plan for scope, order and completion evidence.
- Each increment is delivered test first, through its own pull request, under CLAUDE.md *Delivery review*.
- Update the ledger in Section 9 after each increment. An item stays open until the behavior is demonstrated.
- Writing this document implements nothing.

## 2. Background

`gherkin-delivery` 1.1.0 installs the six planning skills through a pack (#320). The skills read project contracts that a pack does not install: architecture and evaluation documents under `docs/<area>/`, templates and schemas under `governance/`, and `.govkit/skill_context.yaml`. On a profile-only project each skill therefore follows its section `## Project contracts that are not installed`: it confirms nothing against a missing contract and asks the person before a gated step.

Decision D30 of `plans/BASELINE_AND_CONTRACT_PLAN.md` left the contracts for an increment of their own. This is that increment.

## 3. Evidence

Read from the source on 2026-12-16. Line numbers are for commit 6e1ffef.

### 3.1 What the level install writes

- A level install selects three lists: agent files, project artifacts (`shared`) and governed contracts (`governed`). `cli/legacy_resolution.py:164-168`.
- The governed and shared lists are identical for all three agents, for every project type and level. The sources are one agent-neutral copy under the repository's `docs/`, `governance/` and `ci/`. `cli/install_common.py:409-410`.
- Level 4 governed files under `docs/` and `governance/`, after folders are expanded:

  | Project type | Files | Under `docs/` | Under `governance/` |
  |---|---|---|---|
  | api, cli | 42 | 30 | 12 |
  | data | 15 | 10 | 5 |
  | ui-react, ui-angular | 20 | 13 | 7 |
  | ui-nextjs | 23 | 16 | 7 |

- The governed list also holds the CI workflow templates. They are out of scope here (Section 5.8).
- `tests/test_legacy_resolution.py` compares a digest of the ordered lists for 258 selections with `tests/fixtures/legacy-resolution-baseline.json`. The allowed exceptions are explicit: `source_relocations`, `payload_source_variants` and `governed_additions`.

### 3.2 How the level install protects a contract

- `apply` skips any destination that exists. `upgrade` overwrites a governed file unless it is user-edited. `cli/cmd_apply.py:136-139`, `cli/cmd_upgrade.py:187-191`.
- "User-edited" is read from a `<!-- govkit:editable -->` header that `apply` prepends to each installed `.md` file, with a SHA-256 of the body. `cli/headers.py:143-163`.
- So an installed `.md` contract never has the bytes of its source.
- A governed file that is not `.md` has no header and is overwritten on upgrade. A `.md` file at a governed path with no header is also overwritten on upgrade.

### 3.3 Stack documents

- `cli/stacks/<id>/overlay.yaml` names the documents a stack replaces or adds, and `apply_overlay` writes them. `cli/overlay.py:148-188`.
- The stack is chosen from `--stack`, then detection, then a default for the project type. It is recorded in the marker. `cli/stack_select.py:63-95`.
- The profile records `repository.stack` as any text or null. `governance/schemas/profile.schema.json:34-45`. No pack code reads it.

### 3.4 The skill context

- `cli/skill_context.py:392-467` builds `.govkit/skill_context.yaml` from the marker, from detection in the project, from the existing file (team edits are kept) and from the installed extensions.
- It is written by `apply`, `upgrade`, `stack apply` and `calibrate`. Without a marker nothing writes it. `cli/install_common.py:433-436`.
- It is not a function of the profile and the pack manifests alone.

### 3.5 What a pack can install today

- A pack resource is `{path, kind}` and is written only to the pinned copy under `.govkit/packs/<id>/<digest>/`. Only skills are written to a project path. `cli/pack_store.py:148-184`.
- A pack reads only files inside its own folder. `cli/pack_loading.py:42-53`.
- The lock is replayed from the pinned manifests and the profile and must match byte for byte. `cli/pack_store.py:259-296`.
- A file at a destination that the previous lock does not own, or whose bytes differ from it, is `protected` and stops the whole apply. `cli/pack_store.py:315-325`, `:392-393`. The one exception is a skill that states `level_install` (ADR 0046).

### 3.6 What is already stated elsewhere

- ADR 0003: a pack's examples and defaults are advisory, and a copied resource is never accepted project policy.
- `docs/LEGACY_MIGRATION.md`: a migrated project keeps every existing file. `cli/migration.py:116-145` lists existing architecture documents as `policy.contracts`.
- #220 names stack overlays as a feature that needs a profile equivalent before the legacy inputs are removed. It does not name the contracts or the skill context.

## 4. Decisions

Maintainer decisions of 2026-12-16. C-D6 to C-D12 confirm choices this plan proposed; C-D11 and C-D12 came from the review of pull request 353.

| ID | Decision |
|---|---|
| C-D1 | A contract a pack installs is a project file. The pack writes it when it is absent. The lock records the digest written. A later apply replaces the file only when its bytes still equal that digest. An edited or pre-existing file is left and reported, and never stops the apply. |
| C-D2 | A new pack carries the contracts. A profile selects it on its own; `gherkin-delivery` does not require it. |
| C-D3 | The sources move into the pack. The pack is their only home, and the level install reads them from there. |
| C-D4 | The stack documents are chosen by the profile's `repository.stack`, in a second increment. A profile with no stack, or one GovKit does not bundle, gets none and is told. Nothing is detected and nothing is defaulted. |
| C-D5 | `govkit calibrate` writes `.govkit/skill_context.yaml` from the accepted profile when there is no marker. It stays a step a person runs. `govkit pack apply` never writes the file. |
| C-D6 | The pack is named `architecture-contracts`. |
| C-D7 | A project file whose destination leaves the selection is not deleted. |
| C-D8 | `govkit pack verify` reports a missing project file as a state, not as drift. The next apply writes it. |
| C-D9 | A file the CLI itself loads at run time does not move. The pack holds a copy, kept equal by a test. This is the one exception to C-D3. |
| C-D10 | On the profile route `govkit calibrate` writes the skill context only: no checklist and no recorded decisions. |
| C-D11 | `govkit apply`, `govkit upgrade` and `govkit stack apply` do not write a destination that the project's pack lock lists in `project_files`. |
| C-D12 | A file that was there before the pack and holds the pack's exact bytes is treated as a file the pack wrote. No record of which happened is kept. |

## 5. Design

Proposed, within the decisions of Section 4. One item is still marked **to confirm**: where the stack documents live (Section 5.5), which waits for C2.

### 5.1 The pack

- Identifier `architecture-contracts`, capability `architecture-contracts` (C-D6). The name appears in every pinned path, so its length counts toward the Windows path budget (Section 5.9).
- It has no skills. It supports all three agents: its files are agent-neutral.
- `gherkin-delivery` and `llm-evaluation` do not require it (C-D2).

### 5.2 A resource that is a project file

A resource entry gains two optional keys.

- `install_to`: the destination in the project, for example `docs/backend/architecture/BOUNDARIES.md`. A resource without it is pinned only, as today.
- `project_types`: as on a skill entry (ADR 0046). A resource without it is for every project type.

Rules:

- The destination is relative, contained in the project, not under `.govkit/`, not a link, and stated once across the selected packs.
- The bytes written are the pack's bytes. No header is added: the lock holds the digest (C-D1).
- The lock gains `project_files`, a map from destination to the digest of the bytes the pack holds for it. It is computed from the pinned manifests and the profile alone, so the lock still replays. It is written only when a selected pack states `install_to`.
- No key, no change: a lock or a preview of a pack that states neither key is byte-identical to today's.

### 5.3 When a project file is written

For each destination, `preview` reports one of:

| State | Condition | `apply` |
|---|---|---|
| `write` | The file is absent | writes it |
| `update` | The file's bytes equal the digest the previous lock recorded, and the pack's bytes differ | replaces it |
| `current` | The file's bytes equal the pack's bytes | does nothing |
| `left` | Anything else: no previous record, or the bytes differ from it | does nothing, reports it |

- `left` is never an error and never stops the apply (C-D1).
- A file that is a link, a directory or not a regular file is `left`.
- `govkit pack verify` does not report an edited or a missing project file as drift. It reports the state (C-D8).
- A destination that leaves the selection is not deleted: it is a project file (C-D7).
- The state names are a public contract once released: add, never rename.

A file that was there before the pack and already holds the pack's exact bytes is `current`, and from then on it is treated as a file the pack wrote: a later pack version replaces it while it stays unedited. The two cases cannot be told apart from the bytes, and recording which happened would make the lock depend on the project's files and no longer replay from the manifests and the profile alone. This is the reading of C-D1 the maintainer confirmed (C-D12).

A level-installed `.md` contract carries the editable header, so its bytes never equal the pack's. It is therefore always `left`. That is the intended result for a migrated project: its contracts stay as they are (Section 3.6).

### 5.3a A level command on a project that also has the pack

Found in the review of pull request 353. A project file the pack wrote has no editable header. `govkit upgrade` overwrites a governed `.md` file that has no header (Section 3.2), so on a project that holds both a marker and this pack it would overwrite an edited contract. That would break C-D1.

- `govkit apply`, `govkit upgrade` and `govkit stack apply` do not write a destination that the project's pack lock lists in `project_files`. They report it as left to the pack (C-D11). The lock is read as data and need not verify; an unreadable lock stops the command, and is never read as empty.
- This is built in C2, the first increment in which a level destination and a pack destination can be the same file. C1 has only synthetic packs.
- A project with no pack lock is unchanged, and so is every destination the lock does not list.

### 5.4 Moving the sources (C-D3)

- `docs/<area>/architecture/`, `docs/<area>/evaluation/`, `docs/<area>/guides/`, `docs/ui/design/BRAND.md` and the governed files under `governance/` move to `extensions/architecture-contracts/`, keeping their relative paths.
- The level install's destinations do not change. The 258 digests of destinations must not change.
- **As built in C2:** the agent manifests did not change. Their governed and shared entries name destinations only, and one function, `install_common.bundled_source`, decides where the bytes are read from: the pack folder first, then the bundle root. No `source_relocations` entry was needed, because that list covers only `files` entries with a source.
- The wheel maps `extensions/` to `cli/ext/`. `docs/` and `governance/` keep whatever is not moved.
- Everything that reads those sources by path is updated in the same pull request: the stack overlays' baseline documents, `govkit init` starters that cite them, schema loaders under `governance/`, the source repository's own documentation links, and tests.
- A governed file that the CLI itself reads at run time (for example `governance/schemas/experiment-set.schema.json`) does not move: moving it would change a run-time path. The pack holds a copy kept equal by a test (C-D9). C2 lists these files: the three `governance/<area>/schemas/eval_criteria.schema.json`, `governance/backend/schemas/guardrails_config.schema.json`, and `approval_policy`, `evaluation_prediction`, `experiment-set`, `fix_record` and `preflight-outcome` under `governance/schemas/`.
- Not moved in C2: the five boundary-check references under `governance/backend/`, which depend on the stack, and `governance/approval_policy.yaml`, which is not a contract document. C3 moved the five references.

This is the largest step and has its own increment (C2).

### 5.5 Stack documents (C-D4)

- A resource may also state `stacks`: the stack identifiers it is for.
- The stack documents move from `cli/stacks/<id>/` into the pack only if C2 shows the move is safe for `govkit stack apply`. Otherwise the pack holds copies kept equal by a test. **To confirm** after C2.
- **What C2 showed.** `govkit stack apply` reads each document from its overlay's own folder, next to `overlay.yaml` and the stack's rule overrides, and `cli/stacks/` ships inside the package. A move would split each overlay's folder between two places and need a second lookup in `overlay.py`. Copies kept equal by a test need neither. C3 was built with copies (ADR 0049, item 8). The maintainer asked on 2026-12-16 for the remaining increments to be completed; this choice is stated in the pull request for them to overrule.
- `repository.stack` is compared with the bundled stack identifiers. No stack, or an unknown one, selects no stack resource and adds a notice to the preview.
- A UI project type has no stack documents, as today.
- `govkit stack apply` is unchanged and still needs a marker.

### 5.6 The skill context (C-D5)

- `build_skill_context` takes its facts from a small typed input, not from the marker dict. Two adapters fill it: one from the marker, as today, and one from the accepted profile.
- From the profile: project type, CI provider, stack, and whether `llm-evaluation` is selected. Detection, kept team edits and installed extensions work as today.
- `authority` has no profile field yet. That is item 1 of #220. Until it exists the profile adapter writes `none`.
- With a marker, `calibrate` behaves as today and its output is byte-identical.
- `calibrate` also walks a checklist and records its decisions in the marker (`cli/calibrate.py`). On the profile route the command writes the skill context only, with no checklist and no recorded decisions, because there is no marker to hold them (C-D10).
- With no marker and no accepted profile, `calibrate` refuses, as today.
- After writing, the installed skills are not rendered again on the profile route: pack-owned skill bytes must stay equal to the lock.

### 5.7 What the planning skills say

The section `## Project contracts that are not installed` stays. A project may still select `gherkin-delivery` without `architecture-contracts` (C-D2). Its sentence "A project set up with `govkit pack` alone does not hold them yet" was reworded in C2 and again in C4: such a project holds only what its profile selects; the `architecture-contracts` pack writes the documents, templates and schemas for the profile's project type and stack, and `govkit calibrate` writes the skill context.

### 5.8 Out of scope

- CI workflow templates. `govkit pipeline` generates the pipeline on the profile route.
- `govkit init` and `govkit fix init` (item 3 of #220).
- `govkit doctor` on a project with no marker.
- Removing the level install, the marker or `govkit stack apply`.
- Accepting an installed contract as project policy. That stays the profile's `policy.contracts`.

### 5.9 Risks to measure in the first increment

- **Path length on Windows.** A pinned copy is `.govkit/packs/<id>/<64 hex>/docs/backend/architecture/<name>.md`. The Windows deep-path wheel job and a target-side check must both pass with the longest file name.
- **A level command run after a pack install.** `post_install_finalize` renders every `.md` under the agent's skills folder again, which can change pack-owned skills. Inferred from the code, not run. C1 adds a test that shows what happens.

### 5.10 Gaps found while reading, not fixed by this plan

- The backend spec-planning skill names `docs/{{docs_area}}/evaluation/eval_criteria.md`, and the repository has no `docs/data/evaluation/`.
- UI installs leave out `docs/ui/architecture/README.md` and `NFRS_CONVENTIONS.md`, which exist in the source.
- On a first `apply`, a stack overlay can overwrite a file that already exists at its destination. Inferred from `cli/overlay.py:181-186`, not run.

## 6. Increments

In order. Each waits for the one before it.

| ID | Increment | Delivers |
|---|---|---|
| C1 | Project-file resources | `install_to` and `project_types` on a resource; `project_files` in the lock; the four states; schemas; tests with synthetic packs; ADR 0047. No payload moves. The two risks of Section 5.9 are measured |
| C2 | The pack and the move | `extensions/architecture-contracts/` holds the sources; level commands leave a destination the pack lock lists (Section 5.3a); `migration-preview.schema.json` and `discovery.schema.json` list operation names and must accept `write`, `current` and `left` before a bundled pack writes a project file (found in C1); the three agent manifests and the frozen-selection relocations; the pack installs the stack-neutral contracts by project type; wheel smoke for all three agents; guide and skill wording |
| C3 | Stack documents | `stacks` on a resource; selection by `repository.stack`; the notice for none or unknown |
| C4 | Skill context from the profile | `govkit calibrate` with no marker; the typed input and its two adapters |
| C5 | Migration and guides | A migrated level 4 project that selects the pack: every contract `left` and reported. `docs/LEGACY_MIGRATION.md`, `docs/CAPABILITY_ONBOARDING.md` and #220 brought up to date |

## 7. Acceptance

- A profile-only project with no `.govkit/marker.json` holds the same contracts, at the same paths, as a level 4 install of its project type and stack. The bytes differ only by the editable header.
- An edited contract is never overwritten, by a pack command or a level command, and never stops `govkit pack apply`.
- The 258 frozen selections install the same destinations with the same bytes.
- A lock or a preview of a pack that installs no project file is byte-identical to today's.
- `govkit calibrate` with a marker writes the same bytes as before.
- Installed-wheel coverage for all three agents.

## 8. Not verified

- All five increments are built; Section 9 lists the evidence. Where Section 5 and an ADR differ, the ADR (0047 to 0050) is what was built.
- The installed-wheel checks ran on one macOS machine and in CI. The pack was not installed by hand on Windows.
- No real project was migrated: the migration tests use a fresh level 4 install.
- The research in Section 3 was read from the code. The two behaviors marked "inferred" were not run.
- No test shows that an agent follows a skill, with or without the contracts.

## 9. Ledger

| ID | Issue | State | Evidence |
|---|---|---|---|
| C1 | #352 | merged (pull request 356) | `install_to` and `project_types` on a resource; `project_files` in the lock; the states `write`, `update`, `current` and `left`; `duplicate-project-file`; both manifest schemas and the lock schema; `tests/test_pack_project_files.py`; a scenario in the wheel pack smoke; ADR 0047. Measured: the moved files fit the wheel path budget (100 of 116), and a level install after the bundled pack leaves the lock verifying. Found: a level install rewrites a pack skill that keeps a `{{docs_area}}` token. Review follow-up in the same pull request: one source file states one destination; a preview still reports two packs that write one file; a file that cannot be read or written, or whose folder cannot be written, is `left`; a project file may not replace a resource the lock owns |
| C2 | #352 | merged (pull request 358) | `extensions/architecture-contracts/` holds 74 moved files and 9 schema copies; `bundled_source` reads a governed or shared entry from the pack folder first; the agent manifests and the 258 frozen selections are unchanged, and all 54 level installs (agent, type, level) write the same bytes as before the move; the pack writes the level 4 set of each project type less the stack documents, the boundary-check references and `approval_policy.yaml`; `pack_left.py` and the three level commands (C-D11); both preview schemas accept `write`, `current` and `left`; `tests/test_architecture_contracts_pack.py`; the wheel pack smoke for all three agents; ADR 0048 |
| C3 | #352 | merged (pull request 359) | `stacks` on a resource, only with `install_to`; one destination stated again for stacks that do not overlap; the two notices; `duplicate-project-file` considers the stack; both manifest schemas; `tests/test_pack_stack_files.py`; 42 stack documents copied to `stacks/<id>/` and kept equal by a test; the five boundary-check references moved into the pack; for all three agents and each of the 15 project type and stack pairs the pack writes what `govkit apply --level 4 --stack <id>` writes, less `approval_policy.yaml`; ADR 0049 |
| C4 | #352 | merged (pull request 359) | `ContextFacts` with `facts_from_marker` and `facts_from_profile`; `govkit calibrate` with no marker writes `.govkit/skill_context.yaml` only, from the accepted profile; with a marker the bytes are unchanged; a missing, linked or invalid profile is refused; `tests/test_skill_context_profile.py`; a step in the wheel pack smoke; ADR 0050 |
| C5 | #352 | merged (pull request 359) | A real level 4 install of each agent, migrated with the pack added to the accepted profile: every contract `left` or `current`, no existing byte changed, the lock verifies and rollback restores the project; found and fixed: a migration that wrote a project file could not be rolled back (the receipt now lists it under `project_files` and rollback leaves it); `tests/test_migration_contracts.py`; `docs/LEGACY_MIGRATION.md` and `docs/CAPABILITY_ONBOARDING.md`; a comment on #220 |
