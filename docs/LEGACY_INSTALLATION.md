# Level-based installation and upgrades

Use this reference to maintain a level-based installation. For a new project, see [guided setup](GUIDED_SETUP.md) or [manual setup](CAPABILITY_ONBOARDING.md). For an existing marker, see [migration and rollback](LEGACY_MIGRATION.md).

## Legacy bundle setup in 4 steps

This section describes the existing level-based installer. Choose it when you
intend to install that consumer bundle; it is separate from the capability-based
onboarding linked above. Its generic contracts need calibration before they govern a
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

You're ready to build. See [The feature lifecycle](DELIVERY_WORKFLOWS.md#the-feature-lifecycle) for how you drive the agent through a feature, and run [`govkit doctor`](COMMANDS.md) once you have source code (and in CI) to catch governance that has drifted out of sync with your repo.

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

Fullstack-in-one-repo is supported via the [monorepo pattern](MONOREPO_PATTERN.md) — one `govkit apply` per subdirectory. There is no `--type fullstack`.

</details>

### What gets installed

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

Backend installs ship no UI artifacts; UI installs ship no backend artifacts. The CI dispatch is type-aware: backend types get backend gates, React/Angular get their existing UI gates, and Next.js gets dedicated Next-aware gates. For fullstack monorepos, run one `govkit apply` per app subdirectory — see the [monorepo pattern](MONOREPO_PATTERN.md).

> **Starter templates and worked examples** are bundled inside the govkit package, not copied into your project by `govkit apply`. Use `govkit init <feature-name>` to scaffold a new feature from the appropriate starter, or run `govkit list` to see what is available.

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

You'll be prompted to choose: migrate your existing 3-artifact features to the new L4 (with stub generation for the two new artifacts), or adopt new-L3 (no `features/`). See [CHANGELOG.md](../CHANGELOG.md) for the full migration guide.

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

See [`cli/stacks/README.md`](../cli/stacks/README.md) for the complete guide, including how to add new stacks.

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
