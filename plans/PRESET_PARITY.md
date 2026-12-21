# Preset parity and inputs

[Increment 1](PACK_BASED_PRESETS_PLAN.md#1-capture-parity-and-agree-on-the-inputs) defines the selection that the pack installer must deliver. The public CLI still installs the 0.26.0 bundle for `--preset spec-driven`. The following revisions are internal proposals.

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
- [PDG options](PACK_BASED_PRESETS_PLAN.md#optional-pdg-integration) are independent and additive. Publishing defaults to `false` and authority to `none`. A marker may carry authority forward without enabling publishing. An omitted option preserves an accepted value. Disabling one needs a reviewed profile change. Both options require a CI provider and one `pdg-integration` selection. Positive settings are preview-only until runtime support ships.

### Ownership and remaining gaps

| Output | Owner and update rule |
|---|---|
| `.govkit/profile.yaml` | The team approves changes to its desired state. A preview never writes it. |
| `.govkit/resolution.json`, `.govkit/pack-lock.json` and `.govkit/packs/` | GovKit generates and verifies these in place of a new marker. Stop on drift. |
| Agent skills and scoped rules | Protect installed resources. Edit only owned blocks in shared guidance such as `AGENTS.md`. |
| Project documents, policy, templates and `.govkit/skill_context.yaml` | Preserve team edits and surface collisions. CI templates stay inactive. |
| `features/` and `GOVKIT_SETUP_REVIEW.md` | Create the feature directory without changing any existing package. Produce the review at the project root. |

The resolver reports missing providers in today's bundle. The tests use temporary manifests for `agent-governance`, `delivery-assurance`, `genai-operations` and `pdg-integration`, and a test-only optional evaluator revision. The released `llm-evaluation` still requires `llm-exact-match`. The preview reads current selectors for expected destinations. Increment 2 must supply real resources and compare rendered bytes. Increment 3 must exercise the commands without a marker. Public flags and README cutover remain in Increment 4.

## Verification on the Increment 1 branch

- The fast suite passed 8,686 tests and skipped two agent-specific cases. The end-to-end suite passed 269 distinct cases after rerunning the TypeScript checks with the local npm cache. It skipped 48 cases requiring unavailable Java, .NET or Go tooling and one Codex-specific case.
- Two independent captures from the published wheel produced identical JSON. A locally built wheel installed with only runtime dependencies matched all 168 cases with the four reviewed starter changes. The offline FastAPI smoke test confirmed the released CLI still writes a Level 4 marker.
- Ruff checks and formatting passed for all changed Python files. The checks used isolated targets and a temporary 0.26.0 environment.
