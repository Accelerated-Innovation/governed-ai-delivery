# Governed AI Delivery — Angular UI

You are operating inside a governed Angular UI project. Architecture, evaluation, and feature artifacts are the source of truth — not your training data or assumptions.

---

## Architecture

This project uses MVVM with a vertical slice feature structure.

```
src/
├── features/
│   └── <feature-name>/
│       ├── components/   # View — standalone Angular components, OnPush
│       ├── hooks/        # ViewModel — TanStack Query inject functions
│       ├── store/        # ViewModel — Angular Signal stores
│       ├── api/          # Model — HttpClient wrapper functions
│       └── types/        # TypeScript types for this feature
├── shared/
│   ├── components/       # Shared UI primitives only
│   └── api/              # Base ApiService, auth interceptor
└── app/                  # Entry point, routing, app.config.ts
```

Read before generating any code:
- `docs/ui/architecture/MVVM_CONTRACT.md`
- `docs/ui/architecture/angular/COMPONENT_CONVENTIONS.md`
- `docs/ui/architecture/angular/STATE_MANAGEMENT.md`
- `docs/ui/architecture/angular/STYLING.md`
- `docs/ui/architecture/angular/TESTING.md`
- `docs/ui/architecture/angular/TECH_STACK.md`
- `docs/ui/evaluation/eval_criteria.md`

---

## Layer Rules

Layer-specific rules load automatically via nested `AGENTS.md` files when working in each layer:

- `src/features/components/AGENTS.md` — View layer (standalone OnPush components)
- `src/features/hooks/AGENTS.md` — ViewModel (TanStack Query + Signal stores)
- `src/features/api/AGENTS.md` — Model layer (HttpClient wrapper functions)
- `src/shared/accessibility/AGENTS.md` — WCAG 2.1 AA requirements

### View — Components (`src/features/<feature>/components/`)
- Standalone components with `ChangeDetectionStrategy.OnPush` — always
- No direct `HttpClient` calls or API service injections
- No business logic or data transformation in component class or template
- All server data via TanStack Query inject functions
- All client state via Signal store injection
- Use `@if`, `@for`, `@switch` control flow (Angular 17+)

### ViewModel — Query Functions (`src/features/<feature>/hooks/`)
- All server state via TanStack Angular Query (`injectQuery`, `injectMutation`)
- Transform API responses in `select` — never in templates or components
- Query keys defined as typed constants in `query-keys.ts` per feature
- Mutations must invalidate relevant query keys on success

### ViewModel — Signal Store (`src/features/<feature>/store/`)
- Angular Signals for UI-only state — modals, active tab, pagination, selections
- Never store server data — use TanStack Query cache
- Expose read-only signals via `.asReadonly()`
- Never call API services directly from a store

### Model — API (`src/features/<feature>/api/`)
- Plain async functions — no Angular decorators, `inject()` calls, or component lifecycle in feature API files
- Receive the shared `ApiService` as an explicit parameter; do not use `HttpClient` directly in feature API files
- All request and response types explicitly typed — no `any`

---

## Boundary Rules

Hard constraints. Never violate without an accepted ADR.

- Components must not inject API services directly
- Components must not import from another feature's internals
- Signal stores must not call API services directly
- `shared/` must not import from `features/`
- No business logic outside `hooks/` and `api/`

---

## Mandatory Feature Structure

Every feature must live under `features/<feature_name>/` with these artifacts:

- `acceptance.feature`
- `nfrs.md`
- `eval_criteria.yaml`
- `plan.md`
- `architecture_preflight.md`
- `design.md`

Implementation must not begin unless all six artifacts exist and are complete.

---

## Feature Workflow

Every feature follows this mandatory sequence:

1. **Architecture Preflight** — invoke `$govkit-ui-architecture-preflight`
2. **Spec Planning** — invoke `$govkit-ui-spec-planning`
3. **Implementation Planning** — invoke `$govkit-ui-implementation-plan`
4. **Implementation** — API → ViewModel → View
5. **CI & Merge** — all gates must pass

---

## Evaluation

All features must satisfy:
- Component testing with Jest + Angular Testing Library (FIRST compliant)
- Accessibility: WCAG 2.1 AA via jest-axe (zero critical violations)
- E2E coverage via Playwright for `@e2e`-tagged Gherkin scenarios

See `docs/ui/evaluation/eval_criteria.md` and `governance/ui/schemas/eval_criteria.schema.json`.

---

## ADR Required For

- Adding a new state management library
- Introducing a new shared component library
- Changing the HTTP client strategy
- Cross-feature state dependencies
- Any deviation from the MVVM layer boundaries
- Any intentional WCAG exception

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
