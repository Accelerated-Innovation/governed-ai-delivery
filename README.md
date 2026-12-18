# govkit — Governed AI Delivery

[![PyPI version](https://badge.fury.io/py/govkit.svg)](https://badge.fury.io/py/govkit)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://pypi.org/project/govkit/)
[![License](https://img.shields.io/badge/license-Apache%202.0-green.svg)](LICENSE)
[![Publish](https://github.com/Accelerated-Innovation/governed-ai-delivery/actions/workflows/publish.yml/badge.svg)](https://github.com/Accelerated-Innovation/governed-ai-delivery/actions/workflows/publish.yml)

AI coding agents are powerful — but without constraints, they drift. They invent architecture, skip tests, ignore NFRs, and make decisions that belong to your team. **govkit** puts the agent inside a governed system where your architecture contracts, acceptance criteria, and evaluation thresholds are the source of truth, not the agent's training data.

```bash
pip install govkit
govkit --help
```

The capability workflow below needs govkit 0.22.0 or later, which adds
`discover`, `profile`, `pack` and the other capability commands. Check
`govkit --version`; on an older install, run `pip install --upgrade govkit` or
continue with the supported legacy commands.

Start by inspecting existing repository evidence. Review an explicit capability profile, preview its selected resources, then apply only the accepted changes. Follow the [capability-based onboarding guide](docs/CAPABILITY_ONBOARDING.md) for executable examples, installed skill names and a control that demonstrates both passing and failing results. Existing legacy installations have a separate [migration and rollback path](docs/LEGACY_MIGRATION.md).

New to govkit? Start with [capability-based onboarding](docs/CAPABILITY_ONBOARDING.md). The [introductory tutorial](GOVKIT_TUTORIAL.md) also explains the supported legacy bundle and feature workflows.

> govkit works with any project language — Python, C#, Java, Go, TypeScript, or anything else. It copies Markdown specs, YAML configs, and Gherkin feature files into your project directory. Python is a dev-machine tool requirement only; it is not added as a project dependency.

<!-- TODO: Add terminal recording of `govkit apply --agent claude-code --target .` here using asciinema (https://asciinema.org) or VHS (https://github.com/charmbracelet/vhs) -->

---

## Get started with capabilities

You need Python 3.11+ and an agent integration: Claude Code, Copilot or Codex.
Inspect first with `govkit discover --target .`; observed code is not accepted policy.
Then follow [the onboarding recipe](docs/CAPABILITY_ONBOARDING.md) to:

1. Review a profile referencing the team's accepted sources and required controls.
2. Preview profile metadata and selected pack resources without writing to the project.
3. Apply the accepted profile, install the reviewed packs, and verify their lock.
4. Execute the required controls explicitly and inspect evidence before planning a change.

Capabilities such as application governance, Gherkin delivery and LLM evaluation
can be selected independently. New adoption does not require level flags, a full
architecture library or mandatory calibration. A skill, installed file or ready
plan does not prove that a control ran. CI generation and protected enforcement
remain separate, explicit steps.

Already have a legacy `.govkit/marker.json`? Start with the
[migration preview](docs/LEGACY_MIGRATION.md), preserving configured requirements,
customizations and rollback.

> **Deprecation notice.** Starting with 1.0.0, level-based legacy installation
> (`govkit apply`/`upgrade`, `--level`, legacy manifests and `.govkit/marker.json`)
> is deprecated. It stays supported and optional throughout 1.x. It will be removed
> no earlier than 2.0.0, which ships at least six months **and** two minor releases
> (1.1.0, 1.2.0) after 1.0.0, and only after profile equivalents for marker-only
> features ship ([#220](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/220)).
> Legacy commands print a one-time notice; set `GOVKIT_NO_LEGACY_WARNING=1` to
> suppress it. See the [deprecation policy](docs/LEGACY_MIGRATION.md#deprecation-and-retirement-policy).

### Windows installation paths

Use a short virtualenv path, such as `C:\venvs\govkit`, especially on machines
where Windows long paths are disabled. From 0.22.0, the wheel layout reserves room
for a **124-character absolute virtualenv path**: its longest bundled member is
116 characters, plus `\Lib\site-packages\` (19), leaving the terminating NUL
within the legacy 260-character limit. This is a GovKit payload budget, not a
guarantee for arbitrary dependencies or deeply nested consumer projects.

For deeper environments, shorten the path or have your administrator enable
[Windows long-path support](https://docs.python.org/3/using/windows.html#removing-the-max-path-limitation)
before installation. If an earlier install failed partway through with a path
error, retry in a fresh, shorter virtualenv. Wheels before 0.22.0 use the longer
layout; see [#129](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/129).

## Legacy bundle setup in 4 steps

This section describes the existing level-based installer. Choose it when you
intend to install that consumer bundle; it is separate from the capability-based
onboarding above. Its generic contracts need calibration before they govern a
real project.

You need **Python 3.11+** on your machine (govkit is a dev tool, never a project dependency) and **an AI coding agent** — Claude Code, GitHub Copilot, or OpenAI Codex. govkit ships the governance configuration; you bring the agent.

Work top to bottom. Steps 1–2 install governance; steps 3–4 make it govern *your* project, not a generic one.

### 1. Install govkit

```bash
pip install govkit
```

### 2. Apply it to your project

From your project root:

```bash
govkit apply --agent claude-code --target .
```

govkit detects your stack (language, framework, CI), scaffolds the agent rules + architecture contracts, and writes a `.govkit/` marker recording your configuration. Prefer to set everything explicitly, or use a different agent/type/level? See [Choose your options](#choose-your-options).

### 3. Calibrate the defaults to your repo

> [!IMPORTANT]
> **This step is not optional.** The files govkit installs are sound *generic* defaults — and your agent treats them as law. If you skip calibration, the agent governs your project against someone else's architecture decisions.

```bash
govkit calibrate
```

`govkit calibrate` walks you through a **9-step review** — installed configuration, tech stack, architecture boundaries, API/query conventions, testing + BDD policy, agent guidance, rules, CI gates, and skill context. For each step it shows the installed default *next to what it detected in your repo*, then you confirm or modify. Prefer to review with the team first? `govkit calibrate --non-interactive` writes a `GOVKIT_CALIBRATION_CHECKLIST.md` todo file instead.

> 💡 **Let the agent help — but you decide.** You can ask the agent to draft edits — *"update `TECH_STACK.md` to match our `pyproject.toml`"* or *"align `BOUNDARIES.md` with our actual folder layout"* — pointing it at evidence you already have (dependency manifests, existing code). **You confirm every change.** These files are the source of truth that governs the agent; don't let it invent its own guardrails from its training data — that's the exact drift govkit exists to prevent.

### 4. Commit your governance baseline

```bash
git add .govkit .claude/ docs/ governance/ ci/
git commit -m "chore: add govkit governance baseline"
```

> For Copilot, stage `.github/` instead of `.claude/`; for Codex, stage `AGENTS.md` and `.agents/`. govkit installs its governance into those agent-owned locations and does not create a top-level `CLAUDE.md` / `copilot-instructions.md`, so your own instruction file (if any) stays out of this commit.

You're ready to build. See [The feature lifecycle](#the-feature-lifecycle) for how you drive the agent through a feature, and run [`govkit doctor`](#commands) once you have source code (and in CI) to catch governance that has drifted out of sync with your repo.

> **Upgrading later?** `pip install --upgrade govkit && govkit upgrade --target .` refreshes the files govkit owns without touching the contracts you've customized. See [Keeping contracts up to date](#keeping-contracts-up-to-date).

---

## Choose your options

These options belong to the legacy bundle installer. New profiles select explicit
capabilities and policy through the onboarding guide above.

Each `govkit apply` configures **one project shape**. Pick one value per flag:

| Flag | Options | Pick this if… |
|---|---|---|
| `--agent` | `claude-code` · `copilot` · `codex` | …matches the AI tool your team uses |
| `--type` | `api` · `cli` · `ui-react` · `ui-angular` · `ui-nextjs` · `data` | …describes this repo (or subdir) — backend service, CLI, standalone UI framework, or governed data project |
| `--level` | `3` · `4` · `5` | …`3` governed foundations (default) · `4` spec-driven delivery · `5` GenAI operations — see [Maturity Levels](#maturity-levels) |
| `--ci` | `github` · `azure` | …your CI platform |
| `--stack` | `python-fastapi` · `dotnet-aspnet` · `java-spring-boot` · `nodejs-fastify` · `go-gin` · `python-dbt` · `databricks-lakehouse` | …backend/data only; auto-detected, defaults by type (`python-fastapi` for `api` / `cli`, `python-dbt` for `data`). See [Switching Tech Stacks](#switching-tech-stacks) |

Running `govkit apply` with no `--type`/`--ci`/`--stack` flags prompts interactively and auto-detects sensible defaults from your repo, including Next.js from `package.json`, `python-dbt` from `dbt_project.yml`, and `databricks-lakehouse` from `databricks.yml` / `databricks.yaml`. UI types are standalone and do not accept `--stack`. A `.govkit` marker records every choice so later commands (`calibrate`, `validate`, `upgrade`, `doctor`) need no re-specification.

<details>
<summary><b>Full example commands for every combination</b></summary>

```bash
# Level 3: Governed AI Delivery (Foundations) — agent rules + architecture docs only (default)
govkit apply --agent claude-code --level 3 --type api --ci github --target .

# Level 4: Spec-Driven Add-On — adds governed per-feature artifacts
govkit apply --agent claude-code --level 4 --type api --ci github --target .

# Level 5: GenAI Operations plus provider-neutral LLM application contracts
govkit apply --agent claude-code --level 5 --type api --ci github --target .
govkit extension add llm-application --target .

# Python CLI tool + Azure DevOps
govkit apply --agent copilot --type cli --ci azure --target .

# React UI project (L4)
govkit apply --agent copilot --level 4 --type ui-react --ci github --target .

# Angular UI project (L4) on OpenAI Codex
govkit apply --agent codex --level 4 --type ui-angular --ci github --target .

# Next.js App Router + Tailwind CSS UI project (L4)
govkit apply --agent codex --level 4 --type ui-nextjs --ci github --target .

# Data project (L4) — dbt-layered, python-dbt stack inferred from dbt_project.yml
govkit apply --agent claude-code --level 4 --type data --ci github --target .

# Pick a non-default backend stack
govkit apply --agent claude-code --level 4 --type api --ci github --stack dotnet-aspnet --target .
```

Fullstack-in-one-repo is supported via the [monorepo pattern](docs/MONOREPO_PATTERN.md) — one `govkit apply` per subdirectory. There is no `--type fullstack`.

</details>

### What gets installed

Declarative configuration is available through `govkit profile preview` and `govkit profile apply`. This path validates independent capabilities and accepted policy, then saves only profile/resolution metadata; use `govkit pack preview` / `apply` for pinned resources and native skills. See [capability packs](docs/CAPABILITY_PACKS.md) for composition, ownership, offline verification, and independent controls. See [declarative profiles](docs/DECLARATIVE_PROFILES.md) for the contract, protection rules, and worked examples. The legacy installation commands below retain their existing behavior.

After applying, your project contains artifacts appropriate to the shape you picked.

**Backend shape** (`--type api` or `--type cli`):

```
your-project/
├── .claude/rules/govkit/        — governance.md + layer rules
│   └── governance.md, api.md, services.md, ports.md, adapters.md, security.md, repo-scope.md
├── .claude/skills/              — govkit skills, all govkit- prefixed
│   └── govkit-architecture-preflight/, govkit-spec-planning/, govkit-implementation-plan/, govkit-adr-author/, govkit-pr-author/
├── docs/backend/
│   ├── architecture/   — ARCH_CONTRACT, API_CONVENTIONS, TECH_STACK, etc.
│   └── evaluation/     — eval_criteria.md, scoring rubrics
├── features/           — created empty at L4+; scaffold your first feature with govkit init
├── governance/backend/schemas/   — eval_criteria.schema.json
└── ci/github/ (or azure/)        — l3-quality-gate.yml + L4/L5 gates
```

> **govkit does not create or overwrite a top-level `CLAUDE.md` / `.github/copilot-instructions.md`.** Its governance loads from the `govkit/` namespace above (Claude Code and Copilot both auto-load those directories), so your own instruction file is left untouched. Copilot's equivalents live under `.github/instructions/govkit/` (rules) and `.github/skills/govkit-*` (skills). Codex has no rules directory, so its governance installs as a **managed block** inside `AGENTS.md` — at the root and per layer (`api/AGENTS.md`, `services/AGENTS.md`, …) — fenced by `<!-- BEGIN/END GOVKIT GOVERNANCE -->` and preserving whatever you wrote around it; Codex skills go under `.agents/skills/govkit-*`.

**UI shape** (`--type ui-react`, `--type ui-angular`, or `--type ui-nextjs`):

```
your-project/
├── .claude/rules/govkit/
│   ├── governance.md         — root UI governance (loads every session)
│   ├── governance-src.md     — UI layer rules, path-scoped to src/** (Claude Code)
│   └── repo-scope.md, test-first.md (L4+), spec-compliance.md (L4+)
├── .claude/skills/
│   └── govkit-ui-architecture-preflight/, govkit-ui-spec-planning/, govkit-ui-implementation-plan/, govkit-ui-adr-author/, govkit-pr-author/
├── docs/ui/
│   ├── architecture/   — shared contracts plus react|angular|nextjs subdirs
│   ├── design/         — editable BRAND.md visual-direction contract
│   └── evaluation/     — eval_criteria.md, scoring rubrics
├── governance/ui/      — schemas, templates
└── ci/github/ (or azure/)  — framework-aware UI quality/evaluation gates
```

> As with the backend shape, no top-level `CLAUDE.md` / `copilot-instructions.md` is created. Copilot installs the same content under `.github/instructions/govkit/` (with `applyTo:` globs, `src/**`-scoped for the layer rules); Codex uses managed blocks in `AGENTS.md` at the root and under `src/`.

For `ui-nextjs`, the payload is server-first and API-first: App Router and
Server Components by default, typed backend API adapters, Tailwind CSS v4, and
a hard prohibition on direct SQL, database clients/ORMs, migrations, and
connection strings. Route Handlers and Server Actions may form a thin BFF for
session/token/protocol/limited aggregation concerns, but never own business
logic. `govkit doctor` enforces the statically detectable parts of this
boundary.

Backend installs ship no UI artifacts; UI installs ship no backend artifacts. The CI dispatch is type-aware: backend types get backend gates, React/Angular get their existing UI gates, and Next.js gets dedicated Next-aware gates. For fullstack monorepos, run one `govkit apply` per app subdirectory — see the [monorepo pattern](docs/MONOREPO_PATTERN.md).

> **Starter templates and worked examples** are bundled inside the govkit package, not copied into your project by `govkit apply`. Use `govkit init <feature-name>` to scaffold a new feature from the appropriate starter, or run `govkit list` to see what is available.

---

## Commands

| Command | What it does |
|---|---|
| `govkit profile preview/apply` | Preview or save explicit capability/policy metadata without installing resources. |
| `govkit request template/plan` | Propose a request and resolve its workflow against accepted policy. See [request workflows](docs/REQUEST_WORKFLOWS.md). |
| `govkit apply` | Install / scaffold a legacy governance bundle into your project. Detects your stack, writes the `.govkit` marker. |
| `govkit calibrate` | Guided, type-aware review to make installed defaults match your repo. UI reviews include brand readiness; `--non-interactive` writes a checklist file and `--only <step>` revisits one decision. |
| `govkit doctor` | Read-only **governance-fit** checks (rule globs, CI/stack/language/framework fit, stale baselines, extensions, and the Next.js database boundary). Run once you have source code, and in CI. Monorepo-aware. It also warns (D022) about a [Development Token record](docs/DEVELOPMENT_TOKEN.md) that does not match its schema. |
| `govkit validate` | Level-aware compliance check over **features** (artifact existence, Gherkin structure, NFR coverage, eval-criteria schema, prediction thresholds), **fix records** (schema, eligibility conditions) and **ADR approval attestation** (the policy is well-formed and names a real approver; ADRs claiming `Accepted` without an approval record). No-op at L3. `--feature` narrows the run to named features and `--known-failures` separates new failures from accepted existing ones; see [known failures](docs/KNOWN_FAILURES.md). |
| `govkit init <feature>` | Scaffold a new feature folder from the appropriate starter (L4+). |
| `govkit fix init <id>` | Scaffold a defect-lane fix record at `fixes/<id>/fix.yaml` (L4+) — one artifact instead of five, for a change that restores already-established behavior. |
| `govkit evidence` | Report measured quality evidence from CI artifacts — a verdict per rubric dimension, with unmeasured ones reported as INCONCLUSIVE rather than green. `--feature` reports one feature's scenarios against the test results and its criteria against measured scores, and exits 0 only when all of them passed; `--json` prints that report as JSON. `--record`, run straight after the tests, ties the results to the commit and working tree; results without a current record do not count. See [feature evidence report](docs/EVIDENCE_REPORT.md). |
| `govkit baseline check` | Compare each feature's `acceptance.feature` and `eval_criteria.yaml` in the working tree with the same files at the baseline, the nearest `baseline/*` Git tag behind the current commit, and list the scenarios and criteria added, revised or removed. Offline and read-only; it needs no Product Definition Graph and creates no tag. Exits 0 when equal, 1 when any feature differs and 2 when it could not start. See [baseline check](docs/BASELINE_CHECK.md). |
| `govkit baseline publish` | Ask the Product Definition Graph to index the baseline tag. Sends the repository and the tag only; the address and the credential come from the environment. Creates no tag. Exits 0 when indexed at the local tag's commit, 1 on a refusal, another commit indexed or a failed package, 2 when it could not start and 3 on no usable answer. See [baseline publish](docs/BASELINE_PUBLISH.md). |
| `govkit verification-run build` | Build a verification run for the Product Definition Graph from the recorded results of every feature: identifiers, revision digests and outcomes, compared with a baseline tag. Writes one document and sends nothing. See [verification run](docs/VERIFICATION_RUN.md). |
| `govkit verification-run push` | Post a built verification run to the Product Definition Graph. The address comes from the environment, with a service token or a client identifier and secret that are exchanged for a fresh one; only the document's request is sent. A separate, explicit step, meant for CI on the default branch. See [verification run](docs/VERIFICATION_RUN.md). |
| `govkit telemetry build` | Write saved evidence reports as OpenTelemetry (OTLP JSON) files of events and feature-level metrics. Sends nothing; a Collector you run reads the files. See [telemetry export](docs/TELEMETRY_EXPORT.md) |
| `govkit verdict` | For a harness driving an autonomous agent: decide whether a run may open a PR. Exits `0` FIXED / `1` REJECTED / `2` REFUSED / `3` BLOCKED — a refusal is a success, not a failure. |
| `govkit stack` | `stack list` shows bundled tech-stack overlays; `stack apply <id>` swaps the stack on an existing install. |
| `govkit pack` | `pack list`, `preview`, `apply`, `verify`, and `check` compose explicit capabilities, install pinned resources/native skills, and run independent controls. |
| `govkit discover` | Inspect bounded repository evidence, pending decisions and profile/pack previews; compare an explicit reviewed baseline. See [brownfield discovery](docs/BROWNFIELD_DISCOVERY.md). |
| `govkit migrate` | Preview legacy-to-profile migration, explicitly apply a reviewed digest, or reverse unchanged owned additions. See [safe legacy migration](docs/LEGACY_MIGRATION.md). |
| `govkit maintain` | Assess releases, resources, repository fit and CI independently; preview a recommendation and verify subsequent repairs. Inventory and explicit metadata refresh remain available. See [maintenance assessment](docs/MAINTENANCE_ASSESSMENT.md). |
| `govkit posture export` | Project a saved maintenance assessment into privacy-filtered human/JSON reports; explicitly publish a new local artifact. See [posture reporting](docs/POSTURE_REPORTING.md). |
| `govkit posture change` | Project saved change results into privacy-filtered workflow/control/evaluation reports. See [change posture](docs/CHANGE_POSTURE.md). |
| `govkit posture aggregate` | Summarize an explicit cohort of saved exports with missing coverage and freshness denominators. See [offline aggregation](docs/POSTURE_AGGREGATION.md) and the separate [voluntary team pilot](docs/ADOPTION_PILOT.md). |
| `govkit pipeline catalog` | Inspect shared logical gate contracts and composition pins without generating workflows or claiming CI execution. See [gate catalogs](docs/GATE_CATALOG.md). |
| `govkit pipeline evidence/assess/upgrade-preview` | Compare explicit provider/runtime exports, assess canonical maintenance and preview selected integration upgrades. Publication and approved metadata refresh are opt-in. See [provider evidence](docs/PROVIDER_EVIDENCE.md). |
| `govkit pipeline preview/check/generate` | Review, inspect or explicitly materialize protected reusable GitHub/Azure entry points with exact runtime/profile/pack pins. See [pipeline generation](docs/PIPELINE_GENERATION.md). |
| `govkit conform` | Collect local/JSON check results with required-control, execution and evidence states. See [check reports](docs/CONFORMANCE.md) for scope, explicit pack execution and limitations. |
| `govkit extension` | `extension list` shows bundled extension packs; `extension add <id> --target <path>` copies one into your project's `extensions/<id>/`. |
| `govkit upgrade` | Refresh the files govkit owns (contracts, CI gates, templates) to a new version without touching the files you own. |
| `govkit list` | List available agents and starter templates. |
| `govkit --version` | Print the installed version — the same one recorded in `.govkit/marker.json` and compared by `upgrade`. |

> `govkit doctor` and `govkit validate` cover different surfaces: **doctor** checks whether the installed governance still *fits the repo*; **validate** checks whether your *features* meet the governed contract. Both are designed to run in CI.

---

## Maturity Levels

govkit supports three operating levels in an additive ladder. Each level commits the team to a different **way of working**, not just a different artifact count. The boundary between L3 and L4 sits at the most meaningful place: whether the team adopts a `features/` directory model and per-feature spec contracts.

| Level | Name | What it ships | What the team commits to |
|-------|------|---------------|--------------------------|
| **Level 3** | Governed AI Delivery (Foundations) | Agent rules, architecture contracts under `docs/*/architecture/`, `/govkit-adr-author` skill, lean CI gate (commit-format + import-linter + sonar/snyk). **No `features/` directory, no per-feature artifacts.** | "Our AI agents follow our architecture contracts." Lowest-friction entry; no project-structure change required. |
| **Level 4** | Spec-Driven Add-On | Adds the five common `features/<name>/` artifacts (`acceptance.feature`, `nfrs.md`, `eval_criteria.yaml`, `plan.md`, `architecture_preflight.md`); UI features add `design.md` as a sixth. Also adds feature-coupled skills, test-first + spec-compliance rules, governance CI jobs, and per-feature evaluation prediction. | "We adopt spec-first, test-first feature delivery on top of L3." `govkit init` becomes meaningful here. |
| **Level 5** | GenAI Operations | LLM-specific NFRs, evaluation and safety gates, extension-aware coding-agent rules, and optional implementation-profile CI templates. Add `llm-application` for provider-neutral gateway, evaluation, observability, and model-guardrail contracts; add `skill-oriented-agent-architecture` for agent runtime and skills. | "Our model-backed features are governed (routing, evaluation, telemetry, safety)." Builds on L4. |

**Start at Level 3 (default)** if you want governed AI agents without restructuring your codebase. **Move to Level 4** when your team is ready to commit to spec-first feature delivery. **Move to Level 5** when shipping LLM-powered features that need governed model routing, evaluation, and safety.

The ladder is **additive**: L4 ⊃ L3, L5 ⊃ L4. Files installed at lower levels are not replaced by higher levels (with one exception: the govkit governance file — `.claude/rules/govkit/governance.md`, `.github/instructions/govkit/governance.instructions.md`, or the managed block in Codex's `AGENTS.md` — is re-issued at each level so the agent sees the right operating mode).

### Level 3 — Governed AI Delivery (Foundations)

Your AI agent operates aligned to your architecture contracts:

- Reads `docs/<area>/architecture/` (ARCH_CONTRACT, BOUNDARIES, TESTING, SECURITY_AUTH_PATTERNS, etc.) on every turn
- Path-scoped rules trigger when editing files in each layer (api/, services/, ports/, adapters/, security/)
- ADRs required for any standard extension, override, or boundary change — scaffolded with `/govkit-adr-author`
- Test-first is recommended (the binding rule lives at L4)
- CI quality-gate enforces commit-format, import-linter (architecture boundaries), SonarQube, Snyk
- **No `features/` directory is created.** `govkit init` errors at L3 with a pointer to `--level 4`.
- `govkit validate` is a no-op (returns 0 with informational message).

### Level 4 — Spec-Driven Add-On

Everything in Level 3, plus:

Every feature lives under `features/<name>/` with five required artifacts:

- Defined with **Gherkin acceptance criteria** tagged to NFR categories
- Constrained with **fully populated NFRs** (no TBD entries permitted)
- Governed by **evaluation criteria** validated against a JSON Schema
- Planned through **Architecture Preflight + Spec Planning + Implementation Plan** skills
- Bounded by **hexagonal architecture contracts** with FIRST + 7 Virtues prediction (average ≥ 4.0)
- Enforced by **governance CI jobs** (artifact existence, eval-criteria schema, prediction thresholds, contract compatibility)

### Level 5 — GenAI Operations

Everything in Level 4, plus:

- Install the provider-neutral LLM application contracts:

  ```bash
  govkit extension add llm-application --target .
  ```

- Route model calls through an application-owned port with logical model identities, bounded resilience, data policy, and budgets
- Apply privacy-aware model telemetry with immutable model, prompt, policy, and configuration provenance
- Define versioned model-quality, adversarial, retrieval, tool-use, and operational evaluation criteria and blocking evidence
- Apply risk-based input, context, output, and tool-call controls without treating model output as authority
- Select concrete gateway, telemetry, evaluation, and guardrail products in `TECH_STACK.md` or an ADR; bundled product guides and CI gates are optional implementation profiles
- Install `skill-oriented-agent-architecture` as a separate extension when the feature uses agents, skills, delegation, or governed agent runtime state

The AI agent operates inside a governed system. Architecture, evaluation, and feature artifacts are the source of truth — not the agent.

### Migrating from v0.6.x

The L3 / L4 maturity-model meaning changed in v0.7.0. If your `.govkit` marker says `level: "3"` (the v0.6 simpler 3-artifact model), run:

```bash
govkit upgrade --migrate-levels --target .
```

You'll be prompted to choose: migrate your existing 3-artifact features to the new L4 (with stub generation for the two new artifacts), or adopt new-L3 (no `features/`). See [CHANGELOG.md](CHANGELOG.md) for the full migration guide.

---

## The feature lifecycle

Once govkit is installed and calibrated, here is how you interact with the agent to deliver a feature. This lifecycle applies to **every feature**, regardless of project type. The commands below use Claude Code; see [Agent command equivalents](#agent-command-equivalents) for Copilot and Codex.

### Step 1: Create a feature folder

```bash
govkit init my_feature --target .
```

Or specify the starter type explicitly:

```bash
govkit init my_feature --starter backend --target .
```

The command auto-detects your maturity level from `.govkit`. **`govkit init` requires Level 4 or higher** — Level 3 (Foundations) ships agent rules and architecture contracts only and has no `features/` directory model. Running `govkit init` at L3 errors with a pointer to `govkit apply --level 4`. At L4 backend/data starters have the five common artifacts and UI starters add `design.md`; at L5 applicable starters add `agent_topology.md` for multi-agent features.

For Level 4 projects, each starter's `eval_criteria.yaml` includes mode selection instructions at the top. Set the `mode` field to match your feature type: `llm` (LLM generation/retrieval), `deterministic` (pure logic), or `none` (configuration artifacts). If the mode is `deterministic` or `none`, delete the `llm_evaluation` section.

### Step 2: Write your acceptance criteria

Edit `features/my_feature/acceptance.feature` with your Gherkin scenarios:

- Write happy path and failure/edge case scenarios
- Tag NFR scenarios with `@nfr-performance`, `@nfr-security`, etc.
- Tag E2E scenarios with `@e2e` (UI projects)
- Add `@contract` scenarios if the feature produces shared artifacts

### Step 3: Complete your NFRs

Edit `features/my_feature/nfrs.md` — replace every TBD entry with concrete requirements. The agent will refuse to proceed if any TBD entries remain.

### Step 4: Run architecture preflight

Ask the agent to validate your feature against the architecture contracts with `/govkit-architecture-preflight my_feature`. The agent produces `architecture_preflight.md` covering boundary analysis, security impact, evaluation impact, and whether an ADR is needed. If an ADR is required, create it next with `/govkit-adr-author my_feature`.

### Step 5: Generate the plan

Ask the agent to create the implementation plan with `/govkit-spec-planning my_feature`. The agent generates `plan.md` and `eval_criteria.yaml`. The plan includes:

- Increments with deliverables and tests
- An **Evaluation Compliance Summary** predicting FIRST and 7 Virtue scores
- Each increment sized as a single committable unit (~300 lines)

**The agent will not proceed if predicted averages are below 4.0.**

### Step 6: Review the implementation plan

Ask the agent to break the plan into a detailed task checklist with `/govkit-implementation-plan my_feature`. Review and approve before implementation begins.

### Step 7: Implement incrementally

Work through the plan one increment at a time. For each increment:

1. The agent writes production code respecting architecture boundaries
2. The agent writes tests (unit, integration, contract as needed)
3. You review and commit: `feat(my_feature): increment 1 — <name>`
4. Move to the next increment

**Do not skip increments or combine multiple increments into one commit.**

### Step 8: Push and merge

Open a PR — or ask the agent to author and open it with `/govkit-pr-author`,
which writes a PR body carrying the lane, the governing artifacts, and the
evidence of what was actually run. CI gates automatically run:

- Schema validation of `eval_criteria.yaml`
- FIRST and 7 Virtue prediction completeness
- Unit, component, and E2E tests
- Architecture boundary enforcement
- Security scan and quality gates
- Accessibility checks (UI projects)

All gates must pass before merge.

### Agent command equivalents

The lifecycle is identical across agents; only the invocation syntax differs.

| Step | Claude Code | Copilot | Codex |
|---|---|---|---|
| Architecture preflight | `/govkit-architecture-preflight my_feature` | `/govkit-architecture-preflight` | `$govkit-architecture-preflight my_feature` |
| Author ADR | `/govkit-adr-author my_feature` | `/govkit-adr-author` | `$govkit-adr-author my_feature` |
| Spec planning | `/govkit-spec-planning my_feature` | `/govkit-spec-planning` | `$govkit-spec-planning my_feature` |
| Implementation plan | `/govkit-implementation-plan my_feature` | `/govkit-implementation-plan` | `$govkit-implementation-plan my_feature` |
| Author and open the PR | `/govkit-pr-author` | `/govkit-pr-author` | `$govkit-pr-author` |

Copilot infers the feature from context rather than taking it as an argument; Codex invokes skills with a `$` prefix.

---

## The defect lifecycle

Not every change is a feature. A bug fix that **restores behavior something
already established** carries one record instead of five artifacts.

The distinction is not size — it is whether the behavior was already specified.
A three-line change that introduces a capability is a feature; a hundred-line
change that makes the code finally do what the contract always said is a defect.

### Step 1: Confirm it qualifies

All four must hold. If any fails, use the feature lifecycle above instead — and,
where the contract requires one, an ADR.

| # | Condition | How it is checked |
|---|---|---|
| 1 | Restores behavior an existing requirement, contract, ADR, or spec established | You declare it; `govkit validate` requires the cited source to resolve |
| 2 | Includes a reproduction or regression test | `validate` requires the test path to resolve; CI requires the diff to carry one |
| 3 | Introduces no new intended behavior | You declare it |
| 4 | Does not change architecture, security/auth, data handling, public contracts, NFRs, or cross-service ownership | Declared per area, and contradicted from the changed paths where govkit owns the namespace |

### Step 2: Write the failing test

Reproduce the defect first. A fix whose test never failed has not been shown to
fix anything.

### Step 3: Scaffold the record

```bash
govkit fix init task-filter-reset --target .
```

Then complete `fixes/task-filter-reset/fix.yaml`. Ask the agent for help with
`/govkit-fix-record`.

### Step 4: Fix, validate, and open the PR

```bash
govkit validate --target .
```

**Be clear about what this buys.** Conditions 1 and 3 are declarations the
tooling cannot verify — `validate` checks that your cited source resolves, not
that it says what you claim. The record makes those claims explicit and narrow
so a reviewer can check them in seconds. That is a real gain over five documents
of prose, and it is not the same thing as proof.

### Closing the code-only gap

`govkit validate` iterates artifacts that already exist, so a PR that changes
source and creates none passes it untouched. `ci/*/fix-lane-gate.yml` is the
only gate that can see that, because it is the only one with the diff. It is
**inactive until you set `SOURCE_PATHS`** in the workflow, so a fresh install
stays green — see [ci/README.md](ci/README.md).

---

## Driving an autonomous agent against a governed repo

An agent cannot tell you whether its own run succeeded, and neither can its exit
code: a headless `claude -p` returns success whether it fixed the defect,
correctly refused it, or stopped at a gate only a human can clear. `govkit
verdict` derives the answer from the working tree, the diff and the gates —
the same move `govkit evidence` makes for quality.

```bash
govkit verdict --target . --source-roots "src/" --test-command "pytest -q"
```

| Exit | Verdict | What the harness does |
|---|---|---|
| `0` | **FIXED** | commit and open the PR |
| `1` | **REJECTED** | no PR, and no blind retry — a human reads the report |
| `2` | **REFUSED** | the agent declined and left no trace. **A success** — no PR, no retry |
| `3` | **BLOCKED** | stopped at a human gate (an ADR, an ambiguous root cause). Escalate |

Two of the gates exist because real runs failed them. **`red-before-green`**
reverts the source, keeps the new tests, and requires a failure — every agent
run asserts a red-green cycle in its summary, and this is what checks it.
**`citation-predates-fix`** rejects a run that edited the source it cites as
`expectation.source`: recovering a deleted contract and citing it manufactures
the run's own eligibility, and passes every other gate.

**Treat REFUSED as success.** Coding a refusal as failure is what invites a
retry loop, and a retry loop against a gate the agent cannot honestly clear is
the pressure that produces self-certification.

## ADR approval is derived, not typed

The governance rules gate implementation on an ADR being `Accepted`. That was a
word someone typed into a markdown file, and nothing read it.

`Accepted` is now a **derived state**: true because an approver named in
`governance/approval_policy.yaml` submitted an approving review of the commit
carrying the decision. Three things make that real:

- **The policy** — `governance/approval_policy.yaml` names which platform
  logins hold the Approver role. `AUTHORITY_AND_APPROVAL_CONTRACT.md` is
  explicit that *a reviewer does not gain approval authority*, so a review only
  becomes an approval once a policy says that identity may give one. Ships with
  a `YOUR_APPROVER_LOGIN` sentinel; edit it before the gate can pass.
- **The gate** — `ci/*/adr-approval-gate.yml` checks every ADR changed in a PR
  that claims `Accepted`, and **fails closed** if the policy names no approver.
- **The author** — the `adr-author` skill writes `Proposed` and stops. Without
  that, the record still says whatever the agent typed and the gate is cleanup
  after the fact.

`govkit validate` covers what the working tree can see: that the policy is
well-formed and resolvable, and which ADRs claim `Accepted` with no approval
record. It warns rather than fails — an ADR merged before you adopted this keeps
its status, and no upgrade turns it into a merge blocker retroactively.

**govkit verifies; the platform enforces.** Make `adr-approval-check` a required
status check and add a CODEOWNERS entry for `docs/*/architecture/ADR/`, or the
proof is advisory. Setup and the honest limits are in
[ci/README.md](ci/README.md).

---

## Project Type Details

The 8-step lifecycle above applies to all project types. Key differences by type:

### Backend API

**Architecture:** Hexagonal Architecture — ports and adapters. API routes are the inbound adapter layer. See `docs/backend/architecture/API_CONVENTIONS.md`.

**Layer rules** (load automatically when editing files):
- `api.md` for `**/api/**`
- `services.md` for `**/services/**`
- `ports.md` for `**/ports/**`
- `adapters.md` for `**/adapters/**`
- `security.md` for `**/security/**` and `**/auth/**`

**CI gates:** `ci/github/quality-gate.yml`, `ci/github/eval-gate.yml` (or `ci/azure/` for Azure DevOps)

### CLI

**Architecture:** Hexagonal Architecture — CLI commands are the inbound adapter layer (same position as API routes). See `docs/backend/architecture/CLI_CONVENTIONS.md`.

**Layer rules** (load automatically):
- `cli.md` for `**/cli/**` and `**/commands/**`
- `services.md`, `ports.md`, `adapters.md`, `security.md` as above

**CI gates:** Same backend gates — `ci/github/quality-gate.yml`, `ci/github/eval-gate.yml`

### React UI

**Architecture:** MVVM with vertical slice feature structure. Layer order is API → ViewModel → View. See `docs/ui/architecture/MVVM_CONTRACT.md`.

**Layer rules** (load automatically):
- `components.md` for View layer
- `viewmodel.md` for hooks and store
- `api.md` for API client functions
- `accessibility.md` for accessibility concerns

**Visual direction:** Tailwind maps semantic tokens from `docs/ui/design/BRAND.md`. See `docs/ui/architecture/react/STYLING.md`. Feature `design.md` + advisory `design/references/` work the same as for Next.js below.

**Implementation order:** API functions → React Query hooks → Zustand stores → Components → E2E tests

**CI gates:** `ci/github/ui-quality-gate.yml`, `ci/github/ui-eval-gate.yml`

### Angular UI

**Architecture:** MVVM with vertical slice feature structure. Standalone components with `OnPush`. See `docs/ui/architecture/MVVM_CONTRACT.md`.

**Layer rules:** Same as React, with Angular-specific content.

**Visual direction:** Component-scoped styles consume semantic tokens from `docs/ui/design/BRAND.md`; no Tailwind mandate. See `docs/ui/architecture/angular/STYLING.md`.

**Implementation order:** API functions → TanStack Query inject functions → Signal stores → Standalone components → E2E tests

**CI gates:** `ci/github/ui-quality-gate.yml`, `ci/github/ui-eval-gate.yml`

### Next.js UI

**Architecture:** Server-first, API-first layered App Router architecture.
Server Components are the default. Feature slices separate
`application/`, `api/`, `components/`, and `types/`; `src/app/` composes them.
See `docs/ui/architecture/nextjs/`.

**Data and business boundary:** The UI consumes backend-owned APIs. Direct SQL,
database drivers/clients, ORMs, migrations, schemas, and connection strings are
forbidden. Thin BFF code is limited to session handling, token protection,
protocol adaptation, and limited aggregation; it contains no business rules.
This rule cannot be waived by ADR.

**Visual direction:** Tailwind CSS v4 maps semantic tokens from
`docs/ui/design/BRAND.md`. Each L4+ feature includes `design.md` and an
advisory `design/references/` folder for screenshots, sketches, mockups, and
interactive prototypes (for example an AI-generated HTML prototype —
reference-only; prototype code is never imported into `src/`). `govkit
doctor` (D020) warns when the folder and `design.md` drift apart.

**Implementation order:** contracts/types → backend API adapter → application
use case/view model → Server Component composition → minimal Client Components
→ Playwright.

**CI gates:** `ci/github/ui-nextjs-quality-gate.yml` and
`ci/github/ui-nextjs-eval-gate.yml` (plus an L3 gate and Azure equivalents). Visual
regression is opt-in.

### Data

**Architecture:** governed data delivery — Staging → Intermediate → Marts for dbt projects, or Bronze → Silver → Gold / curated Delta layers for Databricks lakehouse projects. Staging/Bronze cleans source data, Intermediate/Silver holds joins and business logic, and Marts/Gold are the downstream contracts. See `docs/data/architecture/BOUNDARIES.md` plus the selected stack overlay's layering guidance.

The following layer rules apply to dbt-style repos (`python-dbt`). For Databricks lakehouse repos, follow the `databricks-lakehouse` overlay's `MODEL_LAYERING.md` (Bronze/Silver/Gold) and adjust rule globs if your repo uses `src/bronze|silver|gold`.

**Layer rules** (load automatically):
- `staging.md` for `**/models/staging/**`
- `intermediate.md` for `**/models/intermediate/**`
- `marts.md` for `**/models/marts/**`
- `data-quality.md` for `**/tests/**` (dbt schema + singular tests)
- `pii.md` for `**/models/**`, `**/macros/**`, `**/seeds/**` (PII tagging + masking)

**Stack overlays:**
- `python-dbt` (dbt-core + Snowflake / BigQuery / Redshift / Postgres adapter, SQLfluff, dbt schema tests, optional `dbt-expectations` for L4).
- `databricks-lakehouse` (Unity Catalog, Delta tables, Databricks Asset Bundles, Jobs, Lakeflow Pipelines, PySpark, SQL, notebooks, and optional Databricks bundle validation).

If both `dbt_project.yml` and `databricks.yml` are present, GovKit treats the repo as `python-dbt` by default because dbt is the project shape. Pass `--stack databricks-lakehouse` when the repo should use the native Databricks overlay instead.

**Databricks skills integration:** GovKit governs repo delivery: contracts, acceptance criteria, architecture boundaries, PII handling, lineage expectations, CI gates, ADRs, and human approvals remain the source of truth. Databricks skills provide platform-specific assistant guidance for workspace, CLI, bundle, Unity Catalog, Jobs, Lakeflow, serving, vector search, and notebook workflows. For Databricks-native repos, install those optional skills with:

```bash
databricks aitools install
```

**Worked starter:** `govkit init <feature> --starter data` scaffolds a `customer_dim_freshness` feature with `@nfr-freshness / @nfr-quality / @nfr-pii / @nfr-lineage / @nfr-reliability / @nfr-cost` Gherkin scenarios.

**CI gates:** data installs include the common repo-scope governance gate. Stack-specific execution gates (source freshness, dbt test, SQLfluff, Databricks workspace validation) remain conservative and opt-in until configured by the team.

**Maturity levels:** data projects support Level 3 and Level 4. Level 5 is GenAI Operations for LLM application delivery and does not apply to dbt/data project installs.

**Agent support:** claude-code, copilot, and codex.

---

## Monorepo (Fullstack) Pattern

Each `govkit apply` configures **one project shape**. There is no `--type fullstack`. A repo that holds both a backend and a UI gets **two independent installs, one per app subdirectory**, and nothing at the repo root.

The example below is a Python FastAPI backend with a Next.js frontend. Swap the type, stack, agent or CI provider for your own.

### Repo structure

```
my-repo/
├── apps/
│   ├── api/                      # FastAPI backend (type api, stack python-fastapi)
│   │   ├── .claude/              # rules + govkit-* skills
│   │   ├── .govkit/              # marker.json, skill_context.yaml
│   │   ├── GOVKIT_SETUP_REVIEW.md
│   │   ├── docs/backend/         # architecture contracts
│   │   ├── governance/           # approval_policy.yaml, backend/, schemas/
│   │   ├── features/             # backend feature packages
│   │   ├── ci/github/            # backend gates
│   │   └── <your FastAPI code>
│   └── web/                      # Next.js frontend (type ui-nextjs)
│       ├── .claude/
│       ├── .govkit/
│       ├── GOVKIT_SETUP_REVIEW.md
│       ├── docs/ui/
│       ├── governance/           # approval_policy.yaml, ui/, schemas/
│       ├── features/             # UI feature packages
│       ├── ci/github/            # Next-aware UI gates
│       └── src/
├── packages/                     # optional shared code, no install
└── .github/workflows/            # your workflows that run each app's gates
```

The directory names are yours to choose (`backend/` and `frontend/` work equally well); `--target` accepts any path. The tree shows a Claude Code install at level 4. Codex writes `AGENTS.md` and `.agents/` in place of `.claude/`, and Copilot writes `.github/`.

### Installation steps

1. **Install the CLI.**
   ```bash
   pip install govkit
   ```

2. **Apply once per app, from the repo root.** Level 4 is shown; use 3 for rules and contracts only, or 5 for the GenAI-ops contracts.
   ```bash
   govkit apply --agent claude-code --type api --level 4 --ci github \
                --stack python-fastapi --target apps/api
   govkit apply --agent claude-code --type ui-nextjs --level 4 --ci github \
                --target apps/web
   ```
   - Swap `--agent` for `codex` or `copilot`, and `--ci` for `azure`, as needed.
   - `python-fastapi` is the default stack for `api`, so `--stack` is optional but explicit.
   - Do not pass `--stack` to the Next.js install; UI types reject it.

3. **Calibrate both installs.** Run it with no `--target` from the repo root and it finds every `.govkit/` install in the tree.
   ```bash
   govkit calibrate
   ```
   This step matters: the installed docs are generic defaults that the agent treats as law. Start with the files each `GOVKIT_SETUP_REVIEW.md` lists (for the backend: `TECH_STACK.md`, `BOUNDARIES.md`, `TESTING.md`).

4. **Wire the CI gates.** Add one path-filtered workflow per app in `.github/workflows/`, each running the gates installed under `apps/<app>/ci/github/`. See [CI in a monorepo](docs/MONOREPO_PATTERN.md#ci-in-a-monorepo).

5. **Commit the baseline.**
   ```bash
   git add apps/api/{.govkit,.claude,docs,governance,ci} \
           apps/web/{.govkit,.claude,docs,governance,ci}
   git commit -m "chore: add govkit governance baseline"
   ```

6. **Start a feature in whichever app owns it.**
   ```bash
   govkit init my_feature --starter backend --target apps/api
   govkit init my_feature --target apps/web
   ```

7. **Check fit once code exists, and in CI.** Like `calibrate`, `doctor` with no `--target` processes every install in the tree.
   ```bash
   govkit doctor
   ```

### Things to know

- **Never run `govkit apply` at the repo root** alongside per-app installs; it creates top-level `features/`, `docs/` and `.claude/` that conflict with them.
- **Next.js must not talk to a database directly.** The `ui-nextjs` payload is API-first, and doctor check D016 fails on direct SQL/database dependencies; data access goes through the backend app.
- **Copilot needs one manual edit.** Its `applyTo:` globs are relative to the workspace root, so prefix them with `apps/api/` or `apps/web/` after applying. Claude Code (recursive `.claude/rules/` discovery) and Codex (`AGENTS.md` walk from leaf to root) need no change.
- **Features are per app.** A feature spanning both lives in the primary owner's `features/`, with the cross-app coordination noted in its `nfrs.md` "Repository Scope" section.
- **Upgrades are per app too:** `govkit upgrade --target apps/api`, then `--target apps/web`.

For the per-agent loader details, CI workflow examples, the Copilot `applyTo:` prefix tweak and the comparison with separate repositories, see [docs/MONOREPO_PATTERN.md](docs/MONOREPO_PATTERN.md).

If your backend and UI live in **separate repositories** instead of subdirectories of a monorepo, see [Multi-Repository Features](#multi-repository-features) below — different coordination problem.

---

## Switching Tech Stacks

GovKit ships **stack overlays** — small bundles of 6 stack-specific architecture docs plus metadata. Pick one at install time with `--stack`, or swap later with `govkit stack apply`. Stack overlays apply to backend types (`api`, `cli`) and the `data` type; standalone UI types reject `--stack` and `govkit stack apply`. The 6 docs vary per shape:

- **Backend stacks** (`python-fastapi`, `dotnet-aspnet`, `java-spring-boot`, `nodejs-fastify`, `go-gin`): `TECH_STACK.md`, `API_CONVENTIONS.md`, `TESTING.md`, `LAYER_IMPLEMENTATION.md`, `SECURITY_AUTH_PATTERNS.md`, `OBSERVABILITY_PORT_CONTRACT.md`.
- **Data stacks** (`python-dbt`, `databricks-lakehouse`): `TECH_STACK.md`, `TESTING.md`, `MODEL_LAYERING.md`, `PII_HANDLING.md`, `LINEAGE_OBSERVABILITY.md`, plus stack-specific query or pipeline contracts.

### See what's available

```bash
govkit stack list
```

Lists every bundled overlay (id, display name, summary) along with the apply commands.

### Pick a stack at install time

```bash
govkit apply --agent claude-code --target . --level 4 --type api --ci github \
             --stack dotnet-aspnet
```

If you omit `--stack`, govkit detects your stack from the repo and falls back to the type default (`python-fastapi` for `api` / `cli`, `python-dbt` for `data`), recording the choice as an assumption in `.govkit/marker.json` so `govkit doctor` can warn if it doesn't fit your repo.

### Swap stacks on an existing install

```bash
govkit stack apply java-spring-boot --target .
```

Re-applies the new overlay on top of the existing install. Edit-protection respects user changes: any of the 6 stack docs you've modified are preserved unless you pass `--force` (your edits are detected by content — the `govkit:editable` header records a hash of the installed body; docs installed before the hash field fall back to file mtime vs. the marker's `applied_at`).

### Why only 6 files?

The agent rules and most architecture docs (DESIGN_PRINCIPLES, ARCH_CONTRACT, BOUNDARIES, GHERKIN_CONVENTIONS, ERROR_MAPPING, etc.) are language-agnostic and ship from the baseline. Only these 6 vary per stack:

| File | What it defines |
|---|---|
| `TECH_STACK.md` | Languages, versions, approved frameworks |
| `API_CONVENTIONS.md` | Route patterns and request/response idioms |
| `TESTING.md` | Test framework, mocking library, BDD tool |
| `LAYER_IMPLEMENTATION.md` | DI patterns, interface idioms, DTO style |
| `SECURITY_AUTH_PATTERNS.md` | Auth libraries, token handling, hashing |
| `OBSERVABILITY_PORT_CONTRACT.md` | Structured logging library, OTel SDK |

### Bundled stacks

| Id | Shape | Stack |
|---|---|---|
| `python-fastapi` | backend | Python 3.11+ / FastAPI / pytest (default for `api` / `cli`) |
| `dotnet-aspnet` | backend | C# 12 / .NET 8 / ASP.NET Core Minimal APIs / xUnit |
| `java-spring-boot` | backend | Java 21 / Spring Boot 3 / Spring Web MVC / JUnit 5 |
| `nodejs-fastify` | backend | Node.js 20 LTS / TypeScript 5 / Fastify 4 / Vitest |
| `go-gin` | backend | Go 1.22+ / Gin / standard library testing + testify |
| `python-dbt` | data | Python 3.11+ / dbt-core (staging → intermediate → marts) / Snowflake \| BigQuery \| Redshift \| Postgres adapter / SQLfluff / dbt schema tests (default for `data`) |
| `databricks-lakehouse` | data | Databricks Lakehouse / Unity Catalog / Delta tables / Asset Bundles / Jobs / Lakeflow Pipelines / PySpark / SQL |

After applying a stack, review the installed files and adapt anything specific to your repo (approved library versions, internal service names, etc.) — `govkit calibrate` walks you through this. `GOVKIT_SETUP_REVIEW.md` at the target root lists each stack doc with a one-line review prompt. Consider raising an ADR to document the stack decision.

See [`cli/stacks/README.md`](cli/stacks/README.md) for the complete guide, including how to add new stacks.

---

## Extensions

Govkit ships **optional extension packs** that layer additional architecture contracts on top of the core kit — currently `llm-application`, `skill-oriented-agent-architecture`, `vision-inference`, and the third-party `otter-skills`. Add one with `govkit extension add`, or drop the folder in by hand; either way the folder under `extensions/<id>/` in your project *is* the install.

### How to add an extension

The quickest path is the bundled-pack command:

```bash
govkit extension list                              # see what's bundled
govkit extension add llm-application --target .    # provider-neutral LLM contracts
govkit extension add vision-inference --target .   # copy it into extensions/vision-inference/
govkit extension add skill-oriented-agent-architecture --target .
govkit extension add otter-skills --target .       # third-party software-craft skills
```

`add` copies the pack into your project's `extensions/<id>/` and validates it in place. It **warns but proceeds** if the pack's `supported_levels` / `supported_project_types` don't match your `.govkit` marker, or if a core contract it `extends` isn't installed yet (e.g. a generative pack's L5 contracts in a non-L5 project). Pass `--force` to overwrite an existing folder.

**Or fetch a pack from any git repository** whose root carries a govkit `manifest.yaml`:

```bash
govkit extension add --from-git https://github.com/someone/their-pack --target .
govkit extension add --from-git https://github.com/someone/their-pack --ref <sha> --target .
```

This fetch requires the explicit `--from-git` opt-in; `apply` and bundled-pack installation stay offline. [Release metadata refresh](docs/MAINTENANCE_INVENTORY.md#explicit-metadata-refresh) is a separate, policy-approved data lookup that does not install code. Explicitly executed project/pack checks are unsandboxed and may also contact services. The resolved commit is recorded in the installed manifest's `origin.upstream_ref`, and the fetched copy under `extensions/<id>/` is what you commit — so your project holds the pin, teammates and CI never re-fetch, and pulling upstream updates later (`--from-git ... --force`) lands as an ordinary reviewable diff in your repo.

### Packs that carry agent skills

A pack may declare `skills` in its manifest — agent skill directories that `extension add` installs into the applied agent's skills dir (`.claude/skills/`, `.agents/skills/`, or `.github/skills/`, per your marker). The bundled `otter-skills` pack works this way: seven software-craft skills (unit testing, atomic commits, story splitting, naming, legacy-code safety, refactoring review) vendored from the open-source [tottinge/otter-skills](https://github.com/tottinge/otter-skills) repository at a pinned commit, installing as `otter-<skill>`. A skill directory that already exists is **skipped, never overwritten** — refresh to the bundled version with `--force`. The upstream Apache-2.0 LICENSE and NOTICE travel with the pack; see [extensions/otter-skills/README.md](extensions/otter-skills/README.md) for provenance.

**Or add one by hand** — the folder *is* the install, so you can vendor any extension, including ones not bundled with govkit:

1. **Create the folder** at your project root — a sibling of `docs/`, `governance/`, and `features/`:

   ```text
   <project>/
   ├── docs/
   ├── governance/
   ├── features/
   ├── extensions/
   │   └── <extension-id>/
   │       ├── manifest.yaml
   │       ├── README.md
   │       ├── docs/
   │       └── governance/
   └── .govkit
   ```

2. **Drop in the extension's files.** Copy or vendor the folder into `extensions/<id>/`; all manifest paths are relative to it.

3. **Re-run `govkit apply`** (or `govkit doctor`). It scans `extensions/*/manifest.yaml` and reports each extension it discovers.

4. **Validate it.** `govkit validate` and `govkit doctor` (checks D013/D014) verify the manifest and flag any undeclared overlap with core contracts (see below).

When `extensions/` is absent, govkit behaves exactly as it does without extensions — they are entirely optional.

See `extensions/llm-application/`, `extensions/skill-oriented-agent-architecture/`, and `extensions/vision-inference/` in this repository for complete reference examples. Install both `llm-application` and `skill-oriented-agent-architecture` for an agentic system that invokes language models.

### Authoring an extension

Each extension is self-describing: it declares its own `id`, `version`, `contract_sets`, `capabilities`, and agent guidance in its manifest. Govkit needs no per-extension code.

**Minimal manifest (`extensions/<id>/manifest.yaml`):**

```yaml
id: my-extension
name: My Extension
version: 0.1.0
extension_type: architecture
contract_sets:
  - id: my_contracts
    description: ...
    paths:
      - docs/backend/architecture/MY_CONTRACT.md
    capabilities:
      - my-capability
```

The extension `id` must match its folder name and the pattern `^[a-z0-9][a-z0-9-]*$`. Every path listed in `contract_sets[].paths` (and `templates[].path`) must exist as a file under the extension folder — `govkit validate` reports missing or out-of-bounds paths.

#### Resolving overlap with project contracts

When an extension contract covers the same topic as a core GovKit contract or a contract from another installed extension, the manifest declares the relationship explicitly via `relates_to`:

```yaml
contract_sets:
  - id: my_contracts
    paths: [docs/backend/architecture/AGENT_EVALUATION_CONTRACT.md]
    relates_to:
      extends:    [extensions/llm-application/docs/backend/architecture/LLM_EVALUATION_CONTRACT.md] # both apply; stricter rule wins
      supersedes: [] # this set replaces the listed contract in scope (requires ADR)
```

- `relates_to.extends` — the extension layers additional constraints on top of the referenced project contract. The agent reads both and applies whichever is stricter on any specific point.
- `relates_to.supersedes` — the extension replaces the referenced project contract for rules in its scope. Requires an ADR in the consuming project.

**Undeclared overlap is detected.** `govkit validate` and `govkit doctor` run a filename-token heuristic: if an extension contract shares a topic token with a core contract under `docs/backend/architecture/` and `relates_to` does not declare the relationship, the validator emits a WARN (or FAIL under `--strict`) asking the extension author to declare the intent. This prevents silent drift when extension authors and core authors update the same topic area independently.

**Agent reading order at preflight time.** The architecture-preflight skill reads core contracts first, then extension contracts; it prefers extensions only when `supersedes` is declared. If an applicable extension and a core contract conflict and `relates_to` does not declare the relationship, the agent halts and requests either a manifest update or an ADR rather than silently picking one.

---

## Multi-Repository Features

If your feature spans multiple repositories (e.g., Auth Service + Client SDK + API Gateway), see:

- [CROSS_REPO_FEATURES.md](docs/CROSS_REPO_FEATURES.md) — Complete guide to planning, implementing, and testing features across repos
- [REPO_SCOPE_ANALYSIS_GUIDANCE.md](docs/REPO_SCOPE_ANALYSIS_GUIDANCE.md) — How to declare repo ownership in your feature spec
- `features/example-jwt-unification/` — Worked example of a 3-repo JWT authentication feature

The key principle: **Every feature must declare which repositories own which parts.** This prevents agents from writing code in the wrong repo.

### Multi-Repo FAQ

**Q: My feature needs changes in Auth Service, API Gateway, and Frontend. Where do I document this?**
A: In the primary owner repo's `features/<feature>/nfrs.md`, add a "Repository Scope" section with a table listing each repo, owner team, modules, and contracts. See [CROSS_REPO_FEATURES.md#repository-ownership-table](docs/CROSS_REPO_FEATURES.md#repository-ownership-table).

**Q: Can we implement the feature in just one repo and copy code to the others later?**
A: No — this violates ownership and creates duplication. Each repo implements its own portion against the shared contract. See [CROSS_REPO_FEATURES.md#common-pitfalls](docs/CROSS_REPO_FEATURES.md#common-pitfalls).

**Q: Should we wait for Repo A to finish before Repo B starts?**
A: No. Each repo implements in parallel using mocks for external dependencies. Only the final integration tests (after all repos merge) verify cross-repo contracts. See [the implementation stage](docs/CROSS_REPO_FEATURES.md#2-implementation-stage-parallel).

**Q: How do we test a feature that depends on another repo's code?**
A: Each repo has unit tests (mocking externals) and contract tests (verifying its own implementation). After all repos merge to main, run integration tests to verify end-to-end behavior. See [CROSS_REPO_FEATURES.md#testing-strategy](docs/CROSS_REPO_FEATURES.md#testing-strategy).

**Q: What if the repos have deployment dependencies (one must be live before the other)?**
A: Document the order in your `nfrs.md` "Key Cross-Repo Contracts" section. Ideally, design contracts to be backward-compatible so deployment order is flexible. See [the integration stage](docs/CROSS_REPO_FEATURES.md#3-integration-stage-sequential).

---

## Keeping contracts up to date

When you upgrade govkit, run `govkit upgrade` to refresh the files that govkit owns — architecture contracts, CI gate pipelines, plan templates — without touching the files your team owns.

```bash
pip install --upgrade govkit
govkit upgrade --target .
```

govkit distinguishes these categories of files:

| Category | Examples | `apply` | `upgrade` |
|---|---|---|---|
| **govkit agent config** | `.claude/rules/govkit/`, `.github/instructions/govkit/`, `.claude/skills/govkit-*`, Codex's managed `AGENTS.md` block | Overwrite (govkit-owned namespace) | Overwrite / refresh |
| **Governed contracts** | `docs/backend/architecture/`, `governance/backend/templates/`, `ci/github/` | Write once (skip if present) | **Overwrite** |
| **Project artifacts** | `features/starter_*/`, your ADRs, filled-in feature files | Write once (skip if present) | Skip |
| **Your files** | your own `CLAUDE.md` / `.github/copilot-instructions.md`, your content around Codex's `AGENTS.md` block, your own `.claude/rules/*.md` or `.claude/skills/*` | Never written or touched | Never touched |

**govkit never overwrites files you authored.** Everything govkit installs lives in a namespace it owns — a `govkit/` subdirectory under the rules dir, a `govkit-` prefix on skills, or a fenced managed block inside Codex's `AGENTS.md`. So your own `CLAUDE.md`, a rule you named `.claude/rules/api.md`, or a skill you named `spec-planning` all coexist with govkit's copies untouched. When you upgrade an install created by an older govkit that *did* write a top-level `CLAUDE.md`, `upgrade` retires that orphan only when it can prove it was govkit's own (byte-identical to the shipped governance, or unmodified since the last apply); if you edited it, it is kept and you're told how to adopt the managed layout.

The inside of Codex's managed block is the one place that rule does not
reach — it is govkit's content, and every `apply` and `upgrade` rewrites it,
as the note fenced in the block says. That is what makes the rest of the
file safe to own. If you edit inside the block anyway, govkit now tells you
when it replaces your edit:

```
warning: replaced your edits inside the govkit block at AGENTS.md
— that block is managed by govkit; put your own instructions outside it
```

After upgrading, review the diff and commit:

```bash
git diff
git add -p
git commit -m "chore: upgrade govkit governance contracts to vX.Y.Z"
```

Use `--force` to re-apply even when the version is already current — useful for resetting a contract file to govkit defaults after an accidental edit:

```bash
govkit upgrade --target . --force
```

---

## Interpreting Validation Failures

When `govkit validate --target .` reports failures, here's what they mean and how to fix them:

| Failure | Meaning | Fix |
|---|---|---|
| `acceptance.feature not found` | Feature folder is missing its Gherkin spec | Copy from starter and write scenarios |
| `no Feature: keyword` or `no Scenario: keyword` | Gherkin file exists but is malformed | Add `Feature:` header and at least one `Scenario:` with Given/When/Then |
| `nfrs.md contains TBD entries` | NFR categories have placeholder values | Replace every TBD with a concrete, measurable requirement |
| `eval_criteria.yaml missing or invalid` | Eval config doesn't match the JSON Schema | Check `governance/*/schemas/eval_criteria.schema.json` for required fields |
| `plan.md missing evaluation_prediction` | Plan exists but has no prediction block | Add the `evaluation_prediction` YAML block (see worked examples) |
| `predicted FIRST average below 4.0` | Predicted test quality is below threshold | Revise the plan — improve test strategy or split complex increments |
| `predicted Virtue average below 4.0` | Predicted code quality is below threshold | Revise the plan — simplify design, reduce complexity, improve separation |
| `NFR tag coverage incomplete` | Some NFR categories lack corresponding Gherkin tags | Add `@nfr-<category>` tags to relevant scenarios in acceptance.feature |

### Checking one feature, and separating new failures from old ones

In a repository where older features fail checks that were added later,
`govkit validate --target .` exits non-zero on every run. Two options make the
exit status usable for the feature you are working on:

```bash
govkit validate --target . --feature my_feature                # only this feature
govkit validate --target . --print-known-failures > ../kf.json  # review, then save
govkit validate --target . --known-failures ../kf.json          # only new failures fail
```

A failure listed in the record is reported as `KNOWN`. One that is not listed
fails the run. A listed failure that now passes is reported as `RESOLVED`, and
fails the run with `--strict`. GovKit never writes or accepts the record. See
[feature-scoped validate and known failures](docs/KNOWN_FAILURES.md).

For governance that has drifted out of sync with your repo (rule globs matching nothing, CI/stack mismatches, stale baselines), run `govkit doctor` — it covers a different surface than `validate`.

---

## Troubleshooting & FAQ

**Q: `govkit: command not found` after installation**
A: Ensure your Python scripts directory is on your PATH. Try `python -m cli.govkit` as a fallback, or reinstall with `pip install --user govkit`.

**Q: `govkit apply` fails with "no agent found"**
A: Check that you're using a valid agent name (`claude-code`, `copilot`, or `codex`). Run `govkit list` to see available agents.

**Q: The agent ignores my architecture rules**
A: Verify the rules files were copied to the correct location (`.claude/rules/govkit/`, `.github/instructions/govkit/`, or the nested `AGENTS.md` managed blocks for Codex). Run `govkit doctor` — its D001 check flags any rule whose path globs resolve to zero files in your repo, which is the most common cause. (D001 scans the rules directory recursively, so it validates govkit's `govkit/` rules and any of your own.) Claude Code loads rules based on the file path you're editing; Codex walks the directory tree from repo root down to the current working directory and concatenates each `AGENTS.md` it finds.

**Q: How do I update to a newer version of govkit?**
A: Run `pip install --upgrade govkit`, then `govkit upgrade --target .` to refresh govkit-owned files without touching your customized contracts. See [Keeping contracts up to date](#keeping-contracts-up-to-date).

**Q: Can I use govkit on an existing project with existing code?**
A: Yes. `govkit apply` copies governance artifacts into your project without modifying existing code. Then run `govkit calibrate` to align `ARCH_CONTRACT.md` and the other contracts with your existing architecture rather than the defaults.

**Q: What if my architecture doesn't match the Hexagonal defaults?**
A: Customize the architecture docs after install (calibrate's "Architecture boundaries" step walks you through it). The agent follows whatever `BOUNDARIES.md` / `ARCH_CONTRACT.md` say — if your project uses clean or layered architecture, document it there. Consider creating an ADR explaining the architectural choice.

**Q: Can I use multiple agents in the same project?**
A: Yes. Run `govkit apply` once for each agent. They install to different paths (`.claude/`, `.github/`, and `AGENTS.md` + `.agents/` for Codex) and share the same `docs/`, `governance/`, and `features/` artifacts. All agents read the same architecture contracts.

**Q: How do I add a new NFR category?**
A: Add the category as a `## Heading` in your feature's `nfrs.md`, add corresponding `@nfr-<category>` tags to acceptance scenarios, and update `cli/validate.py`'s `category_to_tag` mapping if you want automated tag coverage validation.

**Q: The CI pipeline fails because SonarQube/Snyk isn't configured**
A: These tools are optional. If your team doesn't use them, remove or comment out those jobs from the CI pipeline files. See `ci/README.md` for details on required secrets.

**Q: What does "thresholds_met: false" mean in my plan?**
A: Your predicted FIRST or Virtue average is below 4.0, or a predicted accessibility violation count is above zero. Revise the plan — simplify the design, improve test strategy, or split large increments before proceeding.

---

## Architecture Reference

> The files linked below are installed into your project by `govkit apply`. Links point to their source in the govkit repository for reference.

### Backend (Core — Level 4)

- [ARCH_CONTRACT.md](extensions/architecture-contracts/docs/backend/architecture/ARCH_CONTRACT.md) — Hexagonal Architecture contract
- [BOUNDARIES.md](extensions/architecture-contracts/docs/backend/architecture/BOUNDARIES.md) — Layer dependency rules
- [API_CONVENTIONS.md](extensions/architecture-contracts/docs/backend/architecture/API_CONVENTIONS.md) — FastAPI conventions
- [CLI_CONVENTIONS.md](extensions/architecture-contracts/docs/backend/architecture/CLI_CONVENTIONS.md) — Click/Typer conventions
- [DESIGN_PRINCIPLES.md](extensions/architecture-contracts/docs/backend/architecture/DESIGN_PRINCIPLES.md) — SOLID, DRY, YAGNI, KISS
- [GHERKIN_CONVENTIONS.md](extensions/architecture-contracts/docs/backend/architecture/GHERKIN_CONVENTIONS.md) — NFR tags, coverage rules
- [GHERKIN_TAGS.md](extensions/architecture-contracts/docs/backend/architecture/GHERKIN_TAGS.md) — Standard tag reference
- [SECURITY_AUTH_PATTERNS.md](extensions/architecture-contracts/docs/backend/architecture/SECURITY_AUTH_PATTERNS.md)
- [TECH_STACK.md](extensions/architecture-contracts/docs/backend/architecture/TECH_STACK.md)
- [TESTING.md](extensions/architecture-contracts/docs/backend/architecture/TESTING.md)
- [ERROR_MAPPING.md](extensions/architecture-contracts/docs/backend/architecture/ERROR_MAPPING.md) — Domain exception to HTTP status mapping
- [OBSERVABILITY_PORT_CONTRACT.md](extensions/architecture-contracts/docs/backend/architecture/OBSERVABILITY_PORT_CONTRACT.md) — Observability port interface
- [CROSS_CUTTING_CONCERNS.md](extensions/architecture-contracts/docs/backend/architecture/CROSS_CUTTING_CONCERNS.md) — DTOs, validation, pagination, timestamps
- [ADR/TEMPLATE.md](extensions/architecture-contracts/docs/backend/architecture/ADR/TEMPLATE.md)

### LLM Application Extension (Optional — Level 5)

- [LLM_GATEWAY_CONTRACT.md](extensions/llm-application/docs/backend/architecture/LLM_GATEWAY_CONTRACT.md) — provider-neutral model port, logical routing, resilience, data policy, and budgets
- [LLM_OBSERVABILITY_CONTRACT.md](extensions/llm-application/docs/backend/architecture/LLM_OBSERVABILITY_CONTRACT.md) — privacy-aware model telemetry, correlation, usage, and immutable provenance
- [MODEL_GUARDRAILS_CONTRACT.md](extensions/llm-application/docs/backend/architecture/MODEL_GUARDRAILS_CONTRACT.md) — input, context, output, and tool-call controls with fail-closed behavior
- [LLM_EVALUATION_CONTRACT.md](extensions/llm-application/docs/backend/architecture/LLM_EVALUATION_CONTRACT.md) — versioned datasets, oracles, slices, thresholds, gates, and evidence

### Skill-Oriented Agent Architecture Extension (Optional — Level 5)

- [Extension README](extensions/skill-oriented-agent-architecture/README.md) — scope, installation, progressive contract loading, and LLM-extension relationship
- [SKILL_ORIENTED_AGENT_ARCHITECTURE.md](extensions/skill-oriented-agent-architecture/docs/backend/architecture/SKILL_ORIENTED_AGENT_ARCHITECTURE.md) — provider-neutral runtime ownership, responsibility boundaries, proposal/commit separation, and preflight decisions
- [SKILL_CONTRACT.md](extensions/skill-oriented-agent-architecture/docs/backend/architecture/SKILL_CONTRACT.md) — Agent Skills package profile, authority ceiling, and two-stage validation
- [EVALUATION_EVIDENCE_AND_COMPLETION_CONTRACT.md](extensions/skill-oriented-agent-architecture/docs/backend/architecture/EVALUATION_EVIDENCE_AND_COMPLETION_CONTRACT.md) — independent verification, durable evidence, and completion control

### Backend (Optional Product Implementation Guides — Level 5)

These guides map concrete products to the provider-neutral `llm-application` ports. They are examples, not architecture mandates.

- [litellm-setup.md](extensions/architecture-contracts/docs/backend/guides/litellm-setup.md) — LiteLLM proxy config, model aliases, fallback chains
- [openllmetry-setup.md](extensions/architecture-contracts/docs/backend/guides/openllmetry-setup.md) — Auto-instrumentation, export to Langfuse
- [langfuse-integration.md](extensions/architecture-contracts/docs/backend/guides/langfuse-integration.md) — Trace viewing, prompt management, dashboards
- [deepeval-usage.md](extensions/architecture-contracts/docs/backend/guides/deepeval-usage.md) — Writing DeepEval test cases, metrics, CI integration
- [promptfoo-usage.md](extensions/architecture-contracts/docs/backend/guides/promptfoo-usage.md) — Adversarial configs, red-team suites
- [nemo-guardrails-setup.md](extensions/architecture-contracts/docs/backend/guides/nemo-guardrails-setup.md) — Colang dialog definitions, rail configs
- [guardrails-ai-setup.md](extensions/architecture-contracts/docs/backend/guides/guardrails-ai-setup.md) — Guard definitions, validator config
- [ragas-evaluation.md](extensions/architecture-contracts/docs/backend/guides/ragas-evaluation.md) — RAG-specific metrics, dataset preparation

### UI (Shared)

- [MVVM_CONTRACT.md](extensions/architecture-contracts/docs/ui/architecture/MVVM_CONTRACT.md) — framework-agnostic MVVM contract
- [ADR/TEMPLATE.md](extensions/architecture-contracts/docs/ui/architecture/ADR/TEMPLATE.md)

### React UI

- [COMPONENT_CONVENTIONS.md](extensions/architecture-contracts/docs/ui/architecture/react/COMPONENT_CONVENTIONS.md)
- [STATE_MANAGEMENT.md](extensions/architecture-contracts/docs/ui/architecture/react/STATE_MANAGEMENT.md) — React Query + Zustand
- [STYLING.md](extensions/architecture-contracts/docs/ui/architecture/react/STYLING.md) — Tailwind mechanism for the `BRAND.md` semantic tokens
- [TESTING.md](extensions/architecture-contracts/docs/ui/architecture/react/TESTING.md) — test layers, API boundary, journeys, visual comparisons
- [TECH_STACK.md](extensions/architecture-contracts/docs/ui/architecture/react/TECH_STACK.md)

### Angular UI

- [COMPONENT_CONVENTIONS.md](extensions/architecture-contracts/docs/ui/architecture/angular/COMPONENT_CONVENTIONS.md)
- [STATE_MANAGEMENT.md](extensions/architecture-contracts/docs/ui/architecture/angular/STATE_MANAGEMENT.md) — TanStack Angular Query + Signals
- [STYLING.md](extensions/architecture-contracts/docs/ui/architecture/angular/STYLING.md) — component-scoped styles over `BRAND.md` semantic tokens
- [TESTING.md](extensions/architecture-contracts/docs/ui/architecture/angular/TESTING.md) — test layers, API boundary, journeys, visual comparisons
- [TECH_STACK.md](extensions/architecture-contracts/docs/ui/architecture/angular/TECH_STACK.md)

### Data (Core — Level 4)

- [ARCH_CONTRACT.md](extensions/architecture-contracts/docs/data/architecture/ARCH_CONTRACT.md) — dbt-layered architecture contract
- [BOUNDARIES.md](extensions/architecture-contracts/docs/data/architecture/BOUNDARIES.md) — Staging / Intermediate / Marts layer rules
- [DESIGN_PRINCIPLES.md](extensions/architecture-contracts/docs/data/architecture/DESIGN_PRINCIPLES.md) — Data engineering principles (idempotency, freshness, etc.)
- [PIPELINE_CONTRACT.md](extensions/architecture-contracts/docs/data/architecture/PIPELINE_CONTRACT.md) — Source freshness, run cadence, SLAs
- [DATA_QUALITY_CONTRACT.md](extensions/architecture-contracts/docs/data/architecture/DATA_QUALITY_CONTRACT.md) — Schema tests, distribution tests, severity policy
- [LINEAGE_CONTRACT.md](extensions/architecture-contracts/docs/data/architecture/LINEAGE_CONTRACT.md) — Column-lineage requirements (especially for PII)
- [PII_HANDLING_CONTRACT.md](extensions/architecture-contracts/docs/data/architecture/PII_HANDLING_CONTRACT.md) — PII tagging, masking macro contract
- [ENVIRONMENTS.md](extensions/architecture-contracts/docs/data/architecture/ENVIRONMENTS.md) — dev / ci / staging / prod separation + PII masking by env

### Data (Stack overlay — python-dbt)

- [TECH_STACK.md](cli/stacks/python-dbt/TECH_STACK.md) — dbt-core + warehouse adapter, SQLfluff, dbt-expectations
- [QUERY_CONVENTIONS.md](cli/stacks/python-dbt/QUERY_CONVENTIONS.md) — CTE skeleton, `stg_<source>__<table>` naming
- [TESTING.md](cli/stacks/python-dbt/TESTING.md) — dbt schema tests, custom singular tests, freshness
- [MODEL_LAYERING.md](cli/stacks/python-dbt/MODEL_LAYERING.md) — staging / intermediate / marts materialization defaults
- [PII_HANDLING.md](cli/stacks/python-dbt/PII_HANDLING.md) — `mask_pii()` macro pattern
- [LINEAGE_OBSERVABILITY.md](cli/stacks/python-dbt/LINEAGE_OBSERVABILITY.md) — Exposure docs, OpenLineage hooks

### Data (Stack overlay — databricks-lakehouse)

- [TECH_STACK.md](cli/stacks/databricks-lakehouse/TECH_STACK.md) — Databricks Lakehouse platform boundary and agent skills guidance
- [TESTING.md](cli/stacks/databricks-lakehouse/TESTING.md) — unit, static, bundle, and opt-in workspace validation
- [MODEL_LAYERING.md](cli/stacks/databricks-lakehouse/MODEL_LAYERING.md) — Bronze / Silver / Gold and curated Delta layering
- [PIPELINE_CONTRACT.md](cli/stacks/databricks-lakehouse/PIPELINE_CONTRACT.md) — Jobs, Lakeflow Pipelines, bundle resources, and environment targets
- [PII_HANDLING.md](cli/stacks/databricks-lakehouse/PII_HANDLING.md) — Unity Catalog tags, masking, secrets, and token handling
- [LINEAGE_OBSERVABILITY.md](cli/stacks/databricks-lakehouse/LINEAGE_OBSERVABILITY.md) — Unity Catalog lineage, run metadata, and observability expectations

---

## Evaluation Reference

### Standards (All Levels)

- [eval_criteria.md](extensions/architecture-contracts/docs/backend/evaluation/eval_criteria.md) — FIRST, 7 Code Virtues, LLM eval, scoring model
- [FIRST_SCORING_RUBRIC.md](extensions/architecture-contracts/docs/backend/evaluation/FIRST_SCORING_RUBRIC.md) — 1-5 scoring definitions per FIRST principle
- [VIRTUE_SCORING_RUBRIC.md](extensions/architecture-contracts/docs/backend/evaluation/VIRTUE_SCORING_RUBRIC.md) — 1-5 scoring definitions per virtue
- [EVAL_STACK.md](extensions/architecture-contracts/docs/backend/evaluation/EVAL_STACK.md) — bundled product implementation profile by environment; replace through `TECH_STACK.md` or an ADR

### Schemas

- [eval_criteria.schema.json](governance/backend/schemas/eval_criteria.schema.json) — Validates feature eval_criteria.yaml (includes L5 eval_class values)
- [evaluation_prediction.schema.json](governance/schemas/evaluation_prediction.schema.json) — Schema for plan.md prediction blocks (includes optional L5 llm_evaluation section)
- [guardrails_config.schema.json](governance/backend/schemas/guardrails_config.schema.json) — Validates guardrails configuration (L5)

### UI Evaluation

- [eval_criteria.md](extensions/architecture-contracts/docs/ui/evaluation/eval_criteria.md) — FIRST, accessibility, E2E coverage
- [FIRST_SCORING_RUBRIC.md](extensions/architecture-contracts/docs/ui/evaluation/FIRST_SCORING_RUBRIC.md) — UI-adapted FIRST scoring
- [VIRTUE_SCORING_RUBRIC.md](extensions/architecture-contracts/docs/ui/evaluation/VIRTUE_SCORING_RUBRIC.md) — UI-adapted virtue scoring
- [eval_criteria.schema.json](governance/ui/schemas/eval_criteria.schema.json)

### Evaluation by Level

| Level | What's Evaluated | Tools |
|-------|-----------------|-------|
| L3 | Architecture-boundary compliance + commit format + lint/security (codebase-wide; no per-feature artifacts) | `l3-quality-gate.yml` (import-linter + sonar/snyk + commit-format) |
| L4 | L3 + spec completeness, Gherkin structure, NFR coverage, FIRST + 7 Virtue scores, eval_criteria schema | `govkit validate` + `quality-gate.yml` + `eval-gate.yml` |
| L5 | L4 + declared model quality, adversarial, retrieval, guardrail, operational, and agent-topology evidence | `govkit validate` plus the configured evaluator/guardrail gates; bundled product-profile gates remain available |

---

## Getting Help

- **Issues and feature requests:** [github.com/Accelerated-Innovation/governed-ai-delivery/issues](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues)
- **Contributing:** See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, project structure, and contribution guidelines
- **Changelog:** See [CHANGELOG.md](CHANGELOG.md) for release history
- **CI Reference:** See [ci/README.md](ci/README.md) for what's enforced vs predicted in each CI gate

---

## License

Copyright 2026 Accelerated Innovation

Licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE) for details.

---

## Glossary

| Term | Definition |
|---|---|
| **Agent** | The AI coding tool (Claude Code, GitHub Copilot, or OpenAI Codex) that reads governance artifacts and generates code |
| **Rule** (Claude Code) | A path-scoped `.md` file in `.claude/rules/` that loads automatically when editing files matching its path |
| **Skill** (Claude Code) | A reusable prompt in `.claude/skills/` invoked via slash command (e.g., `/govkit-architecture-preflight`) |
| **Instruction** (Copilot) | A path-scoped `.md` file in `.github/instructions/` — Copilot equivalent of a rule |
| **Skill** (Copilot) | A reusable task in `.github/skills/` invoked via slash command — open agent skills standard |
| **AGENTS.md** (Codex) | A markdown instructions file read by Codex. A root `AGENTS.md` applies globally; nested `AGENTS.md` files at layer directories scope rules to that subtree via directory walk |
| **Skill** (Codex) | A `SKILL.md` under `.agents/skills/<name>/` invoked via `$skill-name` |
| **Marker** (`.govkit`) | The marker directory/file written by `govkit apply` recording agent, level, type, stack, CI, assumptions, and calibration decisions so later commands auto-detect your configuration |
| `govkit calibrate` | Guided 9-step review that aligns the installed generic defaults with your actual repo and records the decisions in the marker |
| `govkit doctor` | Read-only governance-fit validator (rule globs, CI/stack/language match, stale baselines, extension manifests); complements `govkit validate` |
| `govkit validate` | CLI command that checks all features for governance compliance (artifact completeness, thresholds) |
| **Port** | An interface defining a contract between layers (inbound ports for API entry, outbound ports for infrastructure) |
| **Adapter** | An implementation of a port that connects to infrastructure (database, external API, message queue) |
| **Domain** | Business logic that has no dependencies on frameworks or infrastructure |
| **FIRST** | Test quality framework — Fast, Isolated, Repeatable, Self-verifying, Timely (scored 1–5) |
| **7 Virtues** | Code quality framework — Working, Unique, Simple, Clear, Easy, Developed, Brief (scored 1–5) |
| **ADR** | Architecture Decision Record — documents and gates architectural changes |
| **NFR** | Non-Functional Requirement — performance, security, availability, etc. |
| **Evaluation Prediction** | Predicted FIRST and Virtue scores in `plan.md` — must average >= 4.0 before implementation |
| **Extension** | An optional, self-describing pack under `extensions/<id>/` that layers extra contracts/templates onto the core kit; install with `govkit extension add` or vendor the folder directly |
| `/govkit-architecture-preflight` | Agent skill that validates a feature against architecture contracts before planning (`$govkit-architecture-preflight` in Codex) |
| `/govkit-genai-preflight` | L5 agent skill that loads the `llm-application` manifest and validates provider-neutral gateway, observability, guardrail, and evaluation decisions (`$govkit-genai-preflight` in Codex) |
| `/govkit-eval-suite-planning` | L5 agent skill that plans versioned evaluation subjects, datasets, oracles, slices, thresholds, and evidence for configured evaluator adapters (`$govkit-eval-suite-planning` in Codex) |
| **LiteLLM** | Gateway option documented by the bundled implementation profile; not required by the `llm-application` contract |
| **OpenLLMetry** | Model instrumentation option documented by the bundled implementation profile |
| **Langfuse** | Telemetry and prompt-management option documented by the bundled implementation profile |
| **DeepEval** | Model-quality evaluator option documented by the bundled implementation profile |
| **Promptfoo** | Adversarial and regression evaluator option documented by the bundled implementation profile |
| **RAGAS** | Retrieval evaluator option documented by the bundled implementation profile |
| **NeMo Guardrails** | Behavioral-safety adapter option documented by the bundled implementation profile |
| **Guardrails AI** | Structured-output validator option documented by the bundled implementation profile |
