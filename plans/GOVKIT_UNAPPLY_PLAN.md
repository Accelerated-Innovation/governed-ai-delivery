# GovKit unapply

**Implementation plan · All four increments implemented · Release verification pending**

**Baseline** · [GovKit 0.27.0](https://github.com/Accelerated-Innovation/governed-ai-delivery/releases/tag/v0.27.0) · **Proposed release** · 0.28.0, subject to review

A team should be able to try GovKit, remove its coding agent integrations, and keep working. Weeks later, the team can remove the untouched templates it no longer wants. **Standard removal preserves that choice.**

[Commands](#commands) · [What survives](#what-survives) · [Agent restoration](#coding-agent-restoration) · [Receipts](#installation-and-cleanup-receipts) · [Safety](#execution-safety) · [Increments](#four-implementation-increments) · [Acceptance](#release-criteria)

## Commands

`govkit unapply` operates on one repository or component. `python -m pip uninstall govkit` removes the CLI from a Python environment. Neither command invokes the other. Keep the CLI available until cleanup is complete, or reinstall a compatible CLI to finish later.

| Intent | Read-only preview | Confirmed execution |
|---|---|---|
| A · Remove GovKit and keep project templates | `govkit unapply` | `govkit unapply --execute` |
| B · Also remove eligible templates, now or later | `govkit unapply --include-templates` | `govkit unapply --include-templates --execute` |
| Keep templates and discard cleanup history | `govkit unapply --forget-templates` | `govkit unapply --forget-templates --execute` |

- Accept `--target PATH`, defaulting to the current directory. Never walk up to a parent install or remove neighboring components. Infer the installed selection and agents from local evidence. No preset, agent, Git repository, network access or setup skill is required to run the command.
- Reject combining the two template flags. Every mode previews unless `--execute` is present. Interactive execution displays the fresh plan and asks for confirmation. Declining changes nothing. Explain that forgetting ends GovKit's ability to clean up those retained copies automatically.
- Support `--json` for preview and results. For automation, require `--execute --expected-digest <digest>` with the exact preview options and target. No prompt in JSON or non-interactive mode. Reject an execution without approval, a digest on preview, or a stale digest. No `--force`.
- Cover greenfield and brownfield `spec-driven` and `genai` presets, manual profile and pack installs, guided setup and `govkit setup` alone. Removing a single capability remains a [profile change](../docs/DECLARATIVE_PROFILES.md). Refuse marker-based, migrated or mixed installations without writes and point to [existing migration guidance](../docs/LEGACY_MIGRATION.md). This plan adds no level removal behavior.

### A delayed cleanup

1. Run `govkit unapply --execute`. Remove verified integrations and keep project files. When eligible templates remain, leave `.govkit/retained-templates.json` as the only GovKit cleanup metadata. Independent team records may also remain.
2. The team edits `TECH_STACK.md`, deletes an unused guide and creates a feature. The receipt remains available without any active packs.
3. Run `govkit unapply --include-templates`. Show the edited document as preserved and the missing guide as skipped. List only the remaining eligible templates for removal. The feature stays outside cleanup.
4. Run `govkit unapply --include-templates --execute` after review. Recheck the files and retire the receipt when every entry is accounted for. Alternatively, `--forget-templates --execute` discards the retained receipt and may prune its empty installer-created parent. Both routes leave the edited document and the feature intact.

| Starting state | Default | Include templates | Forget templates |
|---|---|---|---|
| Active installation | Remove managed resources and save eligible paths | Remove managed resources and eligible templates in one reviewed operation | Remove managed resources, keep templates and discard eligibility |
| Retained receipt only | Report inactive, show both follow-up commands and keep receipt | Recompute eligibility and finish cleanup | Keep all templates and retire receipt |
| No installation or receipt | Successful no-op | Report no verified candidates and delete nothing | Successful no-op |
| Conflicting or invalid evidence | Stop and explain how to reconcile | Same | Same |

A repeat run must be safe. Never recreate missing files, rewrite an unchanged receipt or infer ownership from a familiar filename. `--forget-templates` never bypasses a blocker or erases independent records, backups or Git history. Distinguish an empty target from a damaged active installation.

### Automation example

Review the first command's JSON. Set `DIGEST` to the reviewed digest before running the second command. Both use the same component and cleanup mode.

```bash
govkit unapply --target apps/api --include-templates --json
govkit unapply --target apps/api --include-templates --execute --expected-digest "$DIGEST" --json
```

## What survives

| Resource | Policy |
|---|---|
| Pinned pack files, generated rules and native skills | Remove only with verified ownership and matching content. Report missing resources. Stop on modified managed content or unverifiable ownership. |
| Profile, resolution, pack lock, skill context and `GOVKIT_SETUP_REVIEW.md` | Remove verified generated copies. Preserve pre-existing or team-authored inputs. Block if keeping a file would leave an active or misleading installation. Explain how to save or move it and preview again. |
| Architecture documents, project schemas, planning templates and inactive CI templates | Preserve by default. Only explicitly eligible, untouched, installer-created copies qualify for `--include-templates`. |
| Team policy and work products | Always keep application code, tests, team approval policy, calibration decisions, authored ADRs, AIPOS packages, specifications, Gherkin, evaluation criteria, plans, fixes, evidence and history. This includes files created by `govkit init`. |
| Active CI, PDG and external state | Preserve workflows, pipeline entry points, credentials, branch rules, tags, baselines and published graph data. Report dependencies for the team to disconnect. |
| Directories | Prune only recorded installer-created directories that are now empty, deepest first. Preserve pre-existing directories, unrelated neighbors and unknown files, including under `.govkit/`. |

[ADR 0047](decisions/0047-project-file-resources.md) keeps project files outside pack ownership. A template hash in `project_files` proves what the pack supplied. An identical copy that existed before installation also has state `current`. **A matching hash alone cannot authorize deletion.**

[ADR 0051](decisions/0051-installation-history.md) proposes a narrow exception for template removal. Only `unapply --include-templates` may remove files from a reviewed list of template destinations. Ordinary pack changes, upgrades and verification keep their existing behavior. Exclude arbitrary local pack destinations unless independently classified as eligible. Start with bundled architecture templates (including blank ADR templates), schema copies and inactive CI templates. Treat an actual decision, an adopted policy or a connected workflow as team-owned. A starter inside a pinned pack is managed. A feature copied from it belongs to the team.

## Coding agent restoration

Use the [agent layouts](../cli/agent_layout.py) and actual installation records. Never scan for a `govkit-` prefix and delete matches.

| Agent | Inspect when recorded |
|---|---|
| Claude Code | `CLAUDE.md`, `.claude/rules/` and `.claude/skills/` |
| GitHub Copilot | `.github/copilot-instructions.md`, `.github/instructions/` and `.github/skills/` |
| Codex | Root and nested `AGENTS.md` files and `.agents/skills/` |

- Delete a whole managed file only if GovKit created it and it remains unchanged. Preserve an identical skill that was already present, skipped skills and user-added files in skill folders. Include the standalone `govkit-setup` skill, even before a profile exists.
- For a shared file, reverse only the exact managed edit. The [current Codex implementation](../cli/pack_store.py) appends a fenced section. Record the inserted separator and whether the file originally existed, including an empty file. Preserve line endings, permissions and later team text on either side. If the team added content to a file GovKit created, keep that content and remove only the verified section.
- Stop before writing on edited, missing, malformed or duplicated managed boundaries in an existing shared file. Show the path and a reconciliation step. Never overwrite later edits with a whole-file backup. Avoid any new shared-file transformation without a precise inverse. If original bytes are indispensable, require protected recovery storage outside version control before the edit. Never embed original team content in a committed receipt.

## Installation and cleanup receipts

Keep the pack lock authoritative for its managed inventory. Add two versioned records with distinct lifetimes.

| Record | Contents and lifetime |
|---|---|
| `.govkit/installation.json` | Record the install identity, version, component, selected capabilities and agents. For each affected path record origin, owner, kind, initial existence, first action, latest installed digest and mode, observed edits, restoration instructions and created directories. Bind the current record to the relevant profile and lock when present. |
| `.govkit/retained-templates.json` | Inactive, minimal subset for later cleanup. Keep the originating install identity, template source and destination, eligibility evidence, last installed digest, mode and directory provenance, including any installer-created parents needed for later pruning. No active selection, executable instructions, secrets or original file contents. Omit when nothing qualifies. |

**Capture origin at the first write.** Track actual outcomes across [preset setup](../cli/preset_install.py), [standalone setup](../cli/setup_skill.py), [profile materialization](../cli/profile_store.py), [pack installation](../cli/pack_store.py), upgrades, capability changes and [calibration](../cli/calibrate.py). Keep the original ownership across refreshes, including when a template leaves the selection. Update the receipt in the same operation as the files it describes. Unchanged reapplication must leave its bytes and modification time intact. Separate user decisions from generated context. Never infer ownership just because a path passed through the shared writer. [Feature creation](../cli/cmd_init.py) uses that writer too.

**Eligibility is conservative.** Require a recorded creation at a previously absent path, approved template type and destination, no observed customization or replacement, and current bytes and mode matching the last verified installation. Carry forward observed edits even if a later comparison matches. GovKit cannot observe edits made and reverted between runs. Preserve uncertain cases. For completed cleanup, classify missing files as skipped and edited files as team-owned. Unresolved safety errors retain the receipt and block execution.

**Keep removal inactive.** Check [project settings](../cli/project_settings.py), discovery, setup, upgrade, doctor and calibration against a retained-only target. A leftover directory, historical record or cleanup receipt must not trigger installation behavior. A fresh install must surface pending cleanup before writing. Resolve it with a separate include or forget decision before overlapping paths can be reused. Never attach old deletion rights to a new install. Existing files after forgetting are pre-existing on reinstall.

**Support 0.27.0 without inventing history.** Use the validated lock, pinned resources and exact intact agent sections where ownership can be established. Preserve ambiguous templates, pre-existing files and unproven setup skills. Report any lack of exact restoration evidence. If a separator or original empty-file state is unknown, preserve ambiguous whitespace and the file. If ownership of active metadata cannot be established, give manual reconciliation steps before proceeding. `--include-templates` and `--forget-templates` cannot extend the authority of an earlier lock. An upgrade can record future creations but cannot retroactively establish earlier origin. Never offer broader cleanup merely because the CLI was upgraded.

## Execution safety

1. **Inventory locally.** Validate the target, lock, receipt schemas, scope, destinations and cross-references. Treat repository metadata as untrusted. Derive permitted paths independently from the agent layout, validated pack contents and supported template mappings. For retained entries, record the original pack ID, version, resource, destination and template digest. Recheck those against a reviewed, versioned catalog of eligible resources that ships with the CLI, even after the packs are gone. A catalog match establishes eligibility, never original creation. If provenance or catalog support is missing, preserve the file and explain why. Never allow a receipt to supply an arbitrary deletion path or a shell command. Reject unsafe paths, duplicates, path aliases, links, reparse points and escapes into other components. Never traverse a link or recursively delete a tree.
2. **Find dependencies.** Inspect GitHub Actions and Azure Pipelines, including [generated entry points](../cli/pipeline_store.py), for references to GovKit, selected gates, PDG reporting or authority checks. Block operations that break a known active dependency and identify the reference to reconcile. Distinguish inactive templates from callers. Report unverified provider settings and required checks separately. Never disable enforcement or call a provider to make changes.
3. **Show the exact plan.** Give a summary and path-level `remove`, `restore`, `preserve`, `skip` or `blocked` decisions with reasons. Include the receipt transition and directories. JSON includes a schema version, target, mode, readiness, dependencies, operations, diagnostics and digest. Redact original content. Bind the digest to canonical inputs, including the target, installation identity, cleanup mode, relevant current state, dependencies and proposed changes. Preview writes nothing.
4. **Recheck and execute.** Rebuild from disk after approval. Reject drift or blockers before any deletion. Reuse [staging and rollback](../cli/pack_store.py), revalidating each destination immediately before changing it. Serialize conflicting writers, stage replacements, verify results and retire active records last. Publish retained state as part of the same operation. Never execute a saved JSON action list.
5. **Recover safely.** Roll back only this run's changes on caught failures. Preserve concurrent edits and identify manual recovery paths. Specify a protected, temporary recovery journal for interruptions, with detection on restart and explicit reconciliation before further writes. Include pruning and receipt transitions in recovery. Do not promise multi-file atomicity. A successful repeat changes nothing. Return nonzero on blocked, stale, invalid or failed requests and report the actual outcome.

## Four implementation increments

| Increment | Work | Acceptance gate |
|---|---|---|
| 1. Track installation history | Review the ADR exception, eligible template list, receipt schemas and restoration rules. Integrate first-write recording into all supported installers and refreshes. Keep ordinary pack semantics and protect team data. | Prove absent, identical pre-existing, edited and skipped files remain distinguishable across setup, reapply, upgrade and capability changes. Failed installs leave no misleading receipt. |
| 2. Build read-only removal | Register `cli/cmd_unapply.py` in the [CLI](../cli/govkit.py) and keep planning independent of prompts and output formatting. Share one planner for all three modes, retained-only cases, dependency inspection, human output, versioned JSON and digests. | Snapshot tests show zero writes, deterministic plans and useful blockers. Include real 0.27.0 fixtures and a setup-only project. Execution stays unavailable until the next increment. |
| 3. Execute and recover | Add confirmation, digest validation, agent restoration, template cleanup, forgetting, receipt handoff, transaction recovery and reinstall safeguards. | Match every previewed operation. Inject failures before and after writes, receipt changes and cleanup. Prove drift, ambiguous ownership and concurrent edits cannot cause silent loss. |
| 4. Validate and document | Exercise packaged wheels and supported installation routes. Add a concise README removal section, a detailed guide, setup skill guidance and CLI help. Cover delayed cleanup, limitations, examples, CI disconnection and when to uninstall the CLI. | Run the release matrix below and the full repository suite. Record evidence, skips and unresolved risks in the plan before recommending release. |

### Verification during implementation

Extend [preset installation tests](../tests/test_preset_install.py), [project file tests](../tests/test_pack_project_files.py) and [setup skill tests](../tests/test_setup_skill.py) in increment 1. Review [guided installation comparisons](../tests/wheel_setup_smoke.py) for the new receipt, keeping the existing assertions about delivered resources. Add separate preview and execution tests in increments 2 and 3. In increment 4, add `tests/wheel_unapply_smoke.py` to the [wheel job](../.github/workflows/test.yml). Use original filesystem snapshots as the comparison baseline so the test can catch a mistaken ownership decision even when the receipt and preview agree.

### Increment 1 implementation record

The installer now writes [installation history](../governance/schemas/installation.schema.json) in the same transaction as the files it describes. The [retained template schema](../governance/schemas/retained-templates.schema.json) defines the future handoff. This increment does not create retained receipts or expose an `unapply` command.

- Across the focused suites, 1,740 tests passed after updating the onboarding expectations. Preset, manual pack, standalone setup, refresh and calibration tests cover first writes, skipped files, observed edits, unchanged reapplication and rollback. Existing installations gain no retroactive ownership of identical templates.
- An installed wheel passed all 18 manual onboarding checks, setup checks for all three agents, 37 pack installations and migration checks for three legacy installs and both presets.
- On a disposable copy of Toolcrib at `2aea2d1`, a Codex `spec-driven` install preserved the original application, CI, decision, CRLF instructions and an identical pre-existing template. A later edit to `TECH_STACK.md` survived upgrade. A second upgrade left the receipt bytes and modification time unchanged.

Windows verification, removal round trips and the full release suite remain pending.

### Increment 2 implementation record

The [CLI](../cli/cmd_unapply.py) now previews all three modes, including retained-only cleanup. The [planner](../cli/unapply.py) produces the human report and [versioned JSON](../governance/schemas/unapply-preview.schema.json) from the same path decisions. Preview exits nonzero when blocked. At this stage the CLI offered preview only. Increment 3 adds approved execution. There is no force flag.

- The [template catalog](../cli/unapply_templates.py) verifies eligible architecture and schema copies against bundled resources and CI templates against a provider and version allowlist. The default preview calculates the retained receipt in memory. It never writes it. Increment 3 extends forgetting to prune the receipt's empty installer-created parent when eligible.
- [Dependency inspection](../cli/unapply_dependencies.py) checks local workflow and pipeline files, generated integrations, literal local action and template references, selected gates and PDG calls. Dynamic expressions, external repositories, provider settings and required checks need separate review.
- The focused suites passed 1,299 tests, including 74 [preview tests](../tests/test_unapply.py). Snapshots check file bytes, permission bits, empty directories and modification times. They exercise all three agents, both presets, manual profiles and packs, setup alone, delayed cleanup, shared instructions, stale or invalid evidence, links and component boundaries.
- The [manual pack fixture](../tests/fixtures/unapply-0.27.0.json) captures files from the published 0.27.0 wheel. Offline wheel checks also covered standalone setup and both published presets before and after upgrade. Unverified active metadata blocks cleanup. Upgrading does not grant ownership of existing templates.
- On a disposable Toolcrib copy, the proposed Codex restoration matched the original CRLF bytes. The edited stack document and the identical pre-existing architecture template stayed protected in all modes.

The digest binds the target, local observations and decisions. It cannot authenticate a copied receipt. Execution must rebuild the plan from disk and independently recheck the destinations.

### Increment 3 implementation record

[Confirmed removal](../cli/unapply_execute.py) uses the same decisions as preview. Interactive execution shows a fresh plan and defaults to declining. Automation and JSON execution require the exact reviewed digest. The [result schema](../governance/schemas/unapply-result.schema.json) distinguishes a completed change, a no-op, a refusal, a clean rollback and a run that requires manual recovery.

- The [project writer lock](../cli/project_writer.py) serializes installation, refresh, calibration, generated pipeline writes and removal for the component. Approval covers file identity, mode, modification time and content. Execution rebuilds the plan under the lock, rechecks it after staging, verifies each destination and checks for new CI callers before retiring active records and committing.
- Default removal retains only eligible template history. Immediate and delayed inclusion produce the same tree on unchanged projects, as do immediate and delayed forgetting. Either cleanup can prune an empty installer-created `.govkit` directory. A retained receipt stays inactive and blocks a new installation until the team explicitly includes or forgets the templates. Reinstallation treats forgotten copies as pre-existing.
- The [recovery journal](../cli/unapply_journal.py) stores staged replacements, moved originals and an index in a private temporary directory outside version control on the project volume. If that location is unavailable, choose a suitable temporary directory before retrying. The [filesystem operations](../cli/unapply_files.py) refuse to overwrite an intervening file. Caught failures roll back the run's own changes in reverse order, including receipts and pruned directories.

**After an interruption**, stop writers and keep the temporary journal safe from cleanup. The project marker `.govkit-unapply-recovery.json` blocks further installation and removal. Verify its journal location, target and digest before inspecting `index.json`. Without `COMMITTED`, compare each affected path with its original and staged version, preserve concurrent work and reconcile the interrupted changes. With `COMMITTED`, verify the completed result and finish journal cleanup. Move the marker aside only after reconciliation, then preview again. GovKit never executes a saved journal or JSON plan. These steps cover process interruptions and cannot guarantee atomic recovery after storage loss.

**Verification.** The focused suites passed 1,815 distinct tests, including 127 [preview](../tests/test_unapply.py) and [execution](../tests/test_unapply_execute.py) tests. The removal cases cover both presets, all three agents, manual packs, standalone setup, delayed cleanup, inactive discovery, refusal of stale approval, concurrent edits, missing backups, interrupted publication, rollback through final pruning and a forced process exit.

An isolated wheel restored every original file in a disposable Toolcrib copy at `2aea2d1` after install, upgrade, default removal and delayed cleanup. It preserved the modified stack document, pre-existing identical template and CRLF instructions. The published 0.27.0 manual and preset fixtures blocked removal without writes. Unverified standalone setup stayed intact. GenAI with Azure Pipelines and both PDG options passed removal, forgetting, reinstall and inclusion for each agent. The forgotten gate template survived reinstallation and cleanup. Separate CLI processes refused setup and removal while another writer held the lock, then the approved removal succeeded after release.

### Increment 4 implementation record

The [README](../README.md#remove-govkit-from-a-project) starts with preview
and confirmation. The [removal guide](../docs/UNAPPLY.md) explains eligibility,
delayed cleanup, forgetting, reinstallation, CI and PDG dependencies, automation,
recovery and when to uninstall the CLI. The [setup skill](../cli/bootstrap/govkit-setup/SKILL.md)
and [CLI help](../cli/cmd_unapply.py) now describe the same choices.
[Documentation tests](../tests/test_guided_readme.py) run the interactive
README example and the guide's component-scoped JSON commands.

**Local verification on macOS with Python 3.12**

- Across the full suite and targeted reruns, 9,351 distinct tests passed
  and 51 skipped. Two path-sensitive upgrade and initialization tests
  passed when rerun outside a temporary folder named with the GovKit prefix.
  The Node integration tests passed after their fixture could reach npm.
  The remaining skips cover 15 Java/Maven, 19 .NET and 14 Go architecture
  checks with unavailable toolchains, plus three inapplicable agent-format
  cases. The [CI toolchain job](../.github/workflows/test.yml) covers the
  missing local toolchains.
- The [installed wheel matrix](../tests/wheel_unapply_smoke.py) exercises
  both presets, three agents, direct and guided installation, and empty and
  established components in 24 combinations. It covers GitHub and Azure,
  each PDG flag separately and together, optional agent architecture,
  upgrade, removal and repeat cleanup. Each case runs without a Git
  repository and compares files, permission modes and empty directories
  against the original tree, including the parent and sibling.
- The portable FastAPI and SQLite fixture includes existing CI, mixed line
  endings, a decision and an identical pre-existing architecture document.
  After inclusion, the 19 expected additional project files are the approval
  policy, the import-linter reference, five evaluation documents, eight
  guides and four planning templates. The test lists their exact paths
  independently of the installation receipt. A disposable Toolcrib copy at
  `2aea2d1` also preserved every original file and the team's later stack edit.
- Additional wheel cases cover standalone setup for every agent, manual
  profile and pack installation, active CI callers, feature creation,
  custom skills, later edits, deletion, rename, replacement, missing receipts,
  equivalent one-step and delayed outcomes, forgetting and reinstallation.
  The [migration checks](../tests/wheel_migration_smoke.py) verify that
  removal refuses legacy and migrated projects without writes.
- A separate interpreter with the published 0.27.0 wheel created setup,
  manual and both preset fixtures. The candidate preserved unverified setup
  and blocked unverifiable metadata, including after preset upgrades.
  CI checks the published wheel against the [fixture hash](../tests/fixtures/unapply-0.27.0.json)
  before running the candidate and baseline in separate environments.

**Release checks still required.** The Windows wheel path budget passed at
116 of 116 characters. The [native Windows job](../tests/wheel_windows_smoke.py)
runs standalone and delayed preset removal with legacy path limits enabled.
Confirm native Windows, both supported Python CI jobs and the toolchain
results on the PR before a release decision. Receipt checks cannot prove
authorship, providers require separate inspection and interrupted changes
can require manual reconciliation. No package version changed.

## Release criteria

- **Both presets and all three agents.** Exercise direct and guided installs on empty and established projects, GitHub Actions and Azure Pipelines, independent PDG flags and both together. Include manual packs, standalone setup, optional agent architecture, a monorepo component, a directory without Git and Windows path behavior.
- **Brownfield round trip.** Build a portable layered FastAPI and SQLite fixture with existing CI, architecture decisions, agent instructions and a template identical to the distribution. Snapshot its starting tree, including empty directories, permissions and mixed line endings. Install, upgrade and remove. Prove every original survives exactly and list any intentionally retained project assets. Use an additional run with later team edits, new features, nested instructions and custom skills. Repeat locally in a disposable copy of the Toolcrib sandbox at `2aea2d1`. CI must run independently of that local checkout.
- **Lifecycle equivalence.** With no intervening changes, immediate inclusion and default removal followed by inclusion produce identical trees. Verify default followed by forget matches direct forget. Exercise a delayed edit, deletion, rename, re-creation, repeat removal and reinstallation. Verify receipt-only state is inactive. A forgotten or missing receipt can never authorize template deletion.
- **Adversarial and recovery cases.** Cover invalid or copied receipts, manipulated locks, unknown destinations, unsafe links, duplicate blocks, edited owned skills, missing backups, a changed digest, interrupted writes and active CI references. Protect unrelated files even when their names resemble GovKit output. Verify no remote changes.
- **Backward compatibility.** Build fixtures with the published 0.27.0 wheel, then run the candidate wheel offline in a clean environment. Demonstrate conservative behavior with and without an upgrade. Refuse legacy and migrated installations without changing their existing commands.

**Proposals for review** · Review the initial list of eligible templates, the versioned catalog for retained entries and the recovery journal for interrupted writes. The default, delayed cleanup and forget behavior above are agreed. This plan does not change the package version or authorize publication.
