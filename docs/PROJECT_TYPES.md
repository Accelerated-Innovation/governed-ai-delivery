# Project types and stacks

For a profile, set `repository.project_type` and, when known, `repository.stack`. See [how the architecture pack selects documents](CAPABILITY_PACKS.md#the-architecture-contracts-pack) and the [available stacks](LEGACY_INSTALLATION.md#bundled-stacks).

The following examples describe [legacy bundle](LEGACY_INSTALLATION.md) rules, CI gates and the [eight-step feature lifecycle](DELIVERY_WORKFLOWS.md). Installing packs alone does not generate these CI workflows.

## Project Type Details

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
