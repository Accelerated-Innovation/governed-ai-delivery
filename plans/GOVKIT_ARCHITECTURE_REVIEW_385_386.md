# GovKit architecture review

Reviewed 31 December 2026 at `00eecee` on `main` (GovKit 0.29.0). This is a review and proposal. The [Milestone 1 plan](MILESTONE_1_DEVIN_GROK_BUILD_PLAN.md) is the implementation source of truth for [#385](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/385) and [#386](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/386).

**Prioritize the pack-based installer and a safe way off legacy installations.** The maintainer is deprecating level-based installation. Keep existing users supported under the [published retirement policy](../docs/LEGACY_MIGRATION.md#deprecation-and-retirement-policy). New features can target profiles and packs exclusively. No new agent needs a level-based install, a marker or a second copy of its skills.

## The three changes I would make

### 1. Separate agent identity, layout and invocation policy

**Reproduced with a simulated registration.** I installed the Codex setup skill in a scratch directory. Its removal preview was ready. In memory I added the same layout under `devin`, then `grok-build`, rebuilding the inventory after each addition. Both previews blocked on conflicting ownership. No removal was executed.

The [setup inventory](../cli/unapply_inventory.py#L32) maps each path to a single agent, so the last registration wins. [Removal](../cli/unapply.py#L191) checks that name against the receipt. The [guided setup skill](../cli/bootstrap/govkit-setup/SKILL.md#L15) also assumes that `.agents` identifies Codex. A shared layout makes both assumptions invalid.

**Change.** Keep one canonical identity per agent. Reuse one frozen [layout](../cli/agent_layout.py#L29) for the three agents that share `AGENTS.md`. Use a small **Strategy** for display name, invocation syntax and manual-only metadata, backed by data where possible. Treat the translation from an explicit invocation policy to native metadata as an **Adapter**. Commands need the spelling, pack resolution needs the identity, and writers need the layout. Keeping those interfaces small lets a new agent extend the registry without adding branches throughout the CLI.

Use a path to find candidate agents, then verify ownership against the receipt and the expected setup bytes. Preserve unowned content and block conflicting evidence. Explicitly test pre-change receipts under different registration orders. This is the prerequisite for the two enhancements.

### 2. Isolate the preset installer's remaining dependency on levels

[Apply](../cli/cmd_apply.py#L208) loads an agent manifest before dispatching to the preset handler. [The preset prompt](../cli/apply_preset.py#L140) uses its options, and [asset selection](../cli/preset_assets.py#L146) still resolves Level 4 and optionally Level 5 to build packs. Removing the manifests today would break fresh preset installations.

**Change.** Put this translation behind a small **Adapter** that exposes supported choices and ordered assets to the preset installer. Select the shared Codex source and stack overrides there. Preserve the real agent ID in profiles, pack restrictions and receipts. Keep [lock replay](../cli/pack_store.py#L402) independent of bundled manifests. The new agents can use this adapter immediately. Replace its internals with direct pack declarations separately, before retiring the legacy bundle.

**Test.** Assert that both new agents can use guided setup, both applicable presets and the profile/pack commands. Reject level-based installs before prompting or writing. Keep the existing three agents' preset outputs stable and the historical legacy fixtures limited to their original agents.

### 3. Complete the transition from a marker to an independently upgradable profile

**Verified on 0.29.0.** I ran the two previews, digest-approved migration, pack verification and rollback on disposable FastAPI projects. Original files survived in all three cases. Each migration retained the marker and reported unverified enforcement parity.

| Input | Reviewed migration | Outcome after apply |
|---|---|---|
| Level 3, Claude Code | Default proposal, application governance | Pack verification passed. The marker still governs this partial migration. |
| Level 4, Codex | `--preset spec-driven` | Pack verification passed. Upgrade and removal preview refused without changes. |
| Level 5, Copilot | `--preset genai` | Pack verification passed. Upgrade and removal preview refused without changes. |

As a control, fresh Codex spec-driven and Copilot GenAI projects both passed `upgrade` and `pack verify` on the same 0.29.0 wheel. This is a same-version refresh test. A cross-version upgrade remains an acceptance test for finalization.

The [migration checks](../cli/project_settings.py#L110) require the original marker and migration records. [Pack replay](../cli/pack_store.py#L186) excludes retained native guidance. A [delivery refresh](../cli/preset_install.py#L347) reaches a [preview that refuses a marker](../cli/preset_install.py#L202). Simply deleting the marker would invalidate the evidence the installation still depends on.

**Change.** Extend the existing migration workflow with a separately reviewed finalization step. Preserve original agent identity, edited files, policy, authority, CI and rollback evidence. Establish which files the pack may refresh and what remains team-owned. Require each legacy obligation to have an accepted replacement or an explicit unresolved finding that blocks finalization. Use the normal profile, lock, resolution and installation receipt for the final state. See the [upgrade plan](DEVIN_GROK_BUILD_PLAN.md#separate-work-to-complete-migration) and [#220](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/220).

## Legacy maintenance outside the agent milestone

The earlier review prioritized these defects because they affect existing repositories. They still warrant targeted fixes while supported, especially where GovKit changes team text. Neither fix is a prerequisite for adding preset-only agents.

### Protect team files while the legacy writer is supported

**Observed today.** In a temporary project I ran Codex `apply --level 4` for a FastAPI API. It replaced `{{docs_area}}` with `backend` in a team skill, expanded `{{pii_keywords}}` in an unrelated `research/AGENTS.md`, and changed the same literal in team text above the managed block in root `AGENTS.md`. The equivalent fresh `--preset spec-driven` install preserved all three samples. This finding concerns the legacy path and matching token text.

[Legacy finalization](../cli/install_common.py#L472) delegates to [skill and rule templating](../cli/skill_templating.py#L98). Those functions discover destinations again by walking directories, including every `AGENTS.md`. A template expander therefore decides which files it may change. A wider rewrite for agent names or commands would extend the problem to ordinary prose.

**Change.** Give the installer sole responsibility for selecting destinations. Pass the renderer only GovKit-owned source bytes and explicit context. Render before computing a managed block's digest and before merging with team text. Reuse the existing [block protections](../cli/pack_store.py#L441). On recalibration, use verified owned paths and bounded blocks. Leave ambiguous files alone. This applies the single responsibility principle without another writer.

**Regression test.** Seed the three samples above, run apply twice, refresh the stack, upgrade and recalibrate. Compare every team-owned byte and verify the intended managed tokens still expand. Include a team skill beside a GovKit skill, an edited block and a conflicting destination.

### Limit stack fixes to the affected commands

**Observed today.** The legacy commands assemble different subsets of the same operations.

| Legacy command | Stack rule overrides | Scoped destinations | Reproduced outcome |
|---|---|---|---|
| [apply](../cli/cmd_apply.py#L127) | Yes | Yes | Five rules under `src/orders/` plus root guidance |
| [stack apply](../cli/cmd_stack.py#L119) | Yes | No | Reapplying `python-fastapi` also created five root-level layer files |
| [upgrade](../cli/cmd_upgrade.py#L180) | No | Yes | On Databricks, a forced refresh restored dbt rules for all three agents |

For Codex, upgrade added `models/{staging,intermediate,marts}/AGENTS.md` beside the existing medallion rules. Claude Code and Copilot replaced the Bronze instruction with Staging. The [upgrade overlay helper](../cli/cmd_upgrade.py#L35) restores stack documents only. Preset refresh follows a separate path. These results do not establish a preset refresh defect.

**Maintenance scope.** Reuse the existing destination helper for the stack refresh and apply the selected rule overrides on upgrade. Cover both regressions with the original agents. Leave any stale files containing team edits for manual reconciliation. A shared legacy and preset writer would add coupling just as one path is being retired.

## Duplication and architecture beyond the installer

- A syntax-tree comparison of 1,010 function bodies spanning at least five lines across 161 top-level Python modules in `cli/` found no identical whole bodies after excluding leading docstrings. This narrow check misses fragments, renamed variables and repeated decisions. For example, [collision detection](../cli/pack_resolution.py#L92), [preview](../cli/preset_selection.py#L196) and [installation](../cli/pack_store.py#L129) each decide whether a skill applies to a project type.
- The 39 agent-tree `SKILL.md` files contain 14 unique byte sequences. Twelve skills are identical across all three agents. The remaining skill, `govkit-fix-record`, differs by one invocation prefix. [ADR 0046](decisions/0046-planning-skills-in-gherkin-delivery.md) explains the intentional legacy copies. Preserve compatibility and add **zero** new skill trees.
- [Command registration](../cli/govkit.py), the [pure pack resolver](../cli/pack_resolution.py) and [check registry](../cli/check_runner.py) already separate dispatch, policy and execution. The command and strategy patterns work well here. There are exceptions to the inward dependency rule. Both preset modules import private starter helpers from [cmd_init](../cli/cmd_init.py#L33), and [verify-contract](../cli/cmd_verify_contract.py#L36) imports another command while repeating part of its authority handling. These are narrower maintenance concerns. Keep contract verification outside this feature.

The SOLID test for the design is practical. The renderer has one responsibility. New registrations extend behavior without editing every caller (open/closed). Any implementation of a shared layout must preserve the same destination and ownership guarantees (substitution). The resolver only needs a canonical ID, so it should have no dependency on rendering or argparse (interface segregation and dependency inversion).

## Evidence and limits

I built a wheel from the reviewed checkout. The local virtual environment identified its installed distribution as 0.25.0, so I used the fresh wheel's 0.29.0 metadata for source tests and its code for temporary installs.

| Check | Outcome |
|---|---|
| Agent layout, setup, native skills, presets, overlays and legacy resolution | 925 tests passed |
| Verification commands, contracts, checks, resolution, baselines, invocation and upgrades | 282 tests passed |
| Removal, skill templating, change verdicts and native skill regressions | 216 tests passed |
| Fresh wheel installs followed by `govkit pack verify` | 16 of 16 passed |

The **1,423 targeted tests** passed on the existing code. The ownership and rule-placement reproductions above exercise additional cases. The install matrix covered both API presets on the existing three agents, plus Codex CLI projects, React, Angular, Next.js and both supported data stacks where applicable. The largest sampled Codex `AGENTS.md` was 12,809 bytes. The spec-driven FastAPI root was 11,508 bytes.

The migration follow-up covered 101 additional tests. The first run passed 98. Three subprocess pilots rejected the preview digest when the isolated interpreter picked up the older 0.25.0 package metadata. All three passed when rerun with the 0.29.0 wheel in a temporary environment. Use the same GovKit build for preview and application.

In a separate Codex fixture with a measured contract, the CLI returned `done` (0) before a scenario changed from 200 ms to 900 ms and `escalate` (3) afterward. The first reason was `definition-changed`. This verifies the comparison in the fixture. No live Devin or Grok Build session was run. The review sampled high-impact paths and did not run the full repository suite.
