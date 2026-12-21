# Preset parity and inputs

[Increment 1](PACK_BASED_PRESETS_PLAN.md#1-capture-parity-and-agree-on-the-inputs) defines the selection that the pack installer must deliver. The [public installer](#increment-4-public-installation-and-migration) now uses the same pack services as the internal comparisons. The 0.26.0 wheel remains the reference for comparison.

## What the wheel actually installs

The [frozen observations](../tests/fixtures/preset-baseline-0.26.0.json) cover 90 Level 4 installs and 78 Level 5 installs. Each uses a fresh target. There are three agents, two CI providers, five stacks each for API and CLI, and three standalone UIs. The two data stacks support Level 4 only.

| Observed outcome | Requirement for the pack implementation |
|---|---|
| Claude Code, FastAPI and GitHub at Level 4 give ten rules, six skills, eight CI templates and nine calibration sections. | Keep all of these. Additional pack skills are allowed. |
| Level 5 drops `l3-ui-nextjs-quality-gate.yml` in all six Next.js combinations. | Start with the Level 4 templates and add the GenAI templates. |
| Level 5 drops the adapters, ports, security and services instructions for Copilot CLI on all five stacks and both providers. | Keep all four rules in addition to the GenAI rules. |
| The higher selection changes the top-level governance rule for every agent. | Retain the GenAI guidance and verify the underlying spec-driven obligations. Compare scoped rule content independently of file counts. |
| On empty targets `doctor` reports unmatched rule globs (D001) in 108 cases. The missing SDK warning (D008) appears for all 78 Level 5 cases. | Distinguish project findings from pack integrity. Reproduce the findings before changing diagnostics. |
| Empty validation exits successfully. An unfinished feature and an unfinished fix each fail validation in isolation. | Compare feature and fix results separately so a failing draft cannot hide a skipped fix check. |

The [legacy tests](../tests/test_legacy_resolution.py) retain the original selector digests and check the observed paths, rule and starter hashes, checklist, command statuses and check identifiers. The four API and CLI evaluation starters include the reviewed comment changes from [#370](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/370). Their new hashes are pinned separately. SHA-256 uses LF line endings for text files.

### Reproduce the reference

Run from a checkout. Use the published wheel even when a local build has the same version number. The [collector](../tests/preset_reference.py) checks the wheel SHA-256 and the installed CLI payload. It uses the existing case list, reads no preset proposal and runs each consumer with an empty executable search path.

```bash
work=$(mktemp -d)
python3 -m venv "$work/env"
"$work/env/bin/python" -m pip download --only-binary=:all: --no-deps --dest "$work" govkit==0.26.0
wheel="$work/govkit-0.26.0-py3-none-any.whl"
"$work/env/bin/python" -m pip install "$wheel"
"$work/env/bin/python" -I tests/preset_reference.py "$wheel" > "$work/observed.json"
diff -u tests/fixtures/preset-baseline-0.26.0.json "$work/observed.json"
```

Published wheel SHA-256 is `f01e31cf616efd802a274a94c4a419dd8be31ab388e51f34c348949051562d70`. Review differences before changing the fixture. The section keys select the relevant axes from `agent|project type|level|CI|stack`. Capture fails if an omitted axis changes a result.

## Version 1 decisions

[Preview](../cli/preset_selection.py) constructs a candidate for review and calls the pack resolver once. No approval is recorded. The [selection tests](../tests/test_preset_selection.py) compare both variants to the independent reference.

- `spec-driven@1` requires application governance, architecture contracts, Gherkin delivery, agent governance and delivery assurance.
- `genai@1` starts with that selection. Add LLM evaluation and GenAI operations, plus LLM application contracts for API and CLI projects. Keep skill-oriented agent architecture opt-in on those projects. Data uses `spec-driven`. A standalone UI omits the stack and both architecture extensions.
- The proposed policy requires behavior review, Gherkin, non-functional requirements, architecture preflight, tests, evidence and team approval. GenAI adds preflight and model evaluation where applicable. The [seven shared artifact checks and five additions](decisions/0029-feature-artifact-checks.md) are pinned by identifier. The forecast stays advisory. Only explicit executable check requirements belong in `policy.required_checks`.
- Only complete, explicit, conflict-free choices qualify for unattended setup with the published defaults. Detection, prompts, migration or a changed profile need review. Preserve the team's source references, policy, custom capabilities, pins and checks. Compare prior required checks from the verified lock even when a pack was unpinned.
- [PDG options](PACK_BASED_PRESETS_PLAN.md#optional-pdg-integration) are independent and additive. Publishing defaults to `false` and authority to `none`. A marker may carry authority forward without enabling publishing. An omitted option preserves an accepted value. Disabling one needs a reviewed profile change. Both options require a CI provider and one `pdg-integration` selection. The verified profile supplies authority at runtime. Public setup flags follow in Increment 4.

### Ownership

| Output | Owner and update rule |
|---|---|
| `.govkit/profile.yaml` | The team approves changes to its desired state. A preview never writes it. |
| `.govkit/resolution.json`, `.govkit/pack-lock.json` and `.govkit/packs/` | GovKit generates and verifies these in place of a new marker. Stop on drift. |
| Agent skills and scoped rules | Protect installed resources. Edit only owned blocks in shared guidance such as `AGENTS.md`. |
| Project documents, policy, templates and `.govkit/skill_context.yaml` | Preserve team edits and surface collisions. CI templates stay inactive. |
| `features/` and `GOVKIT_SETUP_REVIEW.md` | Create the feature directory without changing any existing package. Produce the review at the project root. |

At the end of Increment 1, the resolver reported missing providers. Its tests used temporary manifests for `agent-governance`, `delivery-assurance`, `genai-operations` and `pdg-integration`, and a test-only optional evaluator revision. The released `llm-evaluation` still requires `llm-exact-match`. Increment 2 replaced the temporary providers and compared rendered bytes. Increment 3 exercises the commands without a marker. Public flags and README cutover remain in Increment 4.

## Verification on the Increment 1 branch

- The fast suite passed 8,686 tests and skipped two agent-specific cases. The end-to-end suite passed 269 distinct cases after rerunning the TypeScript checks with the local npm cache. It skipped 48 cases requiring unavailable Java, .NET or Go tooling and one Codex-specific case.
- Two independent captures from the published wheel produced identical JSON. A locally built wheel installed with only runtime dependencies matched all 168 cases with the four reviewed starter changes. The offline FastAPI smoke test confirmed the released CLI still writes a Level 4 marker.
- Ruff checks and formatting passed for all changed Python files. The checks used isolated targets and a temporary 0.26.0 environment.

## Increment 2 pack installations

The [catalog adapter](../cli/preset_assets.py) selects the shared assets for the accepted project type, stack, agent and provider. It uses the existing agent manifests, stack overrides, starters and CI catalog. Each selected pack gets an explicit manifest and a digest of its files. The [pack store](../cli/pack_store.py) can reproduce `preset-v1` output from the pinned copies alone, even after a distribution change.

| Pack | Installed resources |
|---|---|
| [Agent governance](../extensions/agent-governance/manifest.yaml) | Native instructions, scoped rules and the ADR, PR and fix-record skills. Codex instructions follow the detected service roots. |
| [Delivery assurance](../extensions/delivery-assurance/manifest.yaml) | Approval policy, pinned feature starter and the provider's applicable delivery, evidence and boundary templates. Architecture contracts continue to supply stack documents, templates and schemas. |
| [GenAI operations](../extensions/genai-operations/manifest.yaml) | Model guidance, applicable operating rules, skills, starters and gates. GenAI retains the Next.js foundation gate and the four Copilot CLI rules. |
| [LLM evaluation 1.1.0](../extensions/llm-evaluation/manifest-1.1.0.yaml) | GenAI uses the optional exact-match evaluator. Manual evaluation-only profiles retain the published default. Pins and explicit requirements survive. A retained provider cannot silently drop a required check. |
| [PDG integration](../extensions/pdg-integration/manifest.yaml) | Reporting and authority templates are selected independently. Generated templates pin `govkit~=0.27.0` for the proposed release. Increment 3 adds profile-based authority. Keep these templates inactive until a compatible client ships. |

The [setup service](../cli/preset_install.py) previews policy, profile, resolution, pack content, ownership, context, features directory and setup review together. On acceptance it stages files, repeats the preview, checks destinations before replacing them, writes the lock last and verifies resource integrity and the extension inventory. It makes no network calls and runs no templates or evaluators. The public `apply` path stays on the existing installer until Increment 4.

The [consumer tests](../tests/test_preset_install.py) compare rule hashes and installed destinations to the 0.26.0 reference. At Increment 2 one intentional difference applied to the Codex dbt staging rule on both CI providers. The new managed-block hash covers the final text after keyword expansion. The old installer hashed the unexpanded template. Only that hash line differs.

### Recovery after a failed or interrupted setup

1. Preserve the current working tree and any paths named in the error. Caught failures roll back completed writes whose bytes still match this operation. An intervening edit stays in place.
2. After process termination or power loss, inspect the changes against the original preview and the last known good revision. A staging directory or partially written metadata can remain. Preserve any team edits before restoring the prior profile, resolution, lock and owned resources together. For a first install, set aside only files confirmed to be from the interrupted operation. Keep existing instructions, policies, workflows and feature packages.
3. For an existing installation run `govkit pack verify --target .` and `govkit extension list --installed --target .`. Resolve any drift or conflicting contract roots. Prepare a fresh preview and review the resulting changes before retrying. A lock verifies owned resources. It cannot establish that project tests passed or CI is enabled.

### Increment 2 verification

- In a temporary runtime-only environment, the built wheel installed all 90 spec-driven and 78 GenAI configurations. The second preview of each had no pending writes. The API and CLI GenAI inventory verifies the four LLM contracts. Standalone UIs omit both architecture extensions.
- The candidate verified a lock created by the published 0.26.0 wheel. That older client rejected both new locks at the unknown renderer. The public preset still produced its Level 4 marker.
- Both presets, both providers and all four PDG selections were exercised offline. Tests also cover existing documents, managed blocks, modified skills, unsafe paths, stale sources and destinations, and a failure just before lock publication.


## Increment 3 marker-free delivery

[Project settings](../cli/project_settings.py) read the verified profile, resolution and lock for a delivery installation. Legacy commands retain their existing marker path. A partial custom profile still gets lightweight calibration. Reconcile conflicting settings before changing a project. Restore missing or changed metadata and owned resources together, then run `govkit pack verify --target .`. A level override cannot reduce a delivery profile's checks.

| Operation | What to verify |
|---|---|
| `init` and `fix init` | The project type selects the pinned starter without prompting. Validation and repository conformance each reject a broken fix when there are no features. |
| `validate` and `conform` | Full and scoped validation share seven feature checks with conformance. LLM evaluation adds five checks. Conformance reports forecasts as advisory. Defects, approval policies, extensions and experiments retain separate checks. |
| `calibrate` and `stack apply` | Non-interactive calibration produces the checklist. Interactive calibration records the team's decisions in `.govkit/calibration.json`. FastAPI has nine decisions. A stack change refreshes skill context and doctor reports stale decisions as D023. |
| `upgrade` and `evidence` | The accepted selection, custom requirements, policy, tokens, reviewed criteria and evidence files survive refresh. A changed Git tree makes earlier evidence stale. Rerun the tests and record results for the new tree. |
| PDG | The verified profile supplies the opt-in to both authority commands, doctor and agent guidance. D021 reports a stale authority copy. Reporting alone leaves authorization off. The trusted gate still needs `--require-authority --enforce`. |

The [pinned handoff cases](../governance/fixtures/evaluation-v2/expected.json) run through both presets. A deterministic feature is valid on either. A model or mixed feature on a fresh `spec-driven` install reports the missing `llm-evaluation` capability and leaves the feature untouched. The GenAI tests withhold each required result or fail it independently. The [tests](../tests/test_preset_delivery.py) use local Git repositories and a graph double. They do not post results, issue approvals or run models.

Two changes to agent guidance are intentional. The preset copies read `.govkit/profile.yaml` and stop on failed pack verification. The [resource tests](../tests/test_preset_install.py) account for those exact edits and the corresponding managed-block hashes before comparing the remaining rule text to the published release.

### Reproduce the delivery comparison

Use an isolated environment with only the candidate wheel and its runtime dependencies. Run these from the checkout, replacing `$wheel_python` with that environment's Python. The [comparison](../tests/wheel_preset_delivery_smoke.py) now invokes the public `apply` command and downstream delivery commands on temporary targets. The package version remains unchanged pending release review.

```bash
"$wheel_python" -I tests/wheel_preset_delivery_smoke.py
"$wheel_python" -I tests/wheel_pack_smoke.py
```

For a narrower check, pass one or more quoted case keys after the first script name, for example `'claude-code|api|4|github|python-fastapi'`. The level in a key identifies a published reference case. The new installation has no marker.

### Increment 3 verification

- In the runtime-only wheel comparison, all 90 spec-driven and 78 GenAI installations matched the published starter selection, checklist headings, doctor finding codes and command exit statuses. Each upgraded with a verified lock and extension inventory. The empty fixtures retain D001 for unmatched rule globs and D008 where the project has no model SDK.
- The pack smoke test covered all 13 providers, 37 supported installations and two unsupported agent selections. Wheel checks also passed for setup on new and existing projects, conformance controls, migration, evidence, authority and baselines.
- The end-to-end suite passed 269 tests. It skipped 48 cases requiring unavailable Java, .NET or Go tooling and one agent-specific case. The public installer and guided migration tests for the new presets remain in Increment 4.

## Increment 4 public installation and migration

[CLI tests](../tests/test_apply_preset.py) compare direct installs with the setup skill's approved command. Both presets, GitHub and Azure and all four combinations of PDG flags yield matching profiles, contexts and locks. Each option can be added without removing the other. A different digest blocks stale approvals. Adding governed agent contracts preserves an existing readiness token. Reapplying `spec-driven` to a GenAI profile leaves the stronger requirements in place.

The [wheel setup check](../tests/wheel_setup_smoke.py) reads all eight preset examples from the README and runs them in temporary projects, including an existing monorepo component. It simulates the developer's terminal responses, compares installed bytes for each agent and exercises the manual profile route independently. The setup skill itself is the only extra file on the guided route.

[Migration checks](../tests/test_preset_migration.py) install real Level 4 and 5 projects. They preserve marker authority, team CI and approval files, calibration, custom extensions and existing optional agent architecture. Existing native rules and skills stay under legacy control. The lock verifies the new resources. `govkit conform` keeps retained checks required and reports unverified enforcement as unknown. A changed receipt or source requires reconciliation. A failed write rolls back, edited owned resources block rollback and edited project files survive it. Migration does not retire the marker.

### Handing a feature to Engineering

See the [two handoff examples](../docs/DELIVERY_WORKFLOWS.md#two-handoff-examples) and [original contract evidence](PACK_BASED_PRESETS_PLAN.md#prerequisite-implementation-record). The [AIPOS producer](https://github.com/Accelerated-Innovation/aipos-plugins/tree/d2f8672e15d7873b4ab057284e34f1d84e96be38) passed 15 offline contract tests in a Python environment without GovKit. The [discovery engine reader](https://github.com/Accelerated-Innovation/discovery-engine/tree/b375784eff1b6674dcba1cf2ff030d737d263094) passed seven shared contract tests. All three manifests matched revision `evaluation-v2.1` and the SHA-256 recorded in the plan.

Review [AIPOS #120](https://github.com/Accelerated-Innovation/aipos-plugins/pull/120) and verify released readers before switching the producer default. The package version and existing starter format are unchanged. The CI templates target the proposed 0.27.0 release. Keep them inactive until the compatible CLI is available.

### Increment 4 verification

- The rebuilt runtime wheel passed all 168 public-command configurations, 56 per agent. The comparison exercised the same starter, doctor, calibration, validation, conformance, defect and upgrade checks as Increment 3.
- All seven runtime smoke suites passed. The pack suite covered 13 packs and 37 installations. Setup covered all eight README preset examples and both direct and guided installations on all three agents. The migration suite covered the original three legacy cases and both full preset paths.
- Both presets passed `govkit validate` with the backend schema contract and React dashboard worked examples. The focused regression run passed 462 tests.

To repeat the public example and migration checks in the [isolated environment](#reproduce-the-delivery-comparison), run

```bash
"$wheel_python" -I tests/wheel_setup_smoke.py
"$wheel_python" -I tests/wheel_migration_smoke.py
```
