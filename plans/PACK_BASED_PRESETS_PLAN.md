# Pack-based presets and the AIPOS feature handoff

**Implementation plan · Four increments implemented · Release review pending**

**Baseline** · GovKit 0.26.0, [PR #367](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/367)

**Proposed release** · 0.27.0, subject to the [release criteria](#release-criteria). The GovKit release number remains unchanged.

A product manager can create and refine a feature without installing GovKit. Developers can start in an empty repository or an established service with one command. **GenAI development is spec-driven.** The `genai` preset includes the complete `spec-driven` workflow and adds model evaluation and guardrails.

[Decisions](#decisions-for-review) · [Prerequisite](#prerequisite-for-both-presets) · [Installation](#installation-contract) · [PDG](#optional-pdg-integration) · [Handoff](#aipos-handoff) · [README](#readme-draft) · [Four increments](#four-implementation-increments) · [Verification](#release-criteria)

## Decisions for review

Review the [shared evaluation contract](#contract-decisions-to-review) first. It applies to both presets. The other decisions are [what an automated install accepts](#installation-contract) and [which evaluator is optional](#what-gets-installed).

| Decision | Recommendation |
|---|---|
| What does a preset mean? | A versioned starting selection of capabilities. Teams can customize the resulting profile. Updating GovKit never resets a customized profile to today's preset. |
| How does a developer start? | Keep `govkit apply --agent codex --preset spec-driven`. Add `--preset genai`. The optional setup skill explains the choices and calls the same CLI. |
| What must each deliver? | Preserve Level 4 behavior in `spec-driven`. Build `genai` from that same selection plus the Level 5 additions. Both work without a level or marker. |
| Which architecture packs come with `genai`? | Include `llm-application` by default for API and CLI projects so model preflight can run after setup. Keep `skill-oriented-agent-architecture` optional. |
| What does a product manager install? | The separate [AIPOS plugin](https://github.com/Accelerated-Innovation/aipos-plugins#install). Keep feature authoring outside GovKit. Engineers can also bring an existing specification. |
| What does a feature measure? | Preserve deterministic tests and probabilistic evaluations together in `eval_criteria.yaml`. Select evidence per criterion. The preset alone cannot decide how to test a feature. |
| Does either preset require a graph? | No. Both support [independent PDG options](#optional-pdg-integration). Use `--pdg` for reporting, `--pdg-authority` for enforcement or both together. |
| How do teams adopt the change? | New installs use packs. Existing installations keep working. Teams choose when to preview and approve migration. Level retirement remains a separate decision. |

### Why the installer needs to change

In 0.26.0 [the preset maps to level 4](../cli/apply_preset.py). A successful install writes a marker. If we simply remove it, [validation](../cli/validate.py) can default to Level 3, skip feature, fix and approval checks, and return success. [Feature creation](../cli/cmd_init.py) can also refuse to run.

We already have a foundation. [Feature conformance](../cli/feature_artifacts.py) selects seven checks for `gherkin-delivery` and five more when `llm-evaluation` is also selected. [Migration](../docs/LEGACY_MIGRATION.md) preserves legacy assets, which can hide omissions in a fresh install. Test both paths independently.

## Prerequisite for both presets

**Agree on and verify a shared `eval_criteria.yaml` contract before starting any of the four preset increments.** GovKit owns the schema. AIPOS creates and reviews the feature. The Product Definition Graph (PDG) indexes criteria and compares measured results against targets. A product manager can draft and refine a feature with AIPOS alone. Engineering can then use the same reviewed `eval_criteria.yaml` without converting it.

**Coordination** · [AIPOS #103](https://github.com/Accelerated-Innovation/aipos-plugins/issues/103) tracks the choice of format and identity. [AIPOS #119](https://github.com/Accelerated-Innovation/aipos-plugins/issues/119) requests adoption across the skills and shared tests. Coordinate per-increment thresholds with [#74](https://github.com/Accelerated-Innovation/aipos-plugins/issues/74).

### Why this comes first

The [current AIPOS example](https://github.com/Accelerated-Innovation/aipos-plugins/blob/main/plugins/aipos/skills/aipos-feature-create/references/feature-template.md#eval_criteriayaml) omits `version` and mirrors `evaluation_criteria` into `llm_evaluation.criteria` with a YAML alias. GovKit 0.26.0 checks for `version`, its [strict reader](../cli/schema_validation.py) rejects aliases and its [backend schema](../governance/backend/schemas/eval_criteria.schema.json) expects different criterion fields. The graph can index zero criteria when it sees only the AIPOS list. A successful file read alone cannot establish interoperability.

### Contract decisions to review

- **One collection and one identity.** Propose `criteria[]` in a new schema version, since both GovKit and the graph already read this path. Use a stable `name` for `<package>#evaluation:<name>` as in [criterion identity](../cli/criterion_identity.py). Keep existing graph names stable and preserve AIPOS IDs as references alongside rule and scenario links. Review any ambiguous mapping. No duplicate lists, YAML aliases or permanent AIPOS-specific parser in GovKit.
- **One entry per expectation.** Record the evaluation method per criterion so deterministic assertions and probabilistic evaluations can coexist. Preserve rule and scenario links, owner, data source, expected evidence, blocking or advisory status and applicable execution settings. Keep the method separate from who can run it and whether it blocks delivery.
- **Exact targets.** Preserve metric, comparator, value and unit. A latency target of `< 3 seconds` fails at exactly 3 seconds. Never translate it to `<= 3` or a score from zero to one. Agree on support across readers or report the comparison as unsupported and block readiness for a required target.
- **Draft and readiness.** Allow a draft to name a missing decision and its owner. Require the applicable fields before declaring execution readiness. Keep a missing target, a missing measurement and a failed measurement distinct. Never invent a threshold, evaluator or approval.

### Work by repository

1. **`governed-ai-delivery` owns the versioned contract.** Publish the schema, examples, compatibility rules and expected results together. Update the bundled schemas and starters, planning skills, [validation](../cli/validate.py), [feature conformance](../cli/feature_artifacts.py), [criterion identity](../cli/criterion_identity.py), evidence, baseline comparisons and both CI providers. Replace checks that count `eval_class` lines with checks on parsed criteria. Keep existing backend, UI and data documents valid and preserve their distinct requirements. Retain both existing GovKit list paths for older versions.
2. **`aipos-plugins` owns authoring and review.** Pin the agreed schema and examples in the plugin. Check for drift in CI. Update `aipos-feature-create`, its template, `aipos-feature-refine` and `aipos-feature-readiness`. Make `aipos-map-render` and `aipos-metrics-emit` consume the same collection. Test offline without GovKit installed. Keep older packages readable and offer a reviewed upgrade that preserves product intent. Switch new output on only after downstream readers handle it.
3. **`discovery-engine` owns indexing and comparison.** Exercise `criteria_from`, package indexing, target comparison and verification-run checks against the same fixtures. Assert exact IDs, counts, revision bindings, units and verdicts. Extend the reader or comparators only where the agreed contract needs it. Confirm existing indexed features keep their identities. A test-only change is sufficient where behavior already agrees.

### Evidence required before increment 1

- [ ] Agree on a version and publish a pinned fixture set with expected outcomes. Run the same revision in all three repositories. Record the schema version, fixture revision and test results in the plan. Link the agreed public contract and fixture revision from [#119](https://github.com/Accelerated-Innovation/aipos-plugins/issues/119).
- [x] Take deterministic-only, probabilistic-only and [mixed](#one-feature-can-require-both-kinds-of-evidence) examples from AIPOS refinement through GovKit validation and graph indexing. Compare the reviewed file bytes, identities, counts and target verdicts. Each expectation appears exactly once. Record any deliberately unsupported targets and confirm that consumers report them consistently.
- [x] Exercise duplicate identities, a draft with a missing threshold, boundary values, incompatible units, missing evidence and either blocking test failing independently. Verify advisory results stay visible. A known nonempty package that yields zero criteria fails the test.
- [ ] Replay older GovKit and AIPOS examples. Show a reviewed conversion where needed. Never rewrite an approved package during installation or reuse approval for changed behavior. Verify readers before enabling new output by default.

### Prerequisite implementation record

The shared contract uses [version 2](../docs/SHARED_EVALUATION.md) of the [backend schema](../governance/backend/schemas/eval_criteria.schema.json) and [fixture revision `evaluation-v2.1`](../governance/fixtures/evaluation-v2/expected.json). The SHA-256 of `expected.json` is `9279b974372c5f0b7e409225f4f9f5857947559fd5e2fb4dc817fada3a0a2acb`. Each repository uses the same manifest and YAML bytes. AIPOS also pins the schema and semantic validator.

| Repository | Local evidence |
|---|---|
| GovKit | [Contract tests](../tests/test_shared_evaluation.py) cover both lists in version 1, readiness, baseline changes, advisory results and both CI providers. The first phase of `./full_test` passed 8,541 tests and skipped two agent-specific checks. The final contract and apply selection passed all 55 tests, including cases added during that run. The end-to-end rerun with the local npm cache passed 101 and skipped 49 (48 missing Java, .NET or Go toolchain checks and one Codex exclusion). |
| AIPOS `d2f8672` | The offline plugin suite passed 1,151 tests and skipped six checks for skills without fixture files. The plugin version guard passed for 1.18.0. The template, read-only validator, map and metrics use the same criteria. A legacy alias example is read once and compared with a separate reviewed proposal. |
| Discovery engine `b375784e` | 310 targeted tests passed for indexing, revision digests, comparison and verification. The production YAML connector read the mixed file through a simulated GitHub transport. The service refused a stale digest, then recorded the passing assertion and failing score independently. No engine runtime changes. Source type checks and all 13 import boundaries passed. An additional check of the verification test module found the same 21 typing errors on the base branch. |

A runtime-only wheel test passed the deterministic, probabilistic and mixed files through offline AIPOS validation, GovKit API and CLI conformance, baseline indexing and the GitHub and Azure checks. The graph IDs and original file hashes matched the manifest. Install and reapply preserved the original package bytes. The draft remained blocked. The strict comparison `< 3 seconds` is deliberately unsupported across readers. Keep it as an owned question, without changing its meaning. Tests use supplied measurements and do not run a paid model or grant product approval.

**Reader status** · [GovKit #370](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/370) and [discovery-engine #413](https://github.com/Accelerated-Innovation/discovery-engine/pull/413) merged. The [pinned fixture revision](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/ea17e928744ce7156ff399ecb4ab5977c9b7974a/governance/fixtures/evaluation-v2/expected.json) is available for the in-memory comparisons.

**Remaining prerequisite evidence and rollout** · Track the producer change in [AIPOS #120](https://github.com/Accelerated-Innovation/aipos-plugins/pull/120). Link the immutable revision from [AIPOS #119](https://github.com/Accelerated-Innovation/aipos-plugins/issues/119). Verify compatible released readers before enabling version 2 by default. Existing starters remain version 1. The product and engineering teams retain approval of any converted package.

## Installation contract

These are proposed examples for the next release. Run one command per target. Choosing `genai` includes `spec-driven` automatically.

```bash
govkit apply --agent codex --preset spec-driven
```

```bash
govkit apply --agent codex --preset genai
```

1. **Identify the target.** Default to the current project. Honor `--target apps/api` for a component. Inspect metadata before proposing any writes. Keep `--detect` read-only, even for a flat legacy marker.
2. **Resolve technical choices.** In an empty project ask for type, applicable stack and CI. In an existing project show detected values and their sources. Explicit flags win. Ask about conflicts or missing choices. Omit the stack for standalone UIs. Reject unsupported combinations before writing.
3. **Agree on policy.** Show a short, versioned starter policy and the checks it includes. Let a team identify its existing approved sources. Never treat detected files, an architecture template or a feature draft as accepted policy. Record the project and policy references required by the [profile schema](../governance/schemas/profile.schema.json).
4. **Preview and install.** Expand the preset into a candidate profile, run the existing profile and pack previews, and show the selected versions, file changes, preserved edits and outstanding decisions. Confirm before writing when choices were prompted or detected. Recheck inputs before applying. Use the same operations for direct and guided setup. A changed preview requires fresh review.
5. **Verify and explain.** Run `govkit pack verify`, check the project outputs and print the setup review, open decisions and next command. Report resource integrity, repository validation and active CI separately.

**Automation decision** · Retain the existing non-interactive invocation for fully specified, conflict-free installs.

```bash
govkit apply --agent claude-code --preset spec-driven --type api --stack python-fastapi --ci github
```

A fully specified command would accept only the published defaults for that preset revision. Document those defaults and the changed output layout before cutover. Keep team-specific policy, new external checks, publication and credentials outside these defaults. If additional approval is needed, exit before writing and show the reviewed profile route. An unattended run never answers a prompt on the user's behalf.

### What gets installed

**Composition rule** · Start with the same versioned `spec-driven` selection. For `genai`, add `llm-evaluation` and the proposed `genai-operations` pack. For API and CLI targets, also add `llm-application` by default. Resolve the full selection once and fail if an addition removes or weakens a base requirement.

Both presets require reviewed behavior, Gherkin scenarios, non-functional requirements, architecture preflight, planning, tests and evidence. Add GenAI preflight and model checks where applicable. A deterministic feature in a GenAI repository still follows the full spec-driven workflow. Manual profiles may continue to select individual capabilities independently.

| Scope | Pack or owner | Obligations |
|---|---|---|
| Both | `application-governance`, `architecture-contracts`, `gherkin-delivery` | Existing governance and engineering planning, stack documents, templates, schemas and project-specific planning skills. |
| Both | `agent-governance` (proposed) | Agent instructions, scoped rules, ADR authoring, PR authoring and fix-record skills for each supported layout. |
| Both | `delivery-assurance` (proposed) | Approval policy starter, feature and defect support, applicable CI templates, evidence and boundary checks. Reuse the existing gate catalog and starters. |
| GenAI additions | `llm-evaluation` and `genai-operations` (proposed addition) | LLM feature checks, GenAI instructions and starters. For API and CLI add gateway, guardrail, evaluation, observability and multi-agent rules plus GenAI preflight, evaluation-suite planning and multi-agent design. Include applicable DeepEval, Promptfoo, guardrail and multi-agent CI templates. |
| GenAI default for API and CLI | [`llm-application`](../extensions/llm-application/manifest.yaml) | Supply provider-neutral contracts for model access, guardrails, evaluation and observability. GenAI preflight for `mode: llm` reads them from the verified pack without a second install. |
| Optional for API and CLI | [`skill-oriented-agent-architecture`](../extensions/skill-oriented-agent-architecture/manifest.yaml) | Offer this pack when the application uses governed runtime skills or agent control boundaries, including a single agent. Add it only after explicit selection. |
| Optional for both presets | `pdg-integration` (proposed) | Prepare only the requested reporting and authority templates for the chosen CI provider. |

Both architecture packs support API and CLI targets. Omit them on standalone UIs and retain the UI-specific GenAI workflow. In a monorepo, install the model contracts in the service that calls the model.

**Preflight** · From the target directory, run `govkit extension list --installed --target .` to locate verified contracts. If a required contract is missing or conflicting, stop and explain how to review the profile change. A model call alone does not require the optional agent architecture pack.

**Evaluator decision** · The [current evaluation pack](../extensions/llm-evaluation/manifest.yaml) requires `llm-exact-match`. Make that evaluator optional in a new pack revision selected by `genai`. Exact matching is one deterministic check. It cannot satisfy a probabilistic criterion. Keep LLM artifact checks mandatory where applicable. Preserve existing locks and explicit requirements. Block any upgrade that would silently remove a required check, including for unpinned profiles. Test both with and without an explicit evaluator. Running executable checks remains opt-in.

**Ownership** · Write `.govkit/profile.yaml` as team-owned input. Generate `resolution.json`, `pack-lock.json`, pinned resources under `packs/` and `skill_context.yaml` in the same directory. Create `features/` and `GOVKIT_SETUP_REVIEW.md` at the target root. Never synthesize `marker.json` or run a legacy install followed by migration.

Protect pinned resources and installed skills against drift. Preserve edits to project documents, policy, templates and skill context. Update only GovKit-owned blocks in shared instructions such as `AGENTS.md`. Report conflicts and refuse unsafe paths. CI templates stay inactive until the team connects them.

## Optional PDG integration

Offer two independent flags on `govkit apply` for both `spec-driven` and `genai`. On a fresh install, either flag selects the proposed `pdg-integration` pack. With both flags, resolve it once. The selected options determine which templates appear in `ci/github/` or `ci/azure/`.

| Flags on a new project | Templates to install | Behavior after the team connects CI |
|---|---|---|
| Neither | None for the PDG | Work locally without a graph. |
| `--pdg` | `baseline.yml` and `verification-run.yml` | Publish accepted baseline references and report verification results. Leave authority checks off. |
| `--pdg-authority` | `pdg-authority-gate.yml` | Require current PDG authorization for commitments. Publish nothing. |
| `--pdg --pdg-authority` | All three | Report results and enforce authority independently. |

**Profile and setup** · Extend the [profile schema](../governance/schemas/profile.schema.json) with separate settings for publishing and authority. Proposed fields are `integrations.pdg.publishing` (default `false`) and `authority.source` (default `none`, selected value `pdg`). Keep older profiles valid. Preview the candidate settings, then derive the installed selection, lock and skill context from the accepted profile. Neither a detected workflow nor an AIPOS feature implies consent.

Show both choices in `--detect` and the setup review. Installation stays offline. It creates no tags, sends no results, activates no workflows and requests no credentials. List the installed templates and any existing files preserved. Never treat pack verification as proof that CI is active. Keep credentials out of profiles, locks, logs and generated files.

**CI configuration** · In `GOVKIT_SETUP_REVIEW.md`, list only the steps for the selected provider and options. Identify the repository (`GOVKIT_GRAPH_REPOSITORY`) and endpoint (`GOVKIT_PDG_URL`). For publishing, confirm the default branch, test command and result paths. Use GitHub job identity where configured or a service client on GitHub or Azure. For authority, document the separate read-only `GOVKIT_PDG_TOKEN` and how to require the protected gate. Show setting names only.

**Publishing** · Follow the existing [baseline](../docs/BASELINE_PUBLISH.md#in-ci) and [verification run](../docs/VERIFICATION_RUN.md#in-ci) workflows. A person pushes an accepted `baseline/*` tag. CI asks the graph to index it. On default-branch pushes, record test and evaluation evidence, build the run, verify that the graph holds the matching baseline and only then post the results. Skip reporting on pull requests. Report skipped, unconfirmed and failed deliveries distinctly. Call out unsupported evidence, including data-form criteria.

**Authority** · Use the existing [authority gate](../ci/README.md#the-pdg-authority-gate-holds-a-credential-so-who-can-edit-it-matters). Retain `govkit verify-contract` with `--base-ref`, `--repository`, `--require-authority` and `--enforce` in the trusted CI definition. Fail the required check on drift, withdrawn authority or an unverifiable response. A proposed change cannot turn off its own gate by removing the profile setting. An authority-only project can use baselines published elsewhere.

## AIPOS handoff

Use the [AIPOS feature package template](https://github.com/Accelerated-Innovation/aipos-plugins/blob/main/plugins/aipos/skills/aipos-feature-create/references/feature-template.md) with the [shared evaluation contract](#contract-decisions-to-review). Product owns the reviewed behavior. Engineering supplies any missing execution details through review.

| Stage | Who and how | Result |
|---|---|---|
| Draft | Product uses [`aipos-feature-create`](https://github.com/Accelerated-Innovation/aipos-plugins/blob/main/plugins/aipos/skills/aipos-feature-create/SKILL.md) with an opportunity or brief. | Draft rules, examples, acceptance scenarios and constraints. No GovKit CLI or project setup required. |
| Refine | Product, QA and Engineering use [`aipos-feature-refine`](https://github.com/Accelerated-Innovation/aipos-plugins/blob/main/plugins/aipos/skills/aipos-feature-refine/SKILL.md) on the existing draft. | Reviewed behavior, unresolved questions and a readiness recommendation. Product approval stays with the accountable owner. |
| Hand over | Engineering brings the reviewed package into `features/<key>/`. In the AIPOS workflow, [`aipos-feature-readiness`](https://github.com/Accelerated-Innovation/aipos-plugins/blob/main/plugins/aipos/skills/aipos-feature-readiness/SKILL.md) checks the repository and records the Development Token decision. | Honor blockers. A recommendation cannot authorize coding. Preflight and implementation planning follow readiness. |
| Deliver | Engineering uses GovKit for architecture preflight, applicable GenAI preflight, specification planning, implementation planning and verification. | Preserve product intent, source references, scenario IDs, approved evaluation criteria and baseline bindings. Return behavior changes for review. |

**Existing package** · Skip `govkit init`, which refuses an existing directory. Reserve it for starting an empty feature folder. Show what is present and what Engineering must complete. Never replace reviewed files with starter content.

| At handoff | Engineering responsibility |
|---|---|
| `feature_source.md`, `acceptance.feature`, `nfrs.md` | Preserve the source, rules, scenarios and measurable constraints. A stub containing only the source stays incomplete. |
| `eval_criteria.yaml` | Preserve each reviewed criterion. If a draft omits the file, complete the applicable criteria before full validation. Return missing product decisions to their owner. Resolve required gaps before readiness. |
| `architecture_preflight.md`, `plan.md` | Produce during delivery. Do not ask the PM for them at refinement. Add UI design artifacts where applicable and `agent_topology.md` when `multi_agent: true`. |

Keep `govkit-request-planning` available for engineering scope, impact and check selection. Explain it in [request workflows](../docs/REQUEST_WORKFLOWS.md). Remove it from the README's feature authoring examples and the setup skill's first-feature recommendation.

### One feature can require both kinds of evidence

For example, an order cancellation service may generate a customer explanation. Keep two distinct criteria in the same `eval_criteria.yaml`. These thresholds illustrate the distinction and are never installed as defaults.

| Criterion | How to test it | Evidence to require |
|---|---|---|
| Deterministic | A shipped order stays shipped and the API rejects cancellation. Assert the exact state and response for each case. | Linked automated test results for the relevant scenarios. |
| Probabilistic | At least 95% of generated explanations correctly describe the reason for refusal across a reviewed set of 200 cases. | Dataset revision, scoring method, sample count, measured score, threshold, report and owner. |

Keep per-case assertions separate from aggregate scoring. A passing average cannot excuse a forbidden state change. Passing unit tests cannot establish model quality. Report each result and its blocking or advisory status. Missing required evidence stays unresolved. A valid criteria file defines expectations. It cannot prove that any test ran. Preserve the existing rules for paid or human evaluation.

Respect the project type's schema. A backend feature with `mode: llm` can also have deterministic tests. Do not infer the mode from the preset. If a required capability is missing, name it and offer a reviewed change to the profile.

## README draft

Put a short role-based choice **above** Python and pip prerequisites. Replace “Try your first request” with the following entry points.

> **Creating or refining a feature?** Product managers can use the [AIPOS plugin](https://github.com/Accelerated-Innovation/aipos-plugins#install) without installing GovKit.
>
> - **Create** — “Use aipos-feature-create to draft the rules and examples for cancelling an order before it ships.”
> - **Refine** — “Use aipos-feature-refine to review our draft with Product, QA and Engineering. What happens if the order ships while cancellation is pending?”
>
> Share the reviewed feature package with Engineering. A single `eval_criteria.yaml` can describe both deterministic tests and probabilistic evaluations. [Follow the handoff into delivery](../docs/DELIVERY_WORKFLOWS.md).
>
> **Setting up a repository?** Choose `spec-driven` for delivery from reviewed specifications. Choose `genai` for the same workflow plus model evaluation and guardrails. For API and CLI projects, `genai` includes `llm-application` automatically. Add `skill-oriented-agent-architecture` separately if your application runs governed agent skills.

Follow with a compact engineering quickstart.

1. Include `python -m pip install govkit`, the minimum release, both [preset commands](#installation-contract) and the agent choices `codex`, `claude-code` and `copilot`. Show a GenAI feature progressing from a Gherkin scenario to a model evaluation.
2. Give one example each for a new repository and an existing component. Show the expected files, `govkit pack verify`, `govkit calibrate --target .` and the separate CI connection step. Link to guided setup and custom profiles.
3. Offer “I already have a feature package” before “Start an empty feature folder.” Keep the actual handoff walkthrough in the delivery guide. Link to AIPOS's own supported hosts and installation instructions. GovKit agent support does not imply AIPOS plugin support on the same hosts.
4. Move level references to “Existing installations.” Explain the 0.26.0 marker behavior, `upgrade` versus explicit migration and the published support window. Keep full tables and troubleshooting in linked guides.

### Optional README section for teams using the PDG

Place this after the basic preset commands. Keep provider configuration in the linked guides.

> **Connect the Product Definition Graph (optional)**
>
> Both presets work without a graph. Add `--pdg` to prepare baseline publishing and verification reporting. Add `--pdg-authority` to check that work is still authorized. Use either flag alone or combine them. Choose one example for your project.
>
> | Goal | Example command |
> |---|---|
> | Report results | `govkit apply --agent codex --preset spec-driven --pdg` |
> | Check authority | `govkit apply --agent codex --preset genai --pdg-authority` |
> | Prepare both for spec-driven delivery | `govkit apply --agent codex --preset spec-driven --pdg --pdg-authority` |
> | Prepare both for GenAI delivery | `govkit apply --agent codex --preset genai --pdg --pdg-authority` |
>
> Setup installs CI templates. Review `GOVKIT_SETUP_REVIEW.md`, connect the selected jobs to GitHub Actions or Azure Pipelines and configure the repository identity and PDG endpoint in CI. For reporting, supply your test command and publishing identity. For authority checks, use a separate read-only token and make the gate required. Keep credentials in CI. For publishing, push an accepted `baseline/*` tag after CI is configured.
>
> [Publish a baseline](../docs/BASELINE_PUBLISH.md#in-ci) · [Report verification results](../docs/VERIFICATION_RUN.md#in-ci) · [Configure the authority gate](../ci/README.md#the-pdg-authority-gate-holds-a-credential-so-who-can-edit-it-matters)

## Four implementation increments

Start only after the [shared contract checks](#evidence-required-before-increment-1) pass. Each increment begins with a failing regression test for the behavior it changes. Keep the released installer available until the last increment. Use isolated consumer fixtures throughout. Leave this source repository's own profile and the developer's sandbox untouched.

### 1. Capture parity and agree on the inputs

- [x] Record the 0.26.0 wheel's Level 4 and 5 selections and observable outcomes. Extend [legacy resolution tests](../tests/test_legacy_resolution.py) with independent expectations for files, rule content, starters, skills, CI templates, checks and command results. Identify intentional differences such as replacing the marker.
- [x] Define versioned preset selections, starter policy text, explicit automation semantics, allowed combinations and file ownership. Exercise resolution in memory through [preset selection](../cli/preset_selection.py) and [pack resolution](../cli/pack_resolution.py). Preserve custom profiles and capability independence.
- [x] Compare both presets on every shared project type, stack, agent and CI provider. Assert that `genai` retains every `spec-driven` capability, required check, skill and applicable gate. Verify the [seven shared checks and five additional checks](decisions/0029-feature-artifact-checks.md) by identifier.
- [x] Specify the two PDG flags, profile defaults and compatibility rules. Cover all four [flag combinations](#optional-pdg-integration) on each preset. Fail incompatible inputs before writing. Prove `--detect` is read-only and makes no network requests.

**Exit** · Each current gap is reproducible. The comparison distinguishes missing behavior from differences in how files are stored. Existing commands still behave as released.

**Increment 1 record** · [Reproduce the wheel baseline and review the version 1 inputs](PRESET_PARITY.md). The [comparison](../tests/test_preset_selection.py) covers all 90 base and 78 GenAI configurations. The GenAI requirements retain the Next.js foundation gate and four Copilot CLI rules omitted by Level 5. Missing pack providers and the mandatory evaluator in the released catalog remain visible. Successful resolution with test providers does not verify installable resources.

### 2. Deliver the missing pack resources

- [x] Extend the manifests, catalog, [pack store](../cli/pack_store.py) and agent renderers. Reuse [typed skills](decisions/0046-planning-skills-in-gherkin-delivery.md), [project file protection](decisions/0047-project-file-resources.md) and stack overlays. Version the renderer if it changes how a lock reproduces installed bytes. Test reading old locks and refusal by unsupported clients.
- [x] Implement the pack responsibilities above, including the additional GenAI rules, skills and CI templates. Keep UI variants distinct from backend variants. Include project-specific templates and schemas in the built wheel.
- [x] Select `llm-application` in the GenAI preset for API and CLI targets. Keep it independent of `llm-evaluation` so custom profiles can still select evaluation alone. Verify the four model contracts through the installed pack inventory.
- [x] Add `pdg-integration` to the bundled catalog and wheel. Reuse the GitHub Actions and Azure Pipelines templates. Select files by provider and requested function. Update template version pins to a release that can read profile-based authority. Verify the selected files without executing them.
- [x] Compose a single preview across policy, profile, resolution, lock, resources and generated files. Recheck all sources and destinations before writing. On failure roll back only changes from this operation. Provide recovery steps for interruption and never overwrite intervening edits.

**Exit** · Fresh installations through the pack services produce the expected assets for both presets. An immediate repeat changes no files. Deliberately edited skills, managed blocks and team documents exercise their respective protection rules.

**Increment 2 record** · The [combined setup preview](../cli/preset_install.py) now installs both presets from the bundled catalog. [Verification and recovery](PRESET_PARITY.md#increment-2-pack-installations) cover the pinned renderer, project files, edited instructions, stale inputs and failed writes. The generated CI templates target the proposed 0.27.0 release. Keep them inactive until the compatible release is available. The public installer and release number remain unchanged.

### 3. Make delivery work without a marker

- [x] Build shared project settings from a verified profile and lock or a legacy marker. Select behavior by capability. Reuse the [skill context adapters](decisions/0050-skill-context-from-the-profile.md). Cover `init`, `fix init`, `validate`, `doctor`, `calibrate`, stack changes, extension inventory, evidence, authority and `upgrade`. Never fall back to fewer checks on invalid or incomplete state.
- [x] Share [feature check selection](decisions/0029-feature-artifact-checks.md) between validation and conformance. Preserve repository-wide defect, approval, extension and experiment checks, existing exit semantics and conformance's advisory treatment of forecasts. Prove failure on a broken feature and on a broken fix in a repository with no features.
- [x] Restore the full calibration checklist for preset installs, including all nine decisions for the FastAPI example. Store decisions separately from pack-owned content. Rebuild context and flag stale choices after stack changes. Keep the existing lightweight calibration path for partial custom profiles.
- [x] Run the pinned evaluation fixtures through both preset installations. Trace criterion IDs and evidence through upgrades. Preserve token, baseline, policy and PDG boundaries. Never issue approval or start model calls during installation.
- [x] Make [`verify-authority`](../cli/cmd_verify_authority.py), [`verify-contract`](../cli/cmd_verify_contract.py), doctor and skill context agree on authority from profiles and legacy markers. Keep publication independent. Test an unreachable graph, missing credentials and conflicting settings without reducing enforcement.

**Exit** · Both presets support delivery from a fresh, marker-free installation. Missing evidence and broken artifacts are caught. Existing level installs and manually selected profiles retain their behavior.

**Increment 3 record** · [Project settings](../cli/project_settings.py) now verify the accepted delivery profile, resolution and pack lock. [Consumer tests](../tests/test_preset_delivery.py) cover validation, conformance, calibration, upgrades, evidence and PDG enforcement. See [delivery verification](PRESET_PARITY.md#increment-3-marker-free-delivery) for reproducible checks. The public installer, guided setup, transition rules and README remain in Increment 4.

### 4. Switch entry points and publish guidance

- [x] Route [`apply`](../cli/cmd_apply.py) through the verified pack path. Have [`govkit-setup`](../cli/bootstrap/govkit-setup/SKILL.md) show the same preview and explain how GenAI extends the full spec-driven workflow. Identify the included model contracts and offer the optional agent architecture pack when applicable. Obtain approval and verify the result. `govkit setup` still installs only that skill. Retain manual profile selection.
- [x] Expose both flags in `apply --help` for both presets. Have the setup skill ask separately about reporting and authority, pass only the approved flags and show the remaining CI steps. Include the [README examples](#optional-readme-section-for-teams-using-the-pdg) and update the command and CI guides.
- [x] Implement the [transition rules](#existing-projects-and-rollback). Prove rollback, retained customizations and enforcement before retiring any marker dependency for a migrated project.
- [x] Revise the [README](../README.md), [guided setup](../docs/GUIDED_SETUP.md), [delivery workflows](../docs/DELIVERY_WORKFLOWS.md), request guide, command reference, pack and migration guides, and changelog together. Keep relative links correct when moving the draft into the README. Replace marker-only assertions in [README tests](../tests/test_guided_readme.py) and [wheel setup smoke tests](../tests/wheel_setup_smoke.py) while retaining separate legacy coverage.

**Exit** · Direct and guided paths produce equivalent accepted profiles and effective installations. The published examples run against an isolated wheel. No user needs a level, setup skill or handwritten YAML to start a new preset installation.

**Increment 4 record** · [Direct and guided setup](../docs/GUIDED_SETUP.md) now use the same versioned selection and offline installer. `--expected-digest` binds approval to a fully specified preview. `--agent-architecture` opts an API or CLI into the additional contract. Reviewed [preset migration](../docs/LEGACY_MIGRATION.md#review-a-full-preset-migration) retains existing native guidance and legacy controls. See [verification and remaining rollout work](PRESET_PARITY.md#increment-4-public-installation-and-migration).

## Existing projects and rollback

| State | Expected action |
|---|---|
| Code exists, no GovKit metadata | Offer normal setup, surface collisions and keep existing rules, contracts, tests and workflows. |
| Marker only, including 0.26.0 `spec-driven` | `govkit upgrade` continues on the legacy path. A preset request offers `govkit migrate preview` without migrating. |
| Accepted profile and verified packs | Reapplying the same selection is idempotent. Show a reviewed profile change for new capabilities or preset changes. Preserve custom selections, pins and required checks. Use the pack upgrade path. |
| Both marker and profile | Respect the migration receipt and retained obligations. Report disagreement. Never silently choose a weaker configuration. |
| Incomplete, conflicting or unsafe metadata | Stop before mutation and name the recovery action. Never bootstrap over unresolved state. |

Extend [reviewed migration and rollback](../docs/LEGACY_MIGRATION.md#idempotence-and-rollback) with the complete preset selections. Compare proposed controls with installed controls. Carry forward calibration, custom extensions, active CI, approval policy and any PDG authority requirements. Keep the marker and legacy checks until explicit reconciliation establishes equivalent behavior. A successful pack verification alone cannot establish this.

For a Level 5 API or CLI migration, preview the new `llm-application` default. Reconcile any existing copy before adding a pack to avoid conflicting roots. Preserve prior selections of `skill-oriented-agent-architecture`. Never enable or remove it as a side effect of migration.

**Existing PDG settings** · Omitted flags preserve the accepted selection on reapply and upgrade. Adding one option must leave the other intact. Require an explicit, reviewed profile change to disable an option. Carry existing marker authority into the migration preview without inferring publishing. Preserve edited templates and active workflows. Report conflicts before changing files.

Recheck the approved migration digest, record ownership and test a failed write plus rollback after a user edit. Restore owned changes only when safe. Leave project-owned files intact. Keep `--level` available under the [published retirement policy](../docs/LEGACY_MIGRATION.md#deprecation-and-retirement-policy) and track remaining dependencies in [#220](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/220).

## Release criteria

| Test | Required evidence |
|---|---|
| Shared contract | Attach the [prerequisite results](#evidence-required-before-increment-1) from all three repositories for the same schema and fixture versions. |
| GenAI inheritance | Remove `acceptance.feature` from an otherwise valid GenAI feature. Passing model scores must leave delivery blocked. Restore the file and fail a required model check. Both failures must be visible independently. |
| GenAI defaults | Check that direct and guided `genai` setup both include `llm-application` in the preview, profile and verified lock for new API and CLI projects. Run model preflight without a separate install. Confirm neither architecture pack is added to standalone UIs or a fresh `spec-driven` install. |
| Optional agent architecture | Start with a model-only API and confirm `skill-oriented-agent-architecture` is absent. Exercise a feature that needs governed runtime skills. Verify preflight identifies the missing contract, then explicitly select the pack and confirm both packs resolve once. |
| Supported combinations | Compare Codex, Claude Code and Copilot across GitHub and Azure, all compatible API and CLI stacks and all three UI variants. Include both data stacks for `spec-driven`. Reject `genai` with data and standalone UI with a stack. |
| First install | Reproduce the `test003-gksetup` configuration in a clean fixture with Claude Code, FastAPI and GitHub. Repeat in an edited service and under a monorepo target. Check all ten rule files, six original skills, eight GitHub templates, all nine calibration decisions, idempotence and untouched siblings. |
| Setup and recovery | Compare guided and direct installs. Snapshot before detection, cancelled prompts, missing inputs, stale previews, protected edits, unsafe links and interrupted writes. Prove recovery and both legacy migration paths. |
| Delivery | Create a feature and a fix. Run doctor, validation, conformance and upgrade. Break an approval, a required artifact, LLM preflight and multi-agent topology independently. Confirm the correct check fails each time. |
| AIPOS | Hand over a deterministic feature to both presets. Test probabilistic criteria alone and alongside deterministic tests in one `genai` feature. Verify `spec-driven` preserves an unsupported criterion and reports the missing capability. Cover an incomplete draft, blocked readiness, a missing contract required by the feature, duplicate criteria and unsupported comparisons. Compare reviewed file bytes before and after. |
| Evidence | Test each kind of failure with the other kind passing, both passing, missing required results and advisory findings. Exercise an existing required exact-match check. No duplicate credit for a criterion, no implied CI activation and no external calls. |
| PDG selection | Test both presets × both CI providers × all four flag combinations. Compare CLI and guided setup, the accepted settings, the exact template set and the verified lock. Check repeated runs, adding the second option, rollback and migration from an authority-enabled marker. |
| PDG authority | With enforcement selected, test authorization, withdrawal, drift, missing configuration and an unavailable graph. Verify the trusted gate rejects removing the authority setting. Reporting alone must never require authority. Authority alone must never post results. |
| AIPOS to PDG | In an isolated integration test, hand off a reviewed mixed feature, index a human-approved baseline, record deterministic and probabilistic results, then verify the graph shows both under the correct revisions. Assert that a mismatched baseline, a pull request or missing publishing credentials cannot post a run. Use a local test graph or test double in CI. |
| Documentation and wheel | Run focused regressions and `./full_test` (including `./run_tests`). Run setup, pack, migration and evidence smoke tests in a runtime-only environment. Execute README commands from the wheel, verify links and walk through the PM path without GovKit installed. |

**Release decision** · Attach the comparison results, remaining differences and two handoff examples to the implementation review. Hold the switch if any required workflow is missing, a control silently loses coverage or the documented handoff cannot be reproduced.
