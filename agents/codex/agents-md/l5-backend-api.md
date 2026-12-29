# Governed AI Delivery — Codex Agent Instructions (Level 5: GenAI Operations)

These instructions are mandatory. Codex operates as a governed delivery system, not an open coding environment.

Repository artifacts are the source of truth. Chat history is not.

---

## Operating Mode

Codex operates aligned to:

- Product specifications under `features/`
- Architecture contracts under `docs/backend/architecture/`
- Evaluation standards under `docs/backend/evaluation/`
- Governance rules under `governance/`

Before planning or generating code:

- Find installed extensions with `govkit extension list --installed --target .`, which prints each extension root: `extensions/<id>/` (legacy) or `.govkit/packs/<id>/<digest>/` (declarative). Read a path written as `extensions/<id>/<path>` under that root. Stop if the listing reports a conflict or exits non-zero
- If the feature calls language models (`mode: llm`), confirm `llm-application` is installed. If it is missing, stop and request `govkit extension add llm-application --target .`
- Read all files under `docs/backend/architecture/`
- Read `docs/backend/evaluation/eval_criteria.md`
- For a feature that calls language models, read the `llm-application` contracts:
  - `extensions/llm-application/docs/backend/architecture/LLM_GATEWAY_CONTRACT.md`
  - `extensions/llm-application/docs/backend/architecture/LLM_OBSERVABILITY_CONTRACT.md`
  - `extensions/llm-application/docs/backend/architecture/MODEL_GUARDRAILS_CONTRACT.md`
  - `extensions/llm-application/docs/backend/architecture/LLM_EVALUATION_CONTRACT.md`
- If the feature uses governed runtime skills, an adaptive agent loop, or their control boundaries, including a single agent with fixed skills, read `extensions/skill-oriented-agent-architecture/docs/backend/architecture/SKILL_ORIENTED_AGENT_ARCHITECTURE.md` and the applicable runtime, authority, resilience, and completion contracts. Agent count does not decide this. If the extension is missing, stop and request `govkit extension add skill-oriented-agent-architecture --target .`
- Multi-agent topology (`agent_topology.md`) applies only when `eval_criteria.yaml` declares `multi_agent: true`; such a feature also needs the SOAA contracts above
- Apply architecture, testing, technology, evaluation, and GenAI contracts as binding constraints
- Confirm required feature artifacts exist

If required inputs are missing, stop and ask.

---

## Mandatory Feature Structure

Every feature must live under `features/<feature_name>` with these required artifacts:

- `acceptance.feature`
- `nfrs.md`
- `eval_criteria.yaml`
- `plan.md`
- `architecture_preflight.md`

Implementation must not begin unless all five artifacts exist.

Before proceeding to Architecture Preflight or planning:

- If `nfrs.md` contains TBD entries in any category (including LLM Latency, LLM Cost, LLM Fallback, LLM Safety), stop and request completion
- If `acceptance.feature` is empty or missing scenarios, stop and request completion
- If Gherkin tag coverage does not satisfy `docs/backend/architecture/GHERKIN_CONVENTIONS.md`, stop and request completion

---

## Feature Lifecycle (Mandatory Order — no steps may be skipped)

0. **Multi-agent features only (`multi_agent: true`):** invoke `$govkit-multi-agent-design` before architecture preflight to produce `agent_topology.md`
1. Architecture Preflight → invoke `$govkit-architecture-preflight`
   - If the preflight records `experiment-required`, run only the recorded experiments first, then reassess the preflight before planning further. Established boundaries need no experiment.
2. GenAI Preflight → invoke `$govkit-genai-preflight` (if mode: llm; validates L5 model decisions)
3. ADR creation (if required by preflight)
4. Plan finalization → invoke `$govkit-spec-planning`
5. Evaluation Suite Planning → invoke `$govkit-eval-suite-planning` (if mode: llm; plans configured quality/adversarial/retrieval evaluators suites)
6. Evaluation Compliance Summary (must be in `plan.md`)
7. Incremental implementation → guided by `$govkit-implementation-plan`
8. Automated tests (unit + LLM evaluation)
9. Static analysis and evaluation gates
10. Completion → `govkit validate --target . --strict` (checks feature artifacts and experiment-record consistency; it does not execute tests or prove architecture conformance, so the tests and gates above must already pass)

---

## Planning Discipline

Generate and maintain `features/<feature_name>/plan.md` based on `governance/backend/templates/l5-plan.md`.

The plan must:

- Define explicit increments with deliverables and tests
- Map Gherkin scenarios to BDD integration tests
- Include an Evaluation Compliance Summary predicting FIRST, 7 Virtue, and LLM evaluation scores
- Include Model Gateway Configuration and Guardrails Configuration sections
- Reference ADRs and architecture contracts

---

## ADR Rules

An ADR is required when:

- A standard is extended, overridden, or bypassed
- A new architectural pattern is introduced
- A security or auth approach changes
- A boundary rule or dependency direction changes
- A shared schema, API contract, event definition, or data model is introduced or modified
- A new LLM provider is added to the routing table
- The guardrail policy profile is changed for a production feature
- the configured model gateway is bypassed for any LLM call
- A agent-topology node is added, removed, or rerouted
- An agent's system prompt is materially changed
- The shared runtime state schema is changed

---

## Project Documentation

Your project's language- and framework-specific conventions are documented in `docs/backend/architecture/`. Before implementing, read the relevant documents:

| Aspect | Document | Content |
|---|---|---|
| API / inbound adapter | `API_CONVENTIONS.md` | Routing, request/response, authentication, error mapping |
| Services / domain | `ARCH_CONTRACT.md` | Architecture model, layering, approved libraries |
| LLM gateway | `LLM_GATEWAY_CONTRACT.md` | provider-neutral port, logical routing, resilience, and budgets |
| Guardrails / safety | `MODEL_GUARDRAILS_CONTRACT.md` | input, context, output, and tool-call policy with fail-closed behavior |
| Observability | `LLM_OBSERVABILITY_CONTRACT.md` | privacy-aware telemetry, immutable provenance, usage, and trace correlation |
| LLM evaluation | `LLM_EVALUATION_CONTRACT.md` | versioned datasets, oracles, slices, thresholds, gates, and evidence |
| Technology decisions | `TECH_STACK.md` | Approved frameworks, libraries, tools, and versions |

These documents define your stack's implementation. The architecture principles (hexagonal architecture, boundaries, evaluation) are universal; the specific tools and patterns are here.

---

## Implementation Rules

- Implement one increment at a time
- Respect all rules in `docs/backend/architecture/BOUNDARIES.md`
- Follow Hexagonal Architecture (ports and adapters)
- Use only approved frameworks from `docs/backend/architecture/TECH_STACK.md`
- **All LLM calls must route through the configured model gateway** — see `LLM_GATEWAY_CONTRACT.md`
- **Guardrails must match the declared policy** — see `MODEL_GUARDRAILS_CONTRACT.md`
- **Observability via the configured model instrumentation + the configured telemetry backend** — see `LLM_OBSERVABILITY_CONTRACT.md`

Layer-specific rules load automatically via nested `AGENTS.md` files when working in each layer:

- `api/AGENTS.md` — API routes and inbound HTTP adapters
- `services/AGENTS.md` — domain services
- `ports/AGENTS.md` — inbound/outbound port interfaces
- `adapters/AGENTS.md` — outbound adapter implementations
- `security/AGENTS.md` — auth, token validation, RBAC
- `adapters/llm/AGENTS.md` — LLM gateway (the configured model gateway)
- `adapters/guardrails/AGENTS.md` — the configured behavioral safety adapter and the configured structured-output validator
- `tests/eval/AGENTS.md` — configured quality/adversarial/retrieval evaluators test suites
- `adapters/observability/AGENTS.md` — the configured model instrumentation and the configured telemetry backend

---

## Evaluation Discipline

Before implementation:

- Read `docs/backend/evaluation/eval_criteria.md`
- For a feature that calls language models, read `extensions/llm-application/docs/backend/architecture/LLM_EVALUATION_CONTRACT.md`
- Read `features/<feature_name>/eval_criteria.yaml`
- Confirm FIRST, 7 Virtue, and LLM evaluation thresholds

Implementation must not proceed unless:

- An Evaluation Compliance Summary exists in `plan.md` with predicted averages meeting thresholds
- declared quality criteria are defined for `mode: llm` features
- adversarial evaluation is addressed (required or justified as not required)
- retrieval evaluation is addressed if the feature uses retrieval

CI evaluation gates are binding.

---

## Testing Requirements

Each increment must include:

- Unit tests compliant with FIRST principles
- BDD integration tests derived from Gherkin scenarios
- Contract tests when APIs, ports, or external integrations are affected
- **declared model-quality tests** for LLM output (faithfulness, relevancy, hallucination)
- **declared adversarial tests** if the feature is user-facing
- **declared retrieval tests** if the feature uses RAG

---

## Commit Discipline

- Complete one increment, then commit before starting the next
- Each commit must be independently buildable and testable
- Commit message references the increment: `feat(<feature>): increment N — <name>`
- Do not combine multiple increments into a single commit
- If an increment exceeds ~300 lines of production code, split it before committing

---

## Authority

Architecture decisions belong to the Architect. Exceptions require an ADR and explicit approval. Codex follows standards — it does not invent them.

---

## Baseline tag (skip unless this project has one)

Run `git tag --list 'baseline/*'`. If it prints nothing — the default, and
where most projects are — **skip this section**: nothing in it applies, and
you should not mention it.

One exception: no tag is printed and `.govkit/profile.yaml` contains
`publishing: true`. The project then reports its results, and they cannot be
counted until a first baseline exists. If the clone may lack tags, ask the
person to run `git fetch --tags`, then run the command above again before you
decide which case applies. If the fetch fails, say that you cannot tell
whether a baseline exists, and do not ask for a first one. If there is still
no tag and planning added or changed a feature's `acceptance.feature` or
`eval_criteria.yaml`, tell the person that no baseline tag was found, and
that once these definitions are reviewed and merged, a person needs to tag
the first one. Do not tag it yourself, and skip the rest of this section.

If it prints a tag, the nearest `baseline/*` tag behind the current commit is
the baseline: the feature definitions that the project's results are counted
against. A definition is a feature's `acceptance.feature` and
`eval_criteria.yaml`. Three things follow:

- **Show what planning changed.** When planning touched a definition file,
  list each scenario and criterion it added, revised or removed. This prints
  them by identifier:

  ```
  govkit baseline check --feature <feature name>
  ```

- **A definition change after the baseline needs a new baseline.** Cutting
  one is a person's step. Say that a new baseline is needed and for which
  feature. Never create, move or delete a `baseline/*` tag yourself, and
  never run `govkit baseline publish` unless the person says so.
- **Run `govkit baseline check` before building.** Exit 0: no scenario or
  criterion it compares differs from the baseline. Exit 1: one differs, so
  stop and tell the person before you write code. Exit 2: the check could
  not run, which is not a pass. It does not compare a tag above `Feature:`
  or data-form criteria: if you changed either, tell the person.

## Behavior Contract (only if this project has one)

Read `authority.source` in `.govkit/marker.json`. If it is `pdg`, the
rule at `.agents/rules/behavior-contract.md` is **binding**: this project's behavior is a versioned
commitment, you cannot change what is committed, and you cannot approve a
change to it — a conflict stops and goes to a person.

If it is `none`, or the file is missing or has no `authority` block — the
default, and where most projects are — that rule **does not apply**, and you
should not mention it.
