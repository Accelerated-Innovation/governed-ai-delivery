# Governed AI Delivery — Next.js UI (Level 4)

This is a standalone Next.js UI repository. Architecture, feature artifacts,
backend API contracts, and approved visual direction are binding.

## Required Inputs

Before implementation, read:

- `docs/ui/architecture/nextjs/`
- `docs/ui/architecture/ACCESSIBILITY_STANDARDS.md`
- `docs/ui/design/BRAND.md`
- all six files under `features/<feature-name>/`, including `design.md`

Follow this order:

1. `$govkit-ui-architecture-preflight`
2. `$govkit-ui-spec-planning`
3. `$govkit-ui-implementation-plan`
4. Implement one approved vertical increment
5. Verify and report evidence

## Architecture

Use App Router, TypeScript strict mode, Tailwind CSS v4, and server-first
composition. Code responsibilities:

- `src/app/`: routing and composition
- `src/features/<feature>/application/`: use cases and view models
- `src/features/<feature>/api/`: typed backend HTTP access
- `src/features/<feature>/components/`: feature UI
- `src/features/<feature>/types/`: local contracts
- `src/shared/`: reusable primitives and infrastructure

## Non-Waivable Boundary

Business logic and data access belong behind the backend API. Never add direct
SQL, database clients/drivers, ORMs, migrations, schemas, or connection
strings. Route Handlers and Server Actions may be a thin BFF only for session
handling, token protection, protocol adaptation, or limited aggregation.
They never contain business rules. ADRs cannot waive this boundary.

## Server and Client

Server Components are the default. Use Client Components only where browser
capabilities or interactive state require them. Do not expose server secrets,
tokens, or internal API details in client bundles.

## Design and Quality

Implement the approved `BRAND.md` and feature `design.md`. Treat reference
images as advisory. Verify loading, empty, error, success, responsive, keyboard,
focus, and reduced-motion states.

Required gates: typecheck, lint, Vitest, Playwright, accessibility, feature
artifact validation, and API/database boundary enforcement.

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
