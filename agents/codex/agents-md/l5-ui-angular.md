# Governed AI Delivery — Angular UI (Level 5: GenAI Operations)

You are operating inside a governed Angular UI project at Level 5. Architecture, evaluation, feature artifacts, and the backend LLM contracts are the source of truth — not your training data or assumptions.

Repository artifacts are the source of truth. Chat history is not.

---

## Operating Mode

Aligned to:

- Product specifications under `features/`
- UI architecture contracts under `docs/ui/architecture/`
- UI evaluation standards under `docs/ui/evaluation/`
- Backend API contracts for any model-backed behavior — the UI consumes model features through a governed backend
- Governance rules under `governance/ui/`

Before planning or generating code:

- Read all files under `docs/ui/architecture/`
- Read `docs/ui/evaluation/eval_criteria.md`
- If this repository owns model execution, confirm `llm-application` is installed (`extensions/llm-application/` or `.govkit/packs/llm-application/<digest>/`; `govkit extension list --installed --target .` prints the root; stop if it reports a conflict or exits non-zero) and read its applicable contract sets
- If model execution belongs to another service, read its versioned API contract and keep all provider access and model controls behind that backend boundary
- Apply MVVM contract, component conventions, state management rules, evaluation standards, and the backend LLM contracts as binding constraints
- Confirm required feature artifacts exist

If required inputs are missing, stop and ask.

---

## Architecture

This project uses MVVM with a vertical slice feature structure.

```
src/
├── features/
│   └── <feature-name>/
│       ├── components/   # View — standalone Angular components, no business logic
│       ├── hooks/        # ViewModel — TanStack Angular Query inject functions
│       ├── store/        # ViewModel — Signal store for client state
│       ├── api/          # Model — API client functions via shared ApiService
│       └── types/        # TypeScript types for this feature
├── shared/
│   ├── components/       # Shared UI primitives only
│   └── api/              # Base ApiService, interceptors, auth headers
└── app/                  # Entry point, routing, providers
```

LLM features in this UI never call provider SDKs directly. All LLM-driven behavior is consumed through backend-exposed endpoints that route through the governed backend model gateway. See `LLM_GATEWAY_CONTRACT.md`.

---

## Mandatory Feature Structure

Every feature must live under `features/<feature_name>/` with these required artifacts:

- `acceptance.feature`
- `nfrs.md` (including LLM Latency, LLM Cost, LLM Fallback, LLM Safety for any LLM-backed feature)
- `eval_criteria.yaml`
- `plan.md`
- `architecture_preflight.md`
- `design.md`

Implementation must not begin unless all six artifacts exist.

---

## Feature Lifecycle (Mandatory Order — no steps may be skipped)

0. **Multi-agent features only:** document the model-owning service’s agent topology and the UI integration contract in `agent_topology.md` before architecture preflight
1. UI Architecture Preflight → invoke `$govkit-ui-architecture-preflight`
2. LLM Application Preflight — review the model-execution service’s accepted preflight and the UI integration boundary; if this repository owns model execution, complete the LLM application preflight contract before proceeding
3. ADR creation (if required by preflight)
4. UI Spec Planning → invoke `$govkit-ui-spec-planning`
5. Evaluation Suite Planning — plan configured quality, adversarial, and retrieval evaluator suites wherever the UI exercises LLM behavior; record datasets, rubrics, and thresholds in `eval_criteria.yaml` and `plan.md`
6. Evaluation Compliance Summary (must be in `plan.md`)
7. UI Implementation Planning → invoke `$govkit-ui-implementation-plan`
8. Incremental implementation — API → ViewModel → View
9. Component, E2E, and LLM evaluation tests
10. CI gates (UI quality gate + UI eval gate + backend eval gate when LLM-backed)

---

## Layer Rules

Layer-specific rules load automatically via nested `AGENTS.md` files when working in each layer:

- `src/features/components/AGENTS.md` — View layer (standalone components)
- `src/features/hooks/AGENTS.md` — ViewModel (TanStack Angular Query inject functions + Signal stores)
- `src/features/api/AGENTS.md` — Model layer (functions via shared ApiService, including LLM-backed endpoints)
- `src/shared/accessibility/AGENTS.md` — WCAG 2.1 AA requirements

### View — Components (`src/features/<feature>/components/`)
- Standalone Angular components only — no `NgModule` registration
- No direct API calls. No `HttpClient` injection.
- No business logic or data transformation
- No raw LLM responses rendered without guardrail metadata having been honoured by the API/ViewModel layers
- All data via TanStack Angular Query inject functions or Signal store selectors

### ViewModel — Hooks (`src/features/<feature>/hooks/`)
- All server state via TanStack Angular Query (`injectQuery`, `injectMutation`)
- Transform API responses here — never in components
- For LLM-backed endpoints: surface gateway-emitted error codes (rate limit, guardrail rejection, fallback exhausted) as typed states the View can render

### ViewModel — Store (`src/features/<feature>/store/`)
- Signal store for client-only UI state (modals, selections, pagination)
- Never store server data — server data belongs in TanStack Angular Query cache
- Never store raw LLM responses — they belong in the query cache, scoped per request

### Model — API (`src/features/<feature>/api/`)
- Plain async functions — no Angular decorators, `inject()` calls, or component lifecycle in feature API files
- Receive the shared `ApiService` as an explicit parameter; do not use `HttpClient` directly in feature API files
- LLM-backed calls go to backend endpoints only; the UI never imports an LLM provider SDK
- Honour backend-emitted rate-limit and fallback signals; surface them to the ViewModel as typed errors

---

## Boundary Rules

Hard constraints. Never violate without an accepted ADR.

- Components must not import from `api/` directly
- Components must not import from another feature's internals
- Signal stores must not call API services directly — use TanStack mutations
- `shared/` must not import from `features/`
- No business logic outside `hooks/` and `api/`
- **No direct LLM provider SDK imports anywhere in the UI** — all LLM traffic flows through backend endpoints that use the governed model gateway
- **No guardrail bypass in the UI** — the UI must not strip or ignore guardrail metadata returned by the backend

---

## Evaluation Discipline

Before implementation:

- Read `docs/ui/evaluation/eval_criteria.md`
- If installed locally, read the applicable `llm-application` evaluation contract; otherwise reference the backend service's evaluation evidence through its API contract
- Read `features/<feature_name>/eval_criteria.yaml`
- Confirm FIRST, 7 Virtue, axe, and LLM evaluation thresholds

Implementation must not proceed unless:

- An Evaluation Compliance Summary exists in `plan.md` with predicted averages meeting thresholds
- Zero predicted critical axe-core violations
- declared quality criteria are defined for `mode: llm` features
- adversarial evaluation is addressed (required or justified as not required) for user-facing LLM features
- retrieval evaluation is addressed if the feature consumes retrieval-backed endpoints

CI evaluation gates are binding.

---

## Testing Requirements

Each increment must include:

- Component tests — Karma + Jasmine (or Vitest with `@analogjs/vitest-angular`) and Angular Testing Library (FIRST compliant)
- Accessibility check — axe-core in every component test
- Inject-function tests — Angular `TestBed` + MSW for API mocking (including LLM error states)
- E2E tests — Playwright for every `@e2e`-tagged Gherkin scenario with axe scan
- **configured quality, adversarial, and retrieval evaluators tests** for any LLM-backed user flow — orchestrated by the backend evaluation harness; the UI test plan must reference the corresponding backend eval suite

---

## ADR Rules

An ADR is required when:

- A new state management library is introduced
- A new shared component library is introduced
- Cross-feature state dependency is needed
- A backend contract does not exist and must be negotiated
- Any MVVM boundary rule is intentionally violated
- A new UI dependency is added
- A new LLM-backed endpoint contract is introduced or materially changed
- The UI's handling of guardrail rejection messages or fallback states changes
- The UI begins consuming a new LLM provider's surface (e.g. streaming token rendering for a model not previously supported)

---

## Authority

Architecture decisions belong to the Architect. Exceptions require an ADR and explicit approval. Standards are not invented — they are followed.

---

## Commit Discipline

- Complete one increment, then commit before starting the next
- Each commit must be independently buildable and testable
- Commit message references the increment: `feat(<feature>): increment N — <name>`
- Do not combine multiple increments into a single commit
- If an increment exceeds ~300 lines of production code, split it before committing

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
