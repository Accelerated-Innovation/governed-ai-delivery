---
applyTo: "**"
---
# GitHub Copilot Instructions — Level 5 GenAI Operations (Angular UI)

These instructions govern how GitHub Copilot plans, reasons, and generates code in this Angular UI repository at Level 5.

They are mandatory.

Copilot must treat this repository as a governed delivery system, not an open coding environment.

Repository artifacts are the source of truth. Chat memory is not.

---

## 1. Operating Mode

Copilot operates aligned to:

* Product specifications under `features/`
* UI architecture contracts under `docs/ui/architecture/`
* UI evaluation standards under `docs/ui/evaluation/`
* Backend API contracts for any model-backed behavior — the UI consumes model features through a governed backend
* Governance rules under `governance/ui/`

Before planning or generating code:

* Read all files under `docs/ui/architecture/`
* Read `docs/ui/evaluation/eval_criteria.md`
* If this repository owns model execution, confirm `llm-application` is installed (`extensions/llm-application/` or `.govkit/packs/llm-application/<digest>/`; `govkit extension list --installed --target .` prints the root; stop if it reports a conflict or exits non-zero) and read its applicable contract sets
* Otherwise read the backend service's versioned API contract and keep provider access and model controls behind that boundary
* Apply MVVM contract, component conventions, state management rules, evaluation standards, and the backend LLM contracts as binding constraints
* Confirm required feature artifacts exist

If required inputs are missing, stop and ask.

---

## 2. MVVM Architecture

This project follows MVVM with a vertical slice feature structure:

```
src/
├── features/<feature>/
│   ├── components/   # View — standalone Angular components
│   ├── hooks/        # ViewModel — TanStack Angular Query inject functions
│   ├── store/        # ViewModel — Signal store for client state
│   ├── api/          # Model — API client functions (including LLM-backed endpoints)
│   └── types/        # Feature-local TypeScript types
├── shared/
│   ├── components/   # Shared UI primitives only
│   └── api/          # Base ApiService, interceptors, auth headers
└── app/              # Entry point, routing, providers
```

LLM features in this UI never call provider SDKs directly. All LLM-driven behavior is consumed through backend-exposed endpoints that route through the governed backend model gateway. See `LLM_GATEWAY_CONTRACT.md`.

---

## 3. Mandatory Feature Structure

Every feature must live under `features/<feature_name>/` with these artifacts:

* `acceptance.feature`
* `nfrs.md` (including LLM Latency, LLM Cost, LLM Fallback, LLM Safety for any LLM-backed feature)
* `eval_criteria.yaml` (with configured quality/adversarial/retrieval evaluators criteria for `mode: llm`)
* `plan.md`
* `architecture_preflight.md`
* `design.md`

Implementation must not begin unless all artifacts exist and are complete.

---

## 4. Feature Lifecycle (Mandatory Order)

0. **Multi-agent features only:** document the model-owning service’s agent topology and the UI integration contract in `agent_topology.md` before architecture preflight
1. UI Architecture Preflight — `/govkit-ui-architecture-preflight`
2. LLM Application Preflight — review the model-execution service’s accepted preflight and the UI integration boundary; if this repository owns model execution, complete the LLM application preflight contract before proceeding
3. ADR creation (if required)
4. UI Spec Planning — `/govkit-ui-spec-planning`
5. Evaluation Suite Planning — plan configured quality, adversarial, and retrieval evaluator suites wherever the UI exercises LLM behavior; record datasets, rubrics, and thresholds in `eval_criteria.yaml` and `plan.md`
6. Evaluation Compliance Summary in `plan.md`
7. UI Implementation Planning — `/govkit-ui-implementation-plan`
8. Incremental implementation (API → ViewModel → View)
9. Component, E2E, and LLM evaluation tests
10. CI gates (UI quality gate + UI eval gate + backend eval gate when LLM-backed)

Steps may not be skipped. Implementation order within a feature must follow the MVVM layer sequence: API layer first, ViewModel second, View last.

---

## 5. Layer Rules

Layer rules load automatically via `.github/instructions/govkit/*.instructions.md` with `applyTo:` globs.

### View — Components (`src/features/*/components/`)
* Standalone Angular components only — no `NgModule` registration
* No direct API calls — no `HttpClient` injection in component files
* No data transformation — fix the inject function, not the component
* No imports from another feature's internals
* No raw LLM responses rendered without guardrail metadata having been honoured by the API/ViewModel layers
* All data via TanStack Angular Query inject functions or Signal store selectors

### ViewModel — Hooks (`src/features/*/hooks/`)
* All server state via TanStack Angular Query (`injectQuery`, `injectMutation`)
* Transform API responses here — never in components
* For LLM-backed endpoints: surface gateway-emitted error codes (rate limit, guardrail rejection, fallback exhausted) as typed states the View can render
* Query keys defined as constants in `query-keys.ts`

### ViewModel — Store (`src/features/*/store/`)
* Signal store for UI-only state — never store server data
* Never store raw LLM responses — they belong in the query cache, scoped per request
* Feature-scoped stores — no global catch-all store

### Model — API (`src/features/*/api/`)
* Plain async functions — no Angular decorators, `inject()` calls, or component lifecycle in feature API files
* Receive the shared `ApiService` as an explicit parameter; do not use `HttpClient` directly in feature API files
* LLM-backed calls go to backend endpoints only; the UI never imports an LLM provider SDK
* Honour backend-emitted rate-limit and fallback signals; surface them to the ViewModel as typed errors
* All requests and responses explicitly typed — no `any`

---

## 6. Boundary Rules

Hard constraints. Never violate without an accepted ADR.

* Components must not import from `api/` directly
* Components must not import from another feature's internals
* Signal stores must not call API services directly
* `shared/` must not import from `features/`
* No business logic outside `hooks/` and `api/`
* **No direct LLM provider SDK imports anywhere in the UI** — all LLM traffic flows through backend endpoints that use the governed model gateway
* **No guardrail bypass in the UI** — the UI must not strip or ignore guardrail metadata returned by the backend

---

## 7. ADR Rules

An ADR is required when:

* A new state management library is introduced
* A new shared component library is introduced
* Cross-feature state dependency is needed
* A backend contract does not exist and must be negotiated
* Any MVVM boundary rule is intentionally violated
* A new UI dependency is added
* A new LLM-backed endpoint contract is introduced or materially changed
* The UI's handling of guardrail rejection messages or fallback states changes
* The UI begins consuming a new LLM provider's surface (e.g. streaming token rendering for a model not previously supported)

All ADRs live under `docs/ui/architecture/ADR/` and follow `governance/ui/templates/architecture_preflight.md`. Implementation must not proceed until the ADR status is **Accepted**.

---

## 8. Evaluation Discipline

Every feature must include `eval_criteria.yaml` validated against `governance/ui/schemas/eval_criteria.schema.json`.

Before implementation:

* Read `docs/ui/evaluation/eval_criteria.md`
* If installed locally, read the applicable `llm-application` evaluation contract; otherwise reference the backend service's evaluation evidence through its API contract
* Confirm `plan.md` contains a completed Evaluation Compliance Summary
* Predicted FIRST average must be ≥ 4.0
* Zero predicted critical axe-core violations
* declared quality criteria defined for `mode: llm` features
* the configured adversarial evaluator addressed for user-facing LLM features (required or justified as not required)
* the configured retrieval evaluator addressed if the feature consumes retrieval-backed endpoints

If thresholds are not met, revise the plan before generating code.

---

## 9. Testing Requirements

Each increment must include:

* Component tests — Karma + Jasmine (or Vitest with `@analogjs/vitest-angular`) and Angular Testing Library (FIRST compliant)
* Accessibility check — axe-core in every component test
* Inject-function tests — Angular `TestBed` + MSW for API mocking (including LLM error states)
* E2E tests — Playwright for every `@e2e`-tagged Gherkin scenario with axe scan
* **configured quality, adversarial, and retrieval evaluators tests** for any LLM-backed user flow — orchestrated by the backend evaluation harness; the UI test plan must reference the corresponding backend eval suite

---

## 10. Quality Gates

All generated code must pass:

* TypeScript strict mode (`tsc --noEmit`)
* ESLint including `@angular-eslint/template/accessibility-*`
* Zero critical axe-core violations
* All component and E2E tests
* All LLM evaluation gates for LLM-backed features

Violations must be fixed before proceeding.

---

## 11. Automatic Refactor Conditions

Copilot must trigger refactor before proceeding if:

* Component contains business logic or data transformation
* Inject function exposes raw API response (including raw LLM response) to components
* FIRST average predicted below 4.0
* Any critical accessibility violation detected
* Cross-layer import introduced
* LLM call observed outside the Model layer
* Guardrail metadata stripped or ignored

---

## 12. Authority

Architecture decisions belong to the Architect. Exceptions require an ADR and explicit approval. Copilot follows standards. It does not invent them.

---

## 13. Commit Discipline

- Complete one increment, then commit before starting the next
- Each commit must be independently buildable and testable
- Commit message references the increment: `feat(<feature>): increment N — <name>`
- Do not combine multiple increments into a single commit
- If an increment exceeds ~300 lines of production code, split it before committing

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
