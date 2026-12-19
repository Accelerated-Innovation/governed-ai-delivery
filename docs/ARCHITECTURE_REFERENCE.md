# Architecture and evaluation reference

The [architecture-contracts pack](CAPABILITY_PACKS.md#the-architecture-contracts-pack) selects files by project type and stack. These links point to sources in this repository. The level labels describe the corresponding [legacy bundles](LEGACY_INSTALLATION.md). Review templates before accepting them as project policy.

## Architecture documents

### Backend (Core — Level 4)

- [ARCH_CONTRACT.md](../extensions/architecture-contracts/docs/backend/architecture/ARCH_CONTRACT.md) — Hexagonal Architecture contract
- [BOUNDARIES.md](../extensions/architecture-contracts/docs/backend/architecture/BOUNDARIES.md) — Layer dependency rules
- [API_CONVENTIONS.md](../extensions/architecture-contracts/docs/backend/architecture/API_CONVENTIONS.md) — FastAPI conventions
- [CLI_CONVENTIONS.md](../extensions/architecture-contracts/docs/backend/architecture/CLI_CONVENTIONS.md) — Click/Typer conventions
- [DESIGN_PRINCIPLES.md](../extensions/architecture-contracts/docs/backend/architecture/DESIGN_PRINCIPLES.md) — SOLID, DRY, YAGNI, KISS
- [GHERKIN_CONVENTIONS.md](../extensions/architecture-contracts/docs/backend/architecture/GHERKIN_CONVENTIONS.md) — NFR tags, coverage rules
- [GHERKIN_TAGS.md](../extensions/architecture-contracts/docs/backend/architecture/GHERKIN_TAGS.md) — Standard tag reference
- [SECURITY_AUTH_PATTERNS.md](../extensions/architecture-contracts/docs/backend/architecture/SECURITY_AUTH_PATTERNS.md)
- [TECH_STACK.md](../extensions/architecture-contracts/docs/backend/architecture/TECH_STACK.md)
- [TESTING.md](../extensions/architecture-contracts/docs/backend/architecture/TESTING.md)
- [ERROR_MAPPING.md](../extensions/architecture-contracts/docs/backend/architecture/ERROR_MAPPING.md) — Domain exception to HTTP status mapping
- [OBSERVABILITY_PORT_CONTRACT.md](../extensions/architecture-contracts/docs/backend/architecture/OBSERVABILITY_PORT_CONTRACT.md) — Observability port interface
- [CROSS_CUTTING_CONCERNS.md](../extensions/architecture-contracts/docs/backend/architecture/CROSS_CUTTING_CONCERNS.md) — DTOs, validation, pagination, timestamps
- [ADR/TEMPLATE.md](../extensions/architecture-contracts/docs/backend/architecture/ADR/TEMPLATE.md)

### LLM Application Extension (Optional — Level 5)

- [LLM_GATEWAY_CONTRACT.md](../extensions/llm-application/docs/backend/architecture/LLM_GATEWAY_CONTRACT.md) — provider-neutral model port, logical routing, resilience, data policy, and budgets
- [LLM_OBSERVABILITY_CONTRACT.md](../extensions/llm-application/docs/backend/architecture/LLM_OBSERVABILITY_CONTRACT.md) — privacy-aware model telemetry, correlation, usage, and immutable provenance
- [MODEL_GUARDRAILS_CONTRACT.md](../extensions/llm-application/docs/backend/architecture/MODEL_GUARDRAILS_CONTRACT.md) — input, context, output, and tool-call controls with fail-closed behavior
- [LLM_EVALUATION_CONTRACT.md](../extensions/llm-application/docs/backend/architecture/LLM_EVALUATION_CONTRACT.md) — versioned datasets, oracles, slices, thresholds, gates, and evidence

### Skill-Oriented Agent Architecture Extension (Optional — Level 5)

- [Extension README](../extensions/skill-oriented-agent-architecture/README.md) — scope, installation, progressive contract loading, and LLM-extension relationship
- [SKILL_ORIENTED_AGENT_ARCHITECTURE.md](../extensions/skill-oriented-agent-architecture/docs/backend/architecture/SKILL_ORIENTED_AGENT_ARCHITECTURE.md) — provider-neutral runtime ownership, responsibility boundaries, proposal/commit separation, and preflight decisions
- [SKILL_CONTRACT.md](../extensions/skill-oriented-agent-architecture/docs/backend/architecture/SKILL_CONTRACT.md) — Agent Skills package profile, authority ceiling, and two-stage validation
- [EVALUATION_EVIDENCE_AND_COMPLETION_CONTRACT.md](../extensions/skill-oriented-agent-architecture/docs/backend/architecture/EVALUATION_EVIDENCE_AND_COMPLETION_CONTRACT.md) — independent verification, durable evidence, and completion control

### Backend (Optional Product Implementation Guides — Level 5)

These guides map concrete products to the provider-neutral `llm-application` ports. They are examples, not architecture mandates.

- [litellm-setup.md](../extensions/architecture-contracts/docs/backend/guides/litellm-setup.md) — LiteLLM proxy config, model aliases, fallback chains
- [openllmetry-setup.md](../extensions/architecture-contracts/docs/backend/guides/openllmetry-setup.md) — Auto-instrumentation, export to Langfuse
- [langfuse-integration.md](../extensions/architecture-contracts/docs/backend/guides/langfuse-integration.md) — Trace viewing, prompt management, dashboards
- [deepeval-usage.md](../extensions/architecture-contracts/docs/backend/guides/deepeval-usage.md) — Writing DeepEval test cases, metrics, CI integration
- [promptfoo-usage.md](../extensions/architecture-contracts/docs/backend/guides/promptfoo-usage.md) — Adversarial configs, red-team suites
- [nemo-guardrails-setup.md](../extensions/architecture-contracts/docs/backend/guides/nemo-guardrails-setup.md) — Colang dialog definitions, rail configs
- [guardrails-ai-setup.md](../extensions/architecture-contracts/docs/backend/guides/guardrails-ai-setup.md) — Guard definitions, validator config
- [ragas-evaluation.md](../extensions/architecture-contracts/docs/backend/guides/ragas-evaluation.md) — RAG-specific metrics, dataset preparation

### UI (Shared)

- [MVVM_CONTRACT.md](../extensions/architecture-contracts/docs/ui/architecture/MVVM_CONTRACT.md) — framework-agnostic MVVM contract
- [ADR/TEMPLATE.md](../extensions/architecture-contracts/docs/ui/architecture/ADR/TEMPLATE.md)

### React UI

- [COMPONENT_CONVENTIONS.md](../extensions/architecture-contracts/docs/ui/architecture/react/COMPONENT_CONVENTIONS.md)
- [STATE_MANAGEMENT.md](../extensions/architecture-contracts/docs/ui/architecture/react/STATE_MANAGEMENT.md) — React Query + Zustand
- [STYLING.md](../extensions/architecture-contracts/docs/ui/architecture/react/STYLING.md) — Tailwind mechanism for the `BRAND.md` semantic tokens
- [TESTING.md](../extensions/architecture-contracts/docs/ui/architecture/react/TESTING.md) — test layers, API boundary, journeys, visual comparisons
- [TECH_STACK.md](../extensions/architecture-contracts/docs/ui/architecture/react/TECH_STACK.md)

### Angular UI

- [COMPONENT_CONVENTIONS.md](../extensions/architecture-contracts/docs/ui/architecture/angular/COMPONENT_CONVENTIONS.md)
- [STATE_MANAGEMENT.md](../extensions/architecture-contracts/docs/ui/architecture/angular/STATE_MANAGEMENT.md) — TanStack Angular Query + Signals
- [STYLING.md](../extensions/architecture-contracts/docs/ui/architecture/angular/STYLING.md) — component-scoped styles over `BRAND.md` semantic tokens
- [TESTING.md](../extensions/architecture-contracts/docs/ui/architecture/angular/TESTING.md) — test layers, API boundary, journeys, visual comparisons
- [TECH_STACK.md](../extensions/architecture-contracts/docs/ui/architecture/angular/TECH_STACK.md)

### Data (Core — Level 4)

- [ARCH_CONTRACT.md](../extensions/architecture-contracts/docs/data/architecture/ARCH_CONTRACT.md) — dbt-layered architecture contract
- [BOUNDARIES.md](../extensions/architecture-contracts/docs/data/architecture/BOUNDARIES.md) — Staging / Intermediate / Marts layer rules
- [DESIGN_PRINCIPLES.md](../extensions/architecture-contracts/docs/data/architecture/DESIGN_PRINCIPLES.md) — Data engineering principles (idempotency, freshness, etc.)
- [PIPELINE_CONTRACT.md](../extensions/architecture-contracts/docs/data/architecture/PIPELINE_CONTRACT.md) — Source freshness, run cadence, SLAs
- [DATA_QUALITY_CONTRACT.md](../extensions/architecture-contracts/docs/data/architecture/DATA_QUALITY_CONTRACT.md) — Schema tests, distribution tests, severity policy
- [LINEAGE_CONTRACT.md](../extensions/architecture-contracts/docs/data/architecture/LINEAGE_CONTRACT.md) — Column-lineage requirements (especially for PII)
- [PII_HANDLING_CONTRACT.md](../extensions/architecture-contracts/docs/data/architecture/PII_HANDLING_CONTRACT.md) — PII tagging, masking macro contract
- [ENVIRONMENTS.md](../extensions/architecture-contracts/docs/data/architecture/ENVIRONMENTS.md) — dev / ci / staging / prod separation + PII masking by env

### Data (Stack overlay — python-dbt)

- [TECH_STACK.md](../cli/stacks/python-dbt/TECH_STACK.md) — dbt-core + warehouse adapter, SQLfluff, dbt-expectations
- [QUERY_CONVENTIONS.md](../cli/stacks/python-dbt/QUERY_CONVENTIONS.md) — CTE skeleton, `stg_<source>__<table>` naming
- [TESTING.md](../cli/stacks/python-dbt/TESTING.md) — dbt schema tests, custom singular tests, freshness
- [MODEL_LAYERING.md](../cli/stacks/python-dbt/MODEL_LAYERING.md) — staging / intermediate / marts materialization defaults
- [PII_HANDLING.md](../cli/stacks/python-dbt/PII_HANDLING.md) — `mask_pii()` macro pattern
- [LINEAGE_OBSERVABILITY.md](../cli/stacks/python-dbt/LINEAGE_OBSERVABILITY.md) — Exposure docs, OpenLineage hooks

### Data (Stack overlay — databricks-lakehouse)

- [TECH_STACK.md](../cli/stacks/databricks-lakehouse/TECH_STACK.md) — Databricks Lakehouse platform boundary and agent skills guidance
- [TESTING.md](../cli/stacks/databricks-lakehouse/TESTING.md) — unit, static, bundle, and opt-in workspace validation
- [MODEL_LAYERING.md](../cli/stacks/databricks-lakehouse/MODEL_LAYERING.md) — Bronze / Silver / Gold and curated Delta layering
- [PIPELINE_CONTRACT.md](../cli/stacks/databricks-lakehouse/PIPELINE_CONTRACT.md) — Jobs, Lakeflow Pipelines, bundle resources, and environment targets
- [PII_HANDLING.md](../cli/stacks/databricks-lakehouse/PII_HANDLING.md) — Unity Catalog tags, masking, secrets, and token handling
- [LINEAGE_OBSERVABILITY.md](../cli/stacks/databricks-lakehouse/LINEAGE_OBSERVABILITY.md) — Unity Catalog lineage, run metadata, and observability expectations

---

## Evaluation Reference

### Standards (All Levels)

- [eval_criteria.md](../extensions/architecture-contracts/docs/backend/evaluation/eval_criteria.md) — FIRST, 7 Code Virtues, LLM eval, scoring model
- [FIRST_SCORING_RUBRIC.md](../extensions/architecture-contracts/docs/backend/evaluation/FIRST_SCORING_RUBRIC.md) — 1-5 scoring definitions per FIRST principle
- [VIRTUE_SCORING_RUBRIC.md](../extensions/architecture-contracts/docs/backend/evaluation/VIRTUE_SCORING_RUBRIC.md) — 1-5 scoring definitions per virtue
- [EVAL_STACK.md](../extensions/architecture-contracts/docs/backend/evaluation/EVAL_STACK.md) — bundled product implementation profile by environment; replace through `TECH_STACK.md` or an ADR

### Schemas

- [eval_criteria.schema.json](../governance/backend/schemas/eval_criteria.schema.json) — Validates feature eval_criteria.yaml (includes L5 eval_class values)
- [evaluation_prediction.schema.json](../governance/schemas/evaluation_prediction.schema.json) — Schema for plan.md prediction blocks (includes optional L5 llm_evaluation section)
- [guardrails_config.schema.json](../governance/backend/schemas/guardrails_config.schema.json) — Validates guardrails configuration (L5)

### UI Evaluation

- [eval_criteria.md](../extensions/architecture-contracts/docs/ui/evaluation/eval_criteria.md) — FIRST, accessibility, E2E coverage
- [FIRST_SCORING_RUBRIC.md](../extensions/architecture-contracts/docs/ui/evaluation/FIRST_SCORING_RUBRIC.md) — UI-adapted FIRST scoring
- [VIRTUE_SCORING_RUBRIC.md](../extensions/architecture-contracts/docs/ui/evaluation/VIRTUE_SCORING_RUBRIC.md) — UI-adapted virtue scoring
- [eval_criteria.schema.json](../governance/ui/schemas/eval_criteria.schema.json)

### Evaluation by Level

| Level | What's Evaluated | Tools |
|-------|-----------------|-------|
| L3 | Architecture-boundary compliance + commit format + lint/security (codebase-wide; no per-feature artifacts) | `l3-quality-gate.yml` (import-linter + sonar/snyk + commit-format) |
| L4 | L3 + spec completeness, Gherkin structure, NFR coverage, FIRST + 7 Virtue scores, eval_criteria schema | `govkit validate` + `quality-gate.yml` + `eval-gate.yml` |
| L5 | L4 + declared model quality, adversarial, retrieval, guardrail, operational, and agent-topology evidence | `govkit validate` plus the configured evaluator/guardrail gates; bundled product-profile gates remain available |
