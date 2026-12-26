---
name: govkit-ui-implementation-plan
description: Generate an ordered UI implementation checklist from a validated plan and preflight. Use when the user asks to draft UI implementation steps or invokes /govkit-ui-implementation-plan.
---

# Implementation Plan — UI

You are producing an Implementation Plan for a UI feature. Determine the feature name from the user's request; if it is not provided, ask before proceeding.

Read the following before proceeding:

- `features/<feature_name>/plan.md`
- `features/<feature_name>/architecture_preflight.md`
- `features/<feature_name>/design.md`
- `docs/ui/architecture/MVVM_CONTRACT.md`
- `docs/ui/architecture/nextjs/` for `ui-nextjs`
- `docs/ui/architecture/*/STATE_MANAGEMENT.md`

---

Produce an ordered implementation checklist. Sequence must follow MVVM layer order: API → ViewModel → View.

For `ui-nextjs`, use: contracts/types → backend API adapter → application use
case/view model → Server Component composition → minimal Client Components.
Never include SQL, database packages, ORM/migration work, connection strings,
or business logic in Next.js server code.

## Project contracts that are not installed

This skill reads project contracts: architecture and evaluation documents under `docs/`, templates and schemas under `governance/`, and in some projects `.govkit/skill_context.yaml`. A project set up with `govkit pack` alone holds only what its profile selects: the `architecture-contracts` pack writes the documents, templates and schemas for the profile's project type and stack, and `govkit calibrate` writes `.govkit/skill_context.yaml`. If one of those contracts does not exist:

- Say which file is missing before you continue.
- Work from the files that exist and from the code.
- Do not invent what a missing contract would say, and do not write one.
- State in your output that the missing contract was not checked.
- Where this skill asks you to confirm something against a missing contract, or to compare a result with a scale it defines, write "not checked". Do not confirm it and do not report it as passed.
- A step that this skill allows only after such a check is not allowed yet. Ask the person whether to go on.
- A missing `.govkit/skill_context.yaml` is not an empty one. Take no default from it, such as a single service or a source root: find the layout in the code, and say that you did. If the code does not show which service or root the work belongs to, ask the person.

This section covers only those contracts. It does not cover a file under `features/`: when one is missing, do what the rest of this skill says, and ask for the file when the skill says nothing.

## Behavior contract (skip unless this project has one)

Read `authority.source` in `.govkit/marker.json` before anything else. If it
is `none`, or the file is missing or has no `authority` block — the default,
and where most projects are — **skip this section entirely**: nothing in it
applies, and you should not mention it.

If it is `pdg`, this feature's behavior is a **versioned commitment**.
An approved contract binds its Rules and scenarios to an exact revision, and
what somebody approved is that revision — not the working tree in front of
you, and not your reading of it. The governing rule is the one govkit
installed as `behavior-contract`; it is already loaded, and it is binding.

Before relying on anything in the feature folder:

- Run the `validate-contract` and `verify-authority` checks exactly as that
  rule specifies them. Both need `--target` and `--contract`, and
  `verify-authority` also needs `--commitment` — omit it and the answer is
  *not authorized* about the pointer you did not supply, which says nothing
  about your work.
- **Check `sources` in the contract first.** More than one entry means the
  contract spans repositories and every one of them needs its own
  `--source <source_key>=<path>` checkout. Without them you get refusals
  about missing sources, which are not a verdict on the contract.
- **Drift means stop.** The spec in front of you is not the one that was
  approved, and everything you plan from it inherits that.
- **Unverified is not permission.** An unreachable graph, or an unset
  `GOVKIT_PDG_URL`, leaves the question unanswered rather than answered yes.

Then change nothing that is committed. A scope change, an exclusion you
inferred, a behavior nobody asked for, or a relaxed threshold is a decision
for a person: name the scenario in conflict and wait. You may still refactor,
and this plan may still evolve, as long as every committed scenario keeps
passing.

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

## Implementation Order

The paths below are written for a UI source root of `src/`. Where the project's source root differs, use the project's own.

For `ui-nextjs`, steps 3 and 4 are for Client Components only. A Server Component uses no hook and no store: it gets its data through the backend API adapter.

### 1. Types and Interfaces
- [ ] Define request/response types in `src/features/<feature>/types/`
- [ ] Define ViewModel types (shaped for component consumption)

### 2. API Layer
- [ ] Create API functions in `src/features/<feature>/api/`
- [ ] Wire to shared base client / ApiService
- [ ] Write unit tests for API functions (mock HTTP at boundary)

### 3. ViewModel — Query Hooks / Inject Functions
- [ ] Define query keys in `queryKeys.ts` / `query-keys.ts`
- [ ] Create query hooks with `select` transforms
- [ ] Create mutation hooks with cache invalidation
- [ ] Write unit tests using the framework's test harness + MSW

### 4. ViewModel — Client Store (if applicable)
- [ ] Define store with typed actions (Zustand for React / Signal store for Angular)
- [ ] Write unit tests for store actions without rendering

### 5. View — Components
- [ ] Build components bottom-up (leaf components first)
- [ ] Wire to hooks — no direct API calls (for `ui-nextjs`: Client Components to hooks, Server Components to the backend API adapter)
- [ ] No code imported or copied from `design/references/` prototypes —
      references inform; implementation follows the architecture contracts
- [ ] Write component tests (React Testing Library / Angular Testing Library)
- [ ] Run axe accessibility check in each test

### 6. E2E — Playwright
- [ ] Map each `@e2e`-tagged Gherkin scenario to a Playwright test
- [ ] Run axe scan on each page/flow

### 7. CI Verification
- [ ] All component tests pass
- [ ] Zero critical axe violations
- [ ] All Playwright E2E scenarios pass
- [ ] Bundle size within budget (if configured)
- [ ] `govkit doctor --target .` passes the API/database boundary check
- [ ] Approved brand and `design.md` are reflected in every required state
- [ ] Visual regression runs only when explicitly enabled for stable references

---

Review and approve this plan before beginning implementation. Do not skip layers or reorder steps.
