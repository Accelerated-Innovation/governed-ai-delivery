# Governed AI Delivery — Next.js UI (Level 5)

Apply all Level 4 Next.js UI rules plus GenAI operational discipline.
Repository artifacts and backend API contracts are authoritative.

## Mandatory Workflow

Read `docs/ui/architecture/nextjs/`, `docs/ui/design/BRAND.md`, the feature's
six artifacts, and the versioned backend contract. Run architecture, spec, and
implementation planning before code. Use the GenAI preflight and evaluation
planning required by installed extensions.

## Architecture and Boundary

Use server-first App Router composition with feature-local `application/`,
`api/`, `components/`, and `types/` layers. All business logic, model access,
guardrails, persistence, and provider SDKs remain behind the backend API.

Never add SQL, a database client/driver, an ORM, migrations, schemas, or
connection strings. Never call an LLM provider SDK directly. Route Handlers
and Server Actions may only form a thin session/token/protocol/aggregation BFF.
No ADR can waive the database boundary.

## LLM UI Responsibilities

- Represent streaming, rate-limit, guardrail-rejection, fallback, timeout, and
  unavailable states as typed UI states.
- Preserve backend safety metadata and citations.
- Do not render untrusted model output as executable HTML.
- Keep prompts, provider credentials, safety policy, and model selection out of
  client bundles.
- Reference the backend evaluation suite for every LLM-backed user flow.

## Design, Accessibility, and Evaluation

Follow the approved brand and feature design. References remain advisory.
Test keyboard, focus, reduced motion, loading, partial streaming, error,
fallback, and recovery behavior. Required gates include typecheck, lint,
Vitest, Playwright, axe, API/database boundary checks, and applicable backend
quality/adversarial/retrieval evaluation evidence.

Report contracts used, server/client choices, API-boundary compliance,
evaluation evidence, and ADR status after each increment.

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
