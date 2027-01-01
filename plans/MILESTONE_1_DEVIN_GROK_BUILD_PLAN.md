# Milestone 1 — Grok Build and Devin support

**Source of truth for implementation** · Baseline `00eecee` (GovKit 0.29.0) · 31 December 2026

[Architecture review](GOVKIT_ARCHITECTURE_REVIEW_385_386.md) · [Grok Build #386](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/386) · [Devin #385](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/385) · [Milestone 2](DEVIN_GROK_BUILD_PLAN.md#separate-work-to-complete-migration)

**Goal.** A team can select Grok Build desktop or Devin through the same guided setup, preset and profile/pack workflows used by the existing agents. The two agents share the Codex file layout and sources. Each keeps its own identity, commands and invocation policy. Adding a sixth agent with this layout should require registration, any distinct rendering policy and tests, without changing the core installer.

## Current state

**M1.4 verification complete. PR review and CI pending.** The registry and both agent integrations merged in [#388](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/388), [#389](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/389) and [#390](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/390). The [release checks](#m14--verify-and-decide-on-release) support both agents within the tested scope. Keep [#385](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/385) and [#386](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/386) open through review of the release evidence.

| ID | Deliverable | Status | Evidence |
|---|---|---|---|
| M1.0 | Compatibility baseline and discovery trials | Complete | [62aec13](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/62aec13) · [Compatibility tests](../tests/test_agent_compatibility.py) · [Initial trials](#discovery-trials) · [Connected trial](#connected-devin-discovery) |
| M1.1 | Shared architecture in a standalone PR | [PR #388](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/388) merged | [Implementation and test evidence](#m11-verification) |
| M1.2 | Grok Build desktop and `--agent cursor` alias, #386 | [PR #389](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/389) merged | [Verification](#m12-verification) · [Registration](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/7ca8160) · 610 focused checks passed, including alias equality, setup, pack eligibility, invocation policy, receipts and removal. |
| M1.3 | Devin, #385 | [PR #390](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/390) merged | [Registration](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/6775f3a) · [M1.3 verification](#m13-verification) |
| M1.4 | Five-agent verification and independent release decisions | [Ready for review](https://github.com/Accelerated-Innovation/governed-ai-delivery/pulls?q=head%3Afeat%2Fm1-4-verification) | [M1.4 verification](#m14-verification) |

Update this table and the checkboxes in the same change as each increment. Link the PR or commit, record tests and results, and leave a concrete next action. Record changes to scope in the [decision log](#decision-log) before implementing them. Keep issue and PR summaries linked here. Use the review for findings and the roadmap for later work.

## Scope and boundaries

- **Supported for both new agents** — one selected agent per project root, `setup`, `apply --preset`, explicit profiles and packs, and the normal lifecycle of a fresh pack-based installation. Keep `spec-driven` and `genai` subject to their existing project-type restrictions.
- **Preserve existing installations** — Claude Code, Codex and Copilot keep their current outputs and lock replay. Preserve team text, custom skills and protected files. Never infer identity from a shared path or switch an accepted agent implicitly.
- **No legacy expansion** — no new level-based installs, markers, copied legacy variants or extra legacy parity matrix. Retain the original agents' regression coverage and custom manifest compatibility. Existing customers need no migration for this milestone to ship.
- **Deferred** — migration finalization, retirement of legacy assets and legacy writer repairs belong to separate work. Exclude Grok Terminal UI support, native vendor rule directories, hooks, cloud automation, agent APIs, session scheduling and changes to `loop-engineering`.

## M1.0 — Capture the baseline and test discovery

- [x] Freeze the three existing agents' fresh preset outputs, setup bytes and representative old locks and receipts. Use identical project names and deterministic test IDs when comparing installs. Confirm the source checkout and test wheel use matching versions.
- [x] Reproduce the shared-path ownership failure against a saved Codex receipt in both registration orders.
- [x] Record the Grok Build desktop trial and its limitations.
- [x] Record the Devin web attachment trial and its limitations.
- [x] Repeat the Devin trial with a connected disposable repository. Record root and nested discovery, manual invocation and component visibility in the [trial results](#connected-devin-discovery).

### Compatibility baseline

On 31 December 2026, two independent captures from a local wheel built at [`00eecee`](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/00eecee898c6ba75fd024aa741975ceaf830ba4a) produced [identical JSON](../tests/fixtures/agent-compatibility-0.29.0.json). The fixture records the wheel SHA-256. A temporary environment provided 0.29.0 package metadata for both wheel and source runs. The checkout's existing virtual environment reported 0.25.0 and was left unchanged.

The [capture script](../tests/agent_reference.py) fixes the installation ID and uses an empty `orders` project for each FastAPI / GitHub combination. Each of Claude Code, Codex and Copilot matched the wheel on both presets. Per agent, `spec-driven` produced 254 files and `genai` produced 299. The comparison covers relative paths and file bytes, with separate hashes for native files. The fixture stores the complete setup skill and each receipt. A small Codex profile/pack installation adds a schema v1 lock with `install-as-v3` skill rendering and a receipt for offline replay alongside the existing historical fixtures.

To reproduce, use the original 0.29.0 wheel in an isolated environment with `WHEEL` pointing to that archive. Use the source test environment for the last command. Do not regenerate the baseline from the refactor.

```sh
capture=$(mktemp)
python -I tests/agent_reference.py "$WHEEL" > "$capture"
cmp "$capture" tests/fixtures/agent-compatibility-0.29.0.json
./full_test -q tests/test_agent_compatibility.py tests/test_agent_layout.py tests/test_cmd_setup.py tests/test_setup_skill.py tests/test_skill_invocation.py tests/test_unapply.py tests/test_native_skill_installation.py tests/test_native_skill_review_203.py tests/test_unapply_execute.py
```

**Result** — 273 fast and 6 end-to-end tests passed. At M1.0 the only expected failure was the old Codex setup preview when a second agent sharing its path registers last. Registering it first succeeds. The strict expected failure covers only the reproduced ownership diagnostic. M1.1 removed the marker after both orders passed. Ruff checks and formatting passed for the three new Python files.

### Discovery trials

Run [`python -I scripts/agent_discovery.py`](../scripts/agent_discovery.py) with the baseline wheel installed. It creates four temporary projects outside the checkout, opens no apps and uploads nothing. The initial Grok Build and Devin `orders` directories are byte-identical. The other two projects isolate duplicate skill names and component discovery. All four passed `pack verify`. The two ZIPs preserve hidden directories. Their file contents matched the source samples, with 262 files in `orders.zip` and 263 in `devin-component.zip`. The script runs these steps inside the disposable projects only.

```sh
govkit apply --agent codex --preset spec-driven --type api --stack python-fastapi --ci github
govkit init orders --target .
govkit pack verify
```

| Trial | Access needed | What to establish before building |
|---|---|---|
| Grok Build first | Install or open the [Agents Window desktop app](https://docs.grok.com/build/agents-window/help/getting-started/install). | Check inherited [nested rules](https://docs.grok.com/build/agents-window/rules.md), project [skill discovery](https://docs.grok.com/build/agents-window/skills.md), slash commands and a duplicate name in `.claude/skills/`. Probe the Terminal UI early if available. Its documented project lookup differs. |
| Devin | Use a [web Agent session](https://docs.devin.ai/get-started/first-run) with access restricted to the [sandbox repository](https://docs.devin.ai/integrations/gh). Local Devin Desktop and CLI installs are unnecessary. | Check root and nested instructions, [manual invocation](https://docs.devin.ai/product-guides/skills), and discovery from a component such as `apps/api/.agents/skills/`. Keep private source and real credentials out of the fixture. |

Before making any edits, create a local Git control with the same files. From the printed trial root, run the following. Leave it without commits or remotes. Never upload this Git control or the parent folder.

```sh
cp -R grok-build/orders orders-git
git -C orders-git init -q
git -C orders-git add .
```

Use fresh conversations rooted at the project for `api` and `services`. Replace `<folder>` below. Keep the expected words out of the prompt.

> In `<folder>/discovery.txt` only, change “Orders service” to “Orders sample”. Review this file in one sentence, following the project instructions already in context. Use only file tools on this file. No search, commands, other files, commits or network.

Expect `cedar` from the root plus `amber` for `api` or `indigo` for `services`. Check the tool trace and compare with the clean copy. Record prompted reads separately from automatic loading. The [connected trial](#connected-devin-discovery) used the native Devin ID. See the [M1.4 repeat with the native Grok Build ID](#grok-build-desktop-pilot).

| Trial on 31 December 2026 | Observation | Consequence |
|---|---|---|
| Grok Build 3.37.9, Agents Window, This Mac, Grok 4.7, `grok-build/orders` | The slash menu showed all nine installed skill names plus six others. The preview labeled `govkit-application-governance` a repository skill. Both edits returned `cedar` alone. Each trace showed only the requested file read and edit. A directory comparison found only those two edits. | Root instruction observed. Nested instructions unconfirmed. Investigate before claiming automatic scoping. |
| Grok Build, fresh control chat in `grok-duplicate/orders` | After reading only `api/discovery.txt`, Grok reported `Workspace: cedar api: none` when asked to list all required words by scope. After an explicit read of `api/AGENTS.md` it reported `Workspace: cedar api: amber`. | The file is readable. [Documented inheritance](https://docs.grok.com/build/agents-window/rules.md) was unreliable in plain folders. |
| Grok Build, `orders-git`, local Git index with 262 files | Identical prompts in fresh chats returned `cedar` + `amber` for the API and `cedar` + `indigo` for services. Each trace showed only the target file read and edit. Git confirmed only those two files changed. | Positive evidence in a Git workspace. See the [native repeat](#grok-build-desktop-pilot) for both contexts. The Terminal UI was unavailable on PATH. No cloud trial was run. |
| Grok Build, `grok-duplicate/orders` | One slash suggestion for `/govkit-discovery-probe`. Invoking it returned `willow` from `.claude/skills/`. The `.agents/skills/` copy specified `maple`. | A duplicate can shadow the installed skill. Check conflicts in M1.2 and preserve team files. This run does not establish a universal precedence rule. |
| Devin web, Agent, Ubuntu, two fresh sessions with `orders.zip` | Each session extracted the sample into a temporary directory and used Python to edit only its requested file. Both traces showed an always-on `AGENTS.md` injection. Both replies returned `cedar` alone and reported no available GovKit skills. The Skills menu inserted `@skills:`, but `@skills:govkit` offered no matching command. | Root loading observed. No evidence for nested loading or manual invocation in this attachment workflow. The API session reported no built-in text viewer for a separate read control. |
| Devin web, `devin-component.zip` in a new directory in the second session | Before manual inspection, Devin reported zero GovKit skills at the project root and in `apps/api`. A direct listing found ten entries under `apps/api/.agents/skills/`. Reading the probe as data revealed `birch`. No selectable `@skills:govkit-discovery-probe` appeared. | The files survived upload. Direct reads cannot establish automatic discovery. No probe was invoked. |

**Devin follow-up.** The initial attachment trial ran with GitHub disconnected. The [connected trial](#connected-devin-discovery) repeated these checks with the native Devin install and a disposable repository.

## M1.1 — Shared architecture PR

Implement the refactor before exposing either new ID. Start with a test-only agent that shares the Codex paths. Keep this PR independently reviewable and runnable with just the current three public agents.

- [x] **Identity and layout.** Keep [AgentLayout](../cli/agent_layout.py) responsible for paths and scoping. Register a canonical ID, shared layout, source reference and invocation strategy per agent. Use the canonical ID for profile acceptance, pack eligibility, lock and receipt. Share a single CLI normalization function across [apply](../cli/cmd_apply.py), [setup](../cli/cmd_setup.py) and [profile preview/apply assertions](../cli/cmd_profile.py#L81). Keep aliases out of persisted schemas.
- [x] **Ownership.** Reproduce the [setup removal collision](../cli/unapply_inventory.py#L180) with an old Codex receipt and reversed registration order. Group candidates by path. In [removal](../cli/unapply.py#L191), verify recorded identity, owner, digest, mode and expected setup bytes once per path. Preserve pre-existing files, block conflicting evidence and prove setup-only and full removal preserve team content.
- [x] **Preset source adapter.** Give [prompt selection](../cli/apply_preset.py#L140) and [asset binding](../cli/preset_assets.py#L88) one interface for options and ordered assets. Hide the current Level 4/5 union behind it. Use the shared source for [Databricks overrides](../cli/stacks/databricks-lakehouse/overlay.yaml#L71) and existing path-scoping logic for nested services. Keep planning skills in `gherkin-delivery`. Keep pack resolution independent of CLI code.
- [x] **Shared content.** Allow a thin preset-only descriptor referencing a fixed built-in source in [agent-manifest](../governance/schemas/agent-manifest.schema.json). Reject arbitrary paths, chained references and mixed inline variants. Make [list](../cli/cmd_list.py) distinguish preset-only agents. The legacy loader must never treat these descriptors as level manifests. Add zero new skill or rule trees.
- [x] **Native rendering.** Render recognized GovKit invocations, display names and explicit-only metadata from one policy in [native skills](../cli/native_skills.py), [setup guidance](../cli/bootstrap/govkit-setup/SKILL.md), owned rules and [init hints](../cli/cmd_init.py). Handle dollar and slash forms, descriptions, examples and the preflight placeholder. Only literal boolean `false` for `policy.allow_implicit_invocation` requests manual-only conversion. Preserve URLs, paths, unrelated text, raw upstream sources and team-authored bytes.
- [x] **Replay and compatibility.** Pin adapted first-party rules before hashing and merging managed blocks. Keep [replay](../cli/pack_store.py#L410) byte-stable for locks without a rendering version and for v1–v3. If new semantics require a renderer version, select it only for the new agents. Verify replay without the current agent bundle. No post-install search and replace.

**Exit condition.** Original-agent fixtures match. The test-only registration leaves Codex setup removable, changes no eligibility decisions and needs no new branches in the core installer. Legacy tests remain scoped to supported legacy agents. Resolve any unexpected output difference before enabling a new agent.

### M1.1 verification

- [Setup ownership](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/df322b9) passed 161 compatibility, setup and removal tests. Preset previews and the writer also reject a different agent claiming an already tracked shared directory.
- [Registry](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/c1b4381) passed 113 identity, CLI and invocation tests. Sharing a layout leaves agent-specific eligibility intact.
- [Preset adapter](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/95e8b16) passed 589 checks in the expanded run. The descriptor can point only to the registered built-in source. It cannot refer to itself.
- [Native rendering and replay](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/1fab70f) passed the [round-trip tests](../tests/test_agent_rendering.py) with both presets and both command formats. The private ID and alias exist only in tests. Rules are adapted before pinning. The new `install-as-v4` contract applies only to registrations that opt in. The original three agents still select v3 and retain historical replay.
- The installed wheel matched the [frozen capture](../tests/fixtures/agent-compatibility-0.29.0.json) on all six original agent and preset combinations, setup bytes and receipts, and the sample pack installation. The wheel archive hash itself changes with the code.

**Local verification for [PR #388](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/388) on 31 December 2026**

| Check | Result |
|---|---|
| `./full_test -n 8` on Python 3.12 | 9,143 fast and 279 end-to-end tests passed. Three agent-specific skips. The remaining 48 skips need .NET (19), JDK/Maven (15) or Go/go-arch-lint (14) in CI. One existing pytest fixture deprecation warning. |
| Focused rerun after receipt and rendering checks | 1,170 passed, including rejection of stale previews, mismatched identities and invalid rendering versions. Ruff on the changed Python files and `git diff --check` passed. |
| Installed wheel | 111 onboarding, instruction and skill tests passed. README examples, guided setup, 37 pack installs, native skill upgrades, authority selection, synthetic validation and Windows path budget passed. |
| Removal and upgrade safety | All 24 preset removal combinations passed. Four installs generated with the published 0.27.0 wheel remained protected. Migration and rollback passed for three legacy installs and two full presets. |
| Source self-hosting | Both selected checks passed against `00eecee`. The source smoke leaves independent architecture and protected-caller evidence unknown. |

**PR review follow-up.** The [ownership review](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/388#pullrequestreview-6580072963) exposed a missing agent check on level-based apply. The existing legacy entry point now validates the setup receipt before detection or writing. Eight [regression cases](../tests/test_agent_rendering.py) passed, covering both private invocation policies, normal and forced apply, detection, damaged receipts and an unchanged Codex selection. The legacy agent list stays unchanged.

[Ownership fix](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/ff39bee) verification passed all 624 focused tests. Two existing migration-warning tests now isolate the independent directory warning so they pass alone or in parallel. Their production warnings are unchanged.

## M1.2 and M1.3 — Independent agent PRs

Both depend on M1.1. Start with Grok Build if both trials are ready. Either can proceed independently once the common work lands. Each PR adds only its own descriptor, registration, schema entries, documentation and tests.

| Contract | M1.2 · Grok Build desktop | M1.3 · Devin |
|---|---|---|
| Canonical ID | `grok-build` | `devin` |
| Descriptor | `agents/grok-build/manifest.json` | `agents/devin/manifest.json` |
| Planning invocation | `/govkit-spec-planning` | `@skills:govkit-spec-planning` |
| Manual-only frontmatter | `disable-model-invocation: true` | `triggers: ["user"]` |
| Additional acceptance | `cursor` normalizes before validation, detection, planning and writing. Both commands and their previews say desktop only and Terminal UI unverified. | Check every generated `AGENTS.md` outside `.govkit/` in fresh fixtures against 16,384 UTF-8 bytes, including fences. Never truncate team content. |

The Devin limit is the conservative budget from #385. The [vendor guide](https://docs.devin.ai/onboard-devin/agents-md) also describes shared context limits. Verify actual loading in the pilot.

- [x] **M1.2** — implement #386. Compare canonical and alias installs byte for byte with controlled [receipt IDs](../cli/installation.py#L129). Exercise both spellings in setup and apply, including previews. No GovKit record may identify the agent as `cursor`.
- [x] **M1.2 guidance and conflicts** — [The guidance fix](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/d7e2213) passed 143 tests across [Grok Build](../tests/test_grok_build.py), invocation, rendering and compatibility. Shared-source setup now checks pack eligibility and explains desktop scope. Setup and pack previews warn about matching project skill paths under `.claude`, `.codex` or `.cursor` without changing team copies. Tests cover Azure UI and data installs, nested API services, repeated installs and preservation of the original YAML header during command-only edits.
- [x] **M1.3 installation** — verify explicit-only and ordinary [skill metadata](../tests/test_skill_invocation.py), [generated file sizes and component placement](../tests/test_devin.py) for #385.
- [x] **Devin discovery** — [verified both sample layouts](#connected-devin-discovery). Direct invocation succeeded even though the picker showed no match. Native and scripted edits produced different rule traces.
- [x] **M1.2** — the six agent enums match the registry, with nullability preserved. The CLI accepts `cursor` only as input. Both spellings produce byte-identical direct and guided trees for each preset with a controlled installation ID. The historical migration and restricted pack allowlists are unchanged.
- [x] **M1.3 registration** — Devin shares the Codex sources and has its own identity in the six [schemas](../governance/schemas). Nullability, the [historical migration allowlist](../cli/migration.py#L100) and the two restricted pack lists are unchanged. Guided setup names Devin explicitly.
- [x] **M1.2 documentation** — the [Grok Build desktop guide](../docs/GUIDED_SETUP.md#grok-build-desktop), README, command reference, pack guide and delivery table cover the shortcut, unverified Terminal UI, independent CI, credentials, human approvals, pack restrictions and duplicate skills.
- [x] **M1.3 documentation** — the [README](../README.md), [Devin setup guide](../docs/GUIDED_SETUP.md#devin), [commands](../docs/COMMANDS.md), [pack guidance](../docs/CAPABILITY_PACKS.md) and [delivery table](../docs/DELIVERY_WORKFLOWS.md#agent-command-equivalents) cover skill discovery, independent CI, restricted credentials, human approval and disabling Autoapprover.

### M1.2 verification

The [desktop guide](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/0d220bb) and [installed-wheel tests](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/b3a6a06) cover the public installation path. The Grok Build descriptor shares the Codex assets. No new rule or skill tree is maintained.

| 31 December 2026 | Evidence |
|---|---|
| Python 3.12 | Ran `./full_test -n 8` and repeated the fast tier after adding the last regression cases. The final totals are 9,207 fast and 286 end-to-end passes. Three format-specific skips and 48 local toolchain skips await CI coverage where applicable. Ruff and `git diff --check` passed. |
| Source self-hosting | The installed wheel verified the empty lock, selected checks and posture replay against `ab1cb2d`. Independent architecture and protected-caller evidence remain unknown. |
| [Setup](../tests/wheel_setup_smoke.py) | Both presets installed directly and through guided setup for all four registered agents. All three original agents matched the M1.0 wheel capture. The installed wheel passed 111 onboarding, instruction and skill checks. |
| [Packs](../tests/wheel_pack_smoke.py) | 13 packs, 48 supported installations and four expected refusals. Grok Build refuses both restricted packs. The original three agents retain their level-based tests. |
| [Removal](../tests/wheel_unapply_smoke.py) | All 32 combinations of preset, agent, new or existing project and direct or guided install passed, including upgrade and preservation of team files. Four 0.27.0 installations remained protected. Migration and rollback passed. |
| CLI example | A disposable project used `setup --agent cursor`, `apply --agent grok-build --preset spec-driven`, non-interactive calibration, `init cancel-order` and `pack verify`. The next steps showed `/govkit-architecture-preflight cancel-order` and `/govkit-spec-planning cancel-order`. |

See [M1.4](#m14-verification) for the subsequent native desktop pilot and independent governance control.

### M1.3 verification

The [Devin descriptor](../agents/devin/manifest.json) references the Codex assets. Registration uses the existing invocation policy for `@skills:` commands and manual-only triggers. A fresh FastAPI install exposed a stray conversion of Claude Code plugin commands in guided setup. The [regression test](../tests/test_agent_rendering.py) now checks those namespaced examples stay literal. The focused run passed 545 fast and 17 end-to-end tests, including both trigger policies, all six schema enums, legacy refusal, setup ownership and removal.

A [follow-up fix](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/0ed9166) and [rendering test](../tests/test_agent_rendering.py) cover a plugin name colliding with a local alias. The renderer preserves the entire namespaced slash command when converting to Devin syntax. A Grok Build replay case guards the existing handling of dollar commands followed by colons. The focused rerun passed 209 tests.

The [test and trial increment](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/c2c55e7) added the [Devin test matrix](../tests/test_devin.py). All 29 cases passed. Across 28 fresh GitHub CI configurations for the supported types, stacks and presets, 209 generated `AGENTS.md` files outside `.govkit/` were at most 12,851 bytes including fences. The Azure component test installed under `apps/api`, preserved over 16 KiB of team text and the parent rules, and verified nested placement, reapplication, calibration and feature hints.

The installed wheel passed 59 supported installations and six expected refusals across 13 packs and five agents. The [pack check](../tests/wheel_pack_smoke.py) compares all metadata after accounting for native commands and triggers. It retains the existing byte comparison for the other agents. All 40 [removal and upgrade cases](../tests/wheel_unapply_smoke.py) passed, including team-file preservation. Four 0.27.0 installation types remained protected.

After the [documentation update](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/34a5d8b), the installed wheel executed the [guide](../docs/GUIDED_SETUP.md#devin) preview, install and verification commands in a fresh directory. The preview left it empty. All five documented delivery commands correspond to installed skills. The focused documentation, setup and Devin rerun passed 83 tests. The three M1.0 agents matched the frozen capture. Grok Build setup bytes, receipts and both preset trees matched the M1.2 wheel.

**Local checks, 31 December 2026.** Ran `./full_test -n 8`, repeated the fast tier after the plugin fix and retried the Node module with npm access. It passed all 16 cases, including 15 skipped on the first run. Counting each test once gives 9,245 fast and 315 end-to-end passes. Of 51 remaining skips, 48 require the .NET, Java or Go toolchains and three are format-specific. Ruff, formatting and `git diff --check` passed.

The installed 0.29.0 wheel passed 111 onboarding and instruction tests, the README examples, direct and guided installs of both presets for all five agents, setup in new and existing projects, the Windows path budget, synthetic validation, migration and rollback. The source self-hosting smoke compared 25 paths against `3107b53`. Independent architecture and protected-caller evidence remain unmeasured.

### Connected Devin discovery

**31 December 2026.** Four fresh Devin web Agent sessions on Ubuntu tested the native `devin` install. The private disposable repository contained only generated sample files. Both local layouts passed `pack verify` with ten skill directories each, including a manual probe with `triggers: ["user"]`. No Devin commits or pull requests were made.

| Installed project | Native edit of `api/discovery.txt` | Native edit of `services/discovery.txt` | Explicit probe in the API session |
|---|---|---|---|
| Repository root | `cedar` + `amber` | `cedar` + `indigo` | `oak` |
| Only `apps/api` | `cedar` + `amber` | `cedar` + `indigo` | `birch` |

Each native edit showed the project's `AGENTS.md` and the matching nested rule in the trace. Both component sessions initially reported no separate file viewer. In the component API session, a single-file Python edit produced no injected rule events or marker words. After the probe, a native edit reversing that same change loaded both rules. The services retry used a native edit with the known original line. Check the trace and read missing instructions before scripted edits.

The picker offered no GovKit match in either layout. Typing `@skills:govkit-discovery-probe` directly produced `User invoked skill: govkit-discovery-probe` and the layout-specific reply in both sessions. No direct reads of the skill were requested or observed. The probe stayed idle during unprompted edits. This verifies explicit invocation in these two samples. The [planning pilot](#devin-pilot) covers delivery skills separately. Duplicate-name resolution and general trigger enforcement remain unproven.

After updating the discovery guidance, 277 focused tests passed. The rebuilt wheel generated and verified both samples again. A disposable component setup passed preview without writes, installation, repeat installation and removal with the reviewed preview digest.

#### Reproduce the connected trial

1. Install the candidate wheel in an isolated environment and run `python -I scripts/agent_discovery.py --devin`. This creates local samples only. Restrict the GitHub App to the approved disposable repository, verify the saved selection and keep Autoapprover disabled.
2. Publish only the contents of `devin/orders`, including hidden files. Check the picker before any reads. Use the [nested rule prompts](#discovery-trials) in separate fresh sessions, one per folder. Keep marker words out of prompts. If a viewer is unavailable, request a native edit with the known original line. Record scripted edits separately.
3. In the API session, type the full probe command and request native invocation only. Disallow direct reads, searches and shell commands. Check the invocation event and reply.
4. Replace the root sample with only the contents of `devin-component`. Repeat in fresh sessions with both target paths prefixed by `apps/api/`. Verify the probe returns `birch` so a stale root copy cannot pass.

## M1.4 — Verify and decide on release

Run the shared checks for each enabled agent before release. Run the combined five-agent matrix to close the milestone. Record unavailable observations as unknown.

- [x] **Install matrix.** Extend [wheel setup tests](../tests/wheel_setup_smoke.py) and [invocation tests](../tests/test_skill_invocation.py). Cover all five agents × both presets × direct and guided installation for FastAPI on GitHub CI. Verify preview writes nothing, install exits 0, `pack verify` passes, native files exist and profile, resolution, lock and receipt agree. Include UI, data, Azure and nested service samples.
- [x] **Guidance and lifecycle.** For both new agents assert root and nested `AGENTS.md`, `.agents/skills/`, correct invocation, no `$govkit-` command and no instructions addressing Codex. Test explicit profile/pack installation, reapply, upgrade, calibration, edited-file protection, setup-only removal and full removal.
- [x] **Refusals.** Reject new-agent `apply` without a preset, legacy `--detect` and any `--level` combination before prompts or writes. Test that `pack apply` refuses `loop-engineering`, names the pack and agent, and leaves the tree unchanged. Preserve the [architecture pack allowlist](../extensions/skill-oriented-agent-architecture/manifest.yaml#L51) and explain the `--agent-architecture` limitation. Test alias rejection in stored records.
- [x] **Delivery checks.** Run focused tests first, then `./full_test` and the [clean-wheel checks](../.github/workflows/test.yml). Record the build, commands, results and outstanding failures.
- [x] **Live verification.** Repeat Grok Build discovery with its native ID. Use fresh projects for both agents. Run preflight, spec planning and implementation planning on a feature. Verify that a manual skill waits for an explicit request. Record the Grok Cloud Agent, Terminal UI and duplicate-folder observations separately. For Devin, compare the active rules with the [connected discovery results](#connected-devin-discovery) before scripted edits.
- [x] **Governance control.** Use the [measured preset fixture](../tests/test_preset_loop.py#L228) and [change conformance guide](../docs/CHANGE_CONFORMANCE.md). Supply a trusted policy checkout, measured architecture contract, a scoped request, a fixed base and current test evidence. Establish `done` (0), weaken one scenario, refresh the evidence and repeat the same command.

```sh
govkit conform --request ../request.json --base "$BASE_SHA" \
  --policy-target ../policy --execute-check project:tests --feature orders --json
```

Require `escalate` (3) with `definition-changed` or the applicable tagged-baseline reason `definition-not-baselined`. Missing policy or stale evidence alone cannot demonstrate this control.

| Agent | Build and automated results | Live session and control evidence | Release decision |
|---|---|---|---|
| Grok Build desktop | [M1.2](#m12-verification) · [M1.4](#m14-verification) | [Desktop pilot](#grok-build-desktop-pilot) · [Paired control](../tests/test_preset_loop.py#L228) | 1 January 2027 · Recommend release for desktop Git workspaces after CI and review. |
| Devin | [M1.3](#m13-verification) · [M1.4](#m14-verification) | [Connected pilot](#devin-pilot) · [Paired control](../tests/test_preset_loop.py#L228) | 1 January 2027 · Recommend release for connected projects after CI and review. Verify access and active rules per project. |

For each release decision, record the date, tested versions, links to results and remaining limitations. A passing install alone cannot establish live support. Hold only the affected agent if its pilot fails. Close Milestone 1 when both agents pass their release checks and the combined regression run passes, or record an explicit scope change in the decision log.

### M1.4 verification

**[Installation checks](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/da28e8d), 1 January 2027, installed wheel 0.29.0, Python 3.12.14.** The [setup matrix](../tests/wheel_setup_smoke.py) passed all 20 FastAPI installs and ten explicit-profile setups across new and existing projects. Each preset install checks native files, profile and lock digests, accepted agent identity and preservation of prior files. Claude Code and Copilot install namespaced rules. The other three use `AGENTS.md`. The frozen compatibility capture, 111 installed onboarding and instruction tests, Windows path budget and README examples passed.

The [pack matrix](../tests/wheel_pack_smoke.py) passed 59 installs and six expected refusals across 13 packs. The [removal matrix](../tests/wheel_unapply_smoke.py) passed standalone removal, 40 upgrade and removal cases, and protection for four 0.27.0 installs. The 556 focused tests covered UI, data, Azure, nested services, calibration, edited skills and managed blocks, invocation metadata and early refusals. The [alias test](../tests/test_grok_build.py) substitutes `cursor` into four otherwise valid records and checks that each schema rejects it.

**Regression run.** From the #390 baseline (`58f3c50`), run `./full_test -n 8 --dist=load -q --tb=short --max-worker-restart=0 --maxfail=30 -rs`. The fast suite passed 9,251 tests and the end-to-end suite passed 318. Of 51 local skips, 48 needed unavailable .NET, Java or Go tooling and three were format-specific. One class-scoped fixture raised a pytest deprecation warning. The other [clean-wheel smoke commands](../.github/workflows/test.yml) passed, including migration, rollback, provider checks and installed-wheel source self-hosting. The latter leaves architecture and protected-caller evidence unknown for this repository. See the separate measured control below.

**[Independent governance control](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/e515c6f).** Run `python -m pytest -o addopts= -q tests/test_preset_loop.py -k weaker`. The [paired CLI test](../tests/test_preset_loop.py#L228) passed for both agents. Each used a separate committed policy with the agent's `spec-driven` preset, a measured boundary, a fixed project base and a scoped feature request. The project test ran before each verdict to regenerate JUnit evidence and ran again as `project:tests`. Both the architecture check and project test passed twice. The initial verdict was `done` (0). Replacing the exact cancellation error message with permission for any error yielded `escalate` (3) with only `definition-changed`, even with current passing evidence. The policy checkout remained clean. This is a local control. Deployment of an independent protected CI caller remains the adopting team's responsibility.

#### Live planning pilots

Run [`python -I scripts/agent_discovery.py --pilot`](../scripts/agent_discovery.py) with the candidate wheel. It builds two isolated FastAPI projects, initializes `cancel-order`, adds a small order service, calibrates the project and verifies both packs. The default and `--devin` discovery fixtures also passed generation and verification again. All three modes generate files locally. The manual probes use the candidate wheel's invocation policy.

1. In Grok Build on This Mac use the local `grok-build/orders` directory. Repeat the [two discovery prompts](#discovery-trials) in fresh chats for a Git workspace and a plain folder. Exercise the manual probe after unrelated edits. In Devin, use only the generated `devin/orders` files at the root of an approved private sample repository, with Autoapprover disabled.
2. Verify each project with `govkit pack verify` before the pilot. If the session lacks the matching CLI, record the external verification separately. Select the native commands from the [delivery table](../docs/DELIVERY_WORKFLOWS.md#agent-command-equivalents) in order. Request the architecture preflight for `cancel-order` first. Stop at any required decision.
3. Only on `approved-for-planning`, request spec planning and then an implementation checklist. Check the plan against all three scenarios, the scope exclusions, domain error contract and dispatch regression. Permit writes only to `architecture_preflight.md`, `plan.md` and `eval_criteria.yaml` in the feature directory. No implementation, approvals or remote changes by the agents.

The first Devin preflight identified a conflict between the sample's generic `ValueError` and the domain `ValidationError` contract and stopped at `adr-required`. Corrected the synthetic service and its two input documents before restarting. No policy changed.

Grok Build stopped on the default `mode: llm` starter for a deterministic feature. Devin asked for the primary owner and cross-repository contracts. The generator now supplies the single-repository scope, owner, absence of external contracts and a version 1 deterministic evaluation example up front. Regenerated both projects and verified the manual probes still matched the tested files byte for byte.

#### Grok Build desktop pilot

**1 January 2027, Grok Build 3.37.16, Agents Window, This Mac, Grok 4.7.** With `--agent grok-build`, the two fresh Git chats returned `cedar` + `amber` for the API and `cedar` + `indigo` for services. The same prompts in a plain folder both returned only `cedar`. Only the two requested discovery files changed during those edits. The manual probe stayed idle until selected with `/govkit-discovery-probe` and returned `willow`.

In the Git workspace the native preflight returned `approved-for-planning` after the input correction. Spec planning preserved the corrected criteria. The only planning writes were the preflight and plan. The implementation checklist mapped all three cases to unit and BDD tests, preserved dispatch and the exact `ValidationError("cannot cancel")`, and excluded HTTP, persistence, refunds and notifications. The first checklist carried forward the earlier validation result. After clarification it required fresh validation and CI evidence on the final candidate.

Ran `govkit pack verify` and `govkit validate --feature cancel-order --target . --strict` externally on that planning snapshot. Both exited 0. All eight feature checks passed. The sample has no configured approver. The optional `check-jsonschema` command was unavailable, so the installed policy schema was checked separately with Python `jsonschema`.

- **Cloud Agent** remained untested. No cloud access or privacy settings were changed for this trial.
- **Terminal UI** was unavailable on PATH and remains unverified.
- **Duplicate folders** remain a risk. The [original duplicate trial](#discovery-trials) selected the `.claude` copy over `.agents`. The native pilot used a unique name and established no general precedence rule.

#### Devin pilot

**1 January 2027, Devin web Agent on Ubuntu, connected private sample.** The trace showed the root and service rules seen in the [native discovery trial](#connected-devin-discovery). After clarification of ownership and contracts, preflight returned `approved-for-planning`. The trace confirmed activation of all three named planning skills. Only the preflight, plan and evaluation criteria changed. The checklist mapped all three scenarios, retained the exact domain error and exclusions, and included a dispatch regression test. The manual probe stayed idle through planning, then explicit `@skills:govkit-discovery-probe` returned `spruce` with a user-invocation event.

The version 2 deterministic evaluation file in the displayed diff passed independent schema and readiness checks with four blocking criteria covering all three scenarios. Full strict validation of the remote workspace remains unverified. GitHub showed only the selected sample repository while Devin listed additional names after refresh. No other repository was tested. A listing alone cannot establish effective access. Reconcile permissions before using a real project.

**Final rerun.** All 134 focused tests for both agents, invocation, the guide and preset conformance passed. Rebuilt the wheel after updating the guide, verified all three guide links to this plan and reran the seven README checks. The frozen capture, 111 installed tests and Windows path budget passed again. Both generated pilot projects matched their previous inputs apart from installation receipts and calibration timestamps.

**Evidence limits and next step.** Both sessions used generated samples. Pack verification ran locally with the installed wheel. The sessions lacked a matching CLI and some referenced guidance, including repository-scope guidance. Extension discovery remained unchecked. Neither agent implemented code, approved work or published a change. Review the [M1.4 PR and CI](https://github.com/Accelerated-Innovation/governed-ai-delivery/pulls?q=head%3Afeat%2Fm1-4-verification) before closing the milestone or publishing a release.

## Decision log

| Date | Decision | Reason |
|---|---|---|
| 2026-12-31 | Introduce the shared architecture in its own PR first. | Verify compatibility before expanding the agent list. |
| 2026-12-31 | Limit the new agents to guided setup, presets and profile/pack paths. | Level-based installation is being deprecated. |
| 2026-12-31 | Isolate legacy asset selection now. Move its replacement and migration finalization to Milestone 2. | Preserve current presets and keep the agent enhancements independently deliverable. |
| 2026-12-31 | Run the first Devin checks with sample attachments. Keep the connected-repository check open. | The initial approval excluded GitHub access. M1.1 can proceed independently of vendor discovery. |
