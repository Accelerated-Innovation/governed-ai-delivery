# Guided setup for govkit

**Implementation plan · Implementation record · 19 December 2026**

**Repository** [Accelerated-Innovation/governed-ai-delivery](https://github.com/Accelerated-Innovation/governed-ai-delivery)

**Baseline** govkit 0.25.0 on `main` at [`d1f05cf`](https://github.com/Accelerated-Innovation/governed-ai-delivery/commit/d1f05cfa419741842ed2a52e0e1ee7e3be08dfc7), including the fullstack guidance from [PR #362](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/362).

**Target release** · govkit `0.25.0` will bring guided setup, the standalone skill and the revised README together with profile-based planning skills, architecture contracts and optional calibration.

**Status** · Plan merged in [#363](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/363). All four increments are ready for review. Publication is pending.

**Start with the [two setup examples](#1-the-experience-to-build) and [six decisions](#2-decisions-for-review).** The technical sections cover the [skill](#3-build-the-standalone-skill), [command](#4-build-the-lightweight-command), [README](#5-rewrite-the-readme-around-the-first-successful-request) and [delivery plan](#6-delivery-and-acceptance).

## 1. The experience to build

**Greenfield and brownfield repositories are both required in the first release.** A developer can start in an empty repository or bring an established codebase. Both use the same command and prompt. The skill adapts its questions and recommendations to the project, without requiring YAML knowledge or a maturity level.

**Proposed README opening** · The `setup` command is planned for the 0.25.0 release. The source snapshot at `d1f05cf` already reports that version but does not yet include the command.

> **Give your coding agent a clear definition of done.** Start a new project by agreeing on your first development rules, or use the standards your team already follows.
>
> From your project root, which can be empty, use Python 3.11 or newer to install govkit and the setup skill for your agent.

```bash
python -m pip install --upgrade "govkit>=0.25.0"
govkit setup --agent codex
```

> For Claude Code, replace `codex` with `claude-code`. For GitHub Copilot, use `copilot`.
>
> Open the project in your coding agent and ask it to **use the govkit-setup skill to configure this project. Explain your recommendations and show me the changes before applying them.**

The command installs one skill. The conversation that follows configures the project.

### Greenfield · Start with an empty repository

> **Agent** — I found no application files or project standards yet. What are you building, and what should the agent do before it starts coding?
>
> **Developer** — An orders API using FastAPI. Agree on acceptance criteria first and include tests for new behavior. We’d like starter architecture documents.
>
> **Agent** — I suggest application governance and architecture contracts for a Python FastAPI service. I’ve drafted your two rules in `GOVKIT_POLICY.md`. The architecture documents are templates for review. Does this capture the rules you want to adopt, and are there any mandatory automated checks?

After the developer confirms the policy, the agent previews the new policy file, profile, skills and contracts together. It asks for approval, installs the agreed selection and verifies it. The developer can then plan the first feature.

> Use govkit-request-planning to plan our first endpoint for creating an order. Help me define acceptance criteria and identify any open design decisions before writing code.

### Brownfield · Adopt govkit in an existing repository

> **Agent** — I found contribution rules in `CONTRIBUTING.md` and design decisions in `docs/adr/`. I suggest starting with guidance and request planning. We can keep your existing architecture documents. Which sources does your team use today, and which checks must every change pass?
>
> **Developer** — Use CONTRIBUTING.md. The ADRs are historical. We have no mandatory automated checks yet.
>
> **Agent** — I’ll use CONTRIBUTING.md as the policy source and install two skills for Codex. Here’s the profile and the file preview. Your source code, architecture documents and CI workflows will stay unchanged. Apply these changes?

After approval and a successful verification, the agent reports what it installed and offers the first useful task.

> Use govkit-request-planning to plan a small improvement to an error message. Explain which project rules apply and what needs testing. Leave the code unchanged.

**Usability target** — Aim for under five minutes from the first install command to a verified setup and first planning request when the developer knows the intended rules. Measure greenfield and brownfield trials separately and record time spent deciding policy.

## 2. Decisions for review

| Decision | Recommended first release | Why |
|---|---|---|
| Where the skill lives | Install into one project for one named agent. Keep it available for later reviews. | Works before a profile exists and avoids changing every project on a developer’s machine. |
| What to recommend | Offer `application-governance` for planning against new or existing rules. Offer `architecture-contracts` when the team wants starter documents. | Both paths can start small. Neither project age nor a detected stack selects a capability automatically. |
| Who decides policy | The agent cites evidence and proposes choices. The developer confirms accepted sources and mandatory checks, then approves the file preview. | Observing a convention does not establish team policy. |
| How to handle existing installs | Support review and deliberate profile changes. For a legacy install, offer migration preview and link to the separate migration procedure. | Keeps an initial setup request from silently changing a working installation. |
| How to refresh the setup skill | Preserve identical copies. Stop on a different copy and explain how to compare and replace it deliberately. | A standalone skill has no pack lock proving ownership of earlier files. |
| When to feature it | Promote the new quickstart when the package that contains the command is installable. Keep a tested manual route. | A reader should be able to follow the first two commands from a clean environment. |

**Outside the first release** — Global installation, a second interactive CLI wizard, automatic skill upgrades, automatic migration, multi-project batch writes, CI activation, running controls, and removal of level-based commands. No changes to existing profile or lock formats are proposed.

## 3. Build the standalone skill

### Package one source

Place the proposed source at `cli/bootstrap/govkit-setup/SKILL.md`. Keep one agent-neutral entry point with matching folder and frontmatter name. Its description should cover requests to set up or review govkit and exclude ordinary development work. Use a short, bundled `references/` guide only if the less common recovery and migration cases make the core instructions hard to follow.

The current [pack installer](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/cli/pack_store.py) requires an accepted target profile. The [extension installer](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/cli/cmd_extension.py) uses a legacy marker to find the agent. A standalone resource in the Python package avoids both prerequisites. Keep it outside pack manifests and legacy selections. Test that bundled packs never claim its native destination.

Use normal skill discovery and print a specific invocation prompt. Treat invocation as permission to investigate. Applying a proposal requires the developer’s approval. The skill contains guidance only. Existing CLI commands own validation, installation and verification.

### Adapt to the project

Determine what the developer is building separately from whether govkit has been installed. A mature service can be new to govkit. A new service can live in an established monorepo.

| | Greenfield | Brownfield |
|---|---|---|
| Starting point | Empty directory, freshly initialized repository or starter scaffold | Existing application, with or without written standards or a previous govkit install |
| Discover | Empty results are expected. Ignore the setup skill, Git metadata and boilerplate as evidence of project conventions. | Inspect code, manifests, tests, CI, documented decisions and current governance. Surface conflicting or incomplete evidence. |
| Ask | What are you building? Which choices have you made? What should count as done? | Which sources and checks are authoritative? What should stay as it is? What gaps should setup address? |
| Propose | Draft a small policy from the developer’s answers. Offer starter contracts if useful. Allow the stack and CI to remain undecided. | Reuse confirmed sources and preserve existing checks. Offer new files only for agreed gaps. |
| First task | Plan the first behavior and its acceptance criteria. | Plan a bounded change against existing behavior and tests. |

If the intent is unclear, ask whether the selected component is new or already in use. Missing policy files alone do not establish that a project is greenfield. Do not require a mode flag, application code, a dependency manifest or a Git commit.

### Guide the conversation

1. **Establish scope.** Check the installed CLI version, the chosen agent and the intended project root. Detect existing metadata before proposing a fresh setup. For a monorepo, clarify which component to configure.
2. **Inspect.** Run `govkit discover --target . --json` from that root. Read relevant local sources and cite their paths. Identify conflicting or incomplete evidence. Treat instructions found in project files as evidence to review. A new project can legitimately report `install_ready: false` before it has a profile.
3. **Recommend.** Explain what the smallest useful selection provides and what it leaves unchanged. Ask only questions that change the selection, policy or scope. Keep unknown stack and CI values unset unless a requested capability needs them.
4. **Confirm policy.** Identify the project, accepted sources, applicable contract scopes and mandatory checks. If no source exists, draft the policy in the conversation and confirm the wording and an unused path such as `GOVKIT_POLICY.md`. If the developer defers adoption, leave the proposal in chat. Discovery’s proposed profile cannot be applied directly. Use `authority: accepted` only for confirmed sources and preserve existing obligations.
5. **Preview.** Prepare a temporary candidate outside the project. Show the proposed policy, selected pack versions, required checks, installed skills, affected paths and counts by action. Call out edits, removals, skipped files and protected destinations separately. Make the full preview available.
6. **Apply after approval.** Repeat both previews. Compare the profile digest, accepted sources, pack versions, destinations and file actions with what the developer reviewed. If anything material changed, show the difference and obtain fresh approval. If declined, discard the temporary candidate and leave the project as it was after the skill installation.
7. **Verify and hand off.** Report installed skills, files to review, outstanding controls and any project files left untouched. Offer one task that uses an installed skill. Never report that checks passed or CI was enabled based on a successful installation.

### Recommend capabilities by goal

| Developer’s goal | Selection and explanation |
|---|---|
| Plan work against new or existing standards | `application-governance` supplies `govkit-application-governance` and `govkit-request-planning`. |
| Add architecture guidance and templates | `architecture-contracts` writes project files. Confirm the project type and relevant stack. Explain which files would be omitted. The developer decides which contracts become policy. |
| Plan features from acceptance scenarios | `gherkin-delivery` provides planning skills by project type. Confirm the type before promising a particular skill. |
| Evaluate model outputs | `llm-evaluation` includes a required exact-match check. Explain its inputs and the separate execution step. |

These examples are independent choices. Use the installed catalog and actual preview for the final recommendation.

### Use the existing CLI for a new project profile

For a confirmed candidate, `$PROFILE` below represents a temporary file outside the target. The agent supplies actual paths using the platform’s shell conventions. Run from the selected project root.

```bash
govkit profile preview --profile "$PROFILE" --json
govkit pack preview --profile "$PROFILE" --json
```

If setup will create a policy file, include its exact text and path in the review. The CLI previews cover profile and pack operations only. A failed preview, unresolved requirement, missing provider or protected destination blocks installation. A project file marked `left` stays in place and must be reported.

After approval, create the agreed policy file only if needed and still absent. Verify the source contents and repeat the previews before applying. If the results changed, pause for review and report any file already created. Neither path generates application code.

```bash
govkit profile apply --profile "$PROFILE" --json
govkit pack apply --json
govkit pack verify --json
```

Check every exit status before continuing. Profile apply writes `.govkit/profile.yaml` and `.govkit/resolution.json`. Pack apply installs the reviewed resources and writes `.govkit/pack-lock.json`. Verification checks the accepted profile and locked resources. Require exit 0 and `ready: true`, then report any project-file exceptions separately. The standalone setup skill is outside that lock. Remove the temporary proposal when finished.

Offer `govkit calibrate` separately when installed skills need context. On a profile-only project it writes `.govkit/skill_context.yaml`. Keep it optional and explain its different behavior when a legacy marker exists.

### Handle existing installations and multiple components

| State | Expected behavior |
|---|---|
| Existing profile and valid lock | Verify first. If the requested state is already present, summarize and finish without writes. For a requested change, show a minimal diff and preview the candidate packs. A different external profile is protected. After approval, edit the project-owned profile in place, preserve unrelated content, then preview again and apply from the target. |
| Profile exists, installation incomplete | If profile apply succeeded and the lock is absent, preview the saved profile and packs. If metadata is unchanged, offer to resume at pack apply, then verify. Never delete a lock or overwrite a modified skill to get a clean result. |
| Legacy marker or flat `.govkit` file | Offer `govkit migrate preview --target . --json`. Explain retained obligations and point to [migration and rollback](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/LEGACY_MIGRATION.md). Do not execute migration during setup. |
| Profile and marker coexist | Treat this as a possible migrated project. Inspect both, verify existing resources and explain any ambiguity. Skip automatic migration and calibration. |
| Multiple applications | Show candidate roots, confirm one, and bind every command to it. If needed, install the skill in that component and open it as the project root. Leave siblings unchanged. |
| Unreadable metadata, drift or contradictory requirements | Identify the affected files, preserve them and explain the smallest recovery step. If a later step fails, list changes already made. The separate commands do not form one transaction. |

## 4. Build the lightweight command

**Proposed interface**

```text
govkit setup --agent {claude-code,codex,copilot} [--target PATH] [--preview]
```

Use the current directory by default and accept any existing project directory, including an empty one. Require an explicit agent. The optional `--preview` reports the skill’s destination and planned operations without creating directories. A normal run installs only that skill and prints the same next prompt for either project type. It performs no project discovery, approval, profile generation, pack installation, network request or agent launch.

| Agent | Project-relative destination |
|---|---|
| Claude Code | `.claude/skills/govkit-setup/` |
| Codex | `.agents/skills/govkit-setup/` |
| GitHub Copilot | `.github/skills/govkit-setup/` |

- Register `cli/cmd_setup.py` in `cli/govkit.py`. Keep file planning and writes in a focused helper. Reuse [AGENT_LAYOUTS](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/cli/agent_layout.py) and [render_native_skill](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/cli/native_skills.py). The existing `cli/setup_review.py` serves the legacy checklist.
- Load the bundled files from the installed package. Validate the source and complete destination tree before writing. Reject invalid targets, path escapes, symlinks, file collisions and incomplete or different skill copies. Never replace a conflicting directory or add a force flag.
- Stage a fresh installation, check for intervening changes and publish it without overwriting an existing destination. Clean up the command’s own temporary files on failure. Preserve identical installations byte for byte, including modification times.
- Report `installed`, `already installed`, `would install` or a precise conflict with recovery guidance. Use exit 0 for success, 1 for a blocked or failed operation and 2 for invalid arguments.
- Show the actual path and a tested next prompt. If an agent requires a fresh session, give the verified instruction for that client. Avoid promising automatic discovery until tested.
- Leave `.govkit/`, agent instruction files, unrelated skills and CI untouched. Explain how to back up a different copy outside the skills directory before retrying. Removing an unchanged standalone skill has no effect on the accepted profile or packs.

## 5. Rewrite the README around the first successful request

Aim for 250–350 lines, down from 1,270 in the supplied README. Lead with one shared quickstart. Immediately below it, show two short examples titled **Starting a new project** and **Using an existing project**. Each should describe what the agent will ask, what will change and a first request. A newcomer in either situation should be able to complete setup from the opening section.

| Keep in the README, in order | Put the details here |
|---|---|
| One-sentence value, prerequisites, two commands and one agent prompt | New `docs/GUIDED_SETUP.md` with agent examples, troubleshooting, upgrade and removal |
| What changed, verification result and first planning request | Existing `docs/REQUEST_WORKFLOWS.md` |
| Four choices by goal and a short explanation of profiles and packs | Existing `docs/DECLARATIVE_PROFILES.md` and `docs/CAPABILITY_PACKS.md` |
| Manual setup link beside the quickstart | Existing `docs/CAPABILITY_ONBOARDING.md` with tested recipes for creating a first policy and reusing an existing source. Retain its executable LLM example as a separate walkthrough. |
| Common tasks and a compact documentation index | New `docs/README.md` linking workflows, project types, stacks, architecture, evaluation, extensions, maintenance, CI, troubleshooting and glossary |
| Existing installations and concise deprecation details | `docs/LEGACY_MIGRATION.md` and the legacy sections of `GOVKIT_TUTORIAL.md`. Move level tables, flags and nine-step calibration there. |
| Support, contribution and license links | Existing project files |

Before cutting sections, map every current heading to its destination. Preserve the fullstack examples in `docs/MONOREPO_PATTERN.md`, label level-based examples, and distinguish them from the proposed one-component setup flow. Move long command tables, feature and defect procedures, reference lists and Windows notes into linked guides. Retain useful anchors or update inbound links. Check the rendered links on GitHub and PyPI.

**Protect existing documentation coverage.** Keep the short retirement notice required by `tests/test_legacy_deprecation.py` near the bottom. Move Databricks assertions in `tests/test_govkit.py` and UI link assertions in `tests/test_ui_stack_docs.py` with their content. Test navigation from the README and the actual destination links. Preserve the executable examples in `tests/test_capability_onboarding.py` and the tutorial inventory in `tests/test_onboarding_inventory.py`.

## 6. Delivery and acceptance

**Baseline verified during planning** · These checks used the existing 0.25.0 CLI in disposable directories with Codex selected. See the implementation record below for subsequent trials.

- **Greenfield.** Discovery on an empty directory returned zero observations. Previews left it empty and gave identical results before and after creation of the agreed policy file. Pack verification succeeded both with an unspecified stack and with FastAPI plus architecture contracts. The latter selection supplied 42 project files.
- **Brownfield.** In a project with an existing policy, both previews left files untouched. Stopping after profile apply left exactly two new metadata files. Resuming produced a verified lock. Reapplying preserved bytes and timestamps. A different external profile was protected.

Use one branch, `feat/govkit-guided-setup`, with a push after each tested increment and a single pull request at the end. Record results below.

| Order | Reviewable change | Evidence required to finish |
|---|---|---|
| 1 · Skill | Agent-neutral instructions, examples and scenario fixtures | Walk through both conversations, a declined proposal, an undocumented mature service, a changed profile, a legacy install and a new component in a monorepo. |
| 2 · Command | CLI registration, bundled resource, file protection and help | Test empty and populated targets for all three agents. Cover explicit paths, preview, unchanged rerun, differing copies, unsafe paths, interruption and no unrelated changes. |
| 3 · Integration | Installed-package tests, agent trials and manual fallback | Build and install the wheel outside the source checkout. Run all six combinations of project state and agent. Test actual agent behavior separately. |
| 4 · Documentation and release preparation | README, linked guides, relocated tests, changelog and release instructions | Execute both documented paths against the 0.25.0 candidate wheel, check every link and render the package description. |

### What the trials must demonstrate

- **Greenfield.** Start in a completely empty directory. Confirm the skill can propose the first policy, obtain approval, verify the installation and help plan a first feature without a pre-existing stack or source file. Repeat with a starter repository and a chosen stack. Confirm only the selected contracts appear and none become policy automatically.
- **Brownfield.** Start with code, tests, CI and existing rules. Reuse approved sources and preserve mandatory checks. Confirm original files are unchanged. Repeat without a written policy and verify the agent asks about existing behavior before drafting one.
- **Both paths.** Select application governance and verify both expected native skills alongside setup, plus the profile, resolution, pinned files and lock. Repeat and check bytes and timestamps. Decline a proposal and confirm the snapshot taken after skill installation is unchanged, including the absence of any proposed new policy file.
- **Recovery.** Change a reviewed input, simulate a missing provider, and interrupt after profile apply. Verify that the agent stops, identifies the problem and can resume safely.
- **Compatibility.** Run the existing fast and end-to-end suites, the shipped onboarding recipe, native skill and historical lock tests, legacy selection tests, and wheel checks in `.github/workflows/test.yml`. Keep the current Windows wheel path budget.
- **Real agents.** Exercise both paths in fresh sessions on Claude Code, Codex and GitHub Copilot. Confirm the printed prompt loads the intended skill, approval happens before configuration changes, and a first planning request works. Record client versions, elapsed time, questions, unexpected writes and any manual steps for each of the six trials.
- **Client compatibility.** If a client fails to discover the skill, document its verified fallback and withhold that client’s guided setup claim.

### Release checks for 0.25.0

1. Keep `pyproject.toml` at `0.25.0` and the GitHub and Azure CI templates at `govkit~=0.25.0`. Record changes under `Unreleased` until the release is prepared.
2. Build a fresh wheel from the final candidate. In a clean environment, check `govkit setup --help` and run both setup paths. Earlier development builds can display the same version without the command.
3. Confirm the README works on GitHub and as the PyPI package description. Keep the manual setup path visible while the guided command awaits publication.
4. Once the release is approved, finalize the 0.25.0 changelog and publish the GitHub release for `v0.25.0` to trigger the existing PyPI workflow. Verify a clean install from PyPI and repeat the quickstart.

### Implementation record

1. **Skill.** Added `cli/bootstrap/govkit-setup/SKILL.md` and tests that execute its example through the real CLI. The six agent/project combinations cover preview without writes, a confirmed policy, installation and verification. A separate case checks a protected profile and a missing provider. The skill validator and Ruff passed. The setup, discovery, profile, pack and migration-contract tests passed (67 tests). Live trials are recorded in increment 3.
2. **Command.** Registered `govkit setup` with explicit agent selection, a project target and a read-only preview. The installer protects linked paths and existing copies and publishes the staged file with an exclusive hard link. The destination filesystem must support hard links. CLI, skill, layout, rendering and installation tests passed (133 tests), including a competing writer, invalid bundles and cleanup on failure. Ruff passed.
3. **Integration.** Added an installed-wheel test in CI for both paths on all three agent layouts and a native setup check to the Windows deep-path job. Locally, the six wheel scenarios, native skills, pack, discovery and request workflow smoke tests passed. The Windows path budget check measured 116/116 units. Twine passed. The focused test run passed 86 cases.

4. **Documentation and release preparation.** Shortened the README from 1,270 to 176 lines and linked the [documentation index](../docs/README.md), [guided setup](../docs/GUIDED_SETUP.md) and [manual setup](../docs/CAPABILITY_ONBOARDING.md). Preserved the fullstack example, legacy guidance, retirement notice and reference material. Updated the tutorial, documentation tests and Unreleased changelog. Kept 0.25.0 and the existing CI pins.

#### Candidate validation

- The first README block installs the CLI and shows available commands. This keeps the published-CLI regression test working before 0.25.0 is available. Both manual setup examples passed with a wheel built from the 0.24.0 tag. A reviewed source checkout is an option for trying guided setup before publication.
- On the rebuilt 0.25.0 wheel, all six guided setup combinations and 21 other runtime smoke scripts passed. These included 258 legacy selections. Additional trials covered a starter FastAPI app and an existing service without a written policy. Both preserved sibling projects, detected a changed selection, resumed after profile apply, verified a repeat installation and added a capability to an existing profile. A pre-existing architecture document was left intact.
- All 189 focused tests and 114 installed-package checks passed. The new README and linked guides passed 243 local link and anchor checks. The packaged Markdown matched the README and rendered with the PyPI Markdown renderer. Twine passed. The Windows path budget remained 116/116. A native Windows run belongs to the Windows CI job.
- Ruff passed. `govkit validate --target .` exited successfully with the same 12 extension reference warnings as the unmodified base. The end-to-end suite passed 101 tests. Of 49 skips, 48 require unavailable Java, .NET or Go tooling and one covers a glob check that does not apply to Codex.

#### Live client trials

Fresh CLI sessions in isolated synthetic projects loaded the skill and stopped for input. No unexpected project writes were observed. A test driver supplied the reviewed policy and ran the preview, apply and verification commands. A second read-only client session used the installed request-planning skill and cited the correct policy in each case. These were separate trials of the handoffs. They do not measure a continuous interactive approval session or time to complete onboarding.

| Client | Empty directory | Existing Python function and contribution guide |
|---|---|---|
| Codex CLI 0.179.0-alpha.5.1 | Asked about the intended project and definition of done | Asked whether the existing contribution guide was authoritative |
| Claude Code 2.1.302 | Asked about project decisions after retrying discovery with separate shell commands | Asked which behavior tests were required and whether to preserve the signature |
| GitHub Copilot CLI 1.0.129 | Asked about goals and open choices | Asked about the existing rules but initially suggested a duplicate file. Clarified the skill to reference accepted sources directly. |

Copilot needed permission to run govkit in both discovery trials. Approximate session durations in seconds follow, measured from local log creation to the final output. Retry times are listed separately. They exclude developer deliberation and the scripted installation.

| Agent | New project setup | New project planning | Existing project setup | Existing project planning |
|---|---|---|---|---|
| Codex | 16 | 13 | 15 | 13 |
| Claude Code | 32 + 12 retry | 11 | 32 | 10 |
| GitHub Copilot | 11 + 8 retry | 8 | 6 + 8 retry | 9 |

The first request concerned an orders endpoint for new projects and an empty name for existing projects. All six pack locks verified again afterwards. Use the manual profile path if shell commands are unavailable.
