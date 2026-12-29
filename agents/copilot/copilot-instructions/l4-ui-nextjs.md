---
applyTo: "**"
---
# GitHub Copilot Instructions — Next.js UI (Level 4)

Read `docs/ui/architecture/nextjs/`, `docs/ui/design/BRAND.md`, the six feature
artifacts including `design.md`, and the backend API contract before code.
Complete UI architecture, spec, and implementation planning first.

Use server-first App Router feature slices. `app/` composes; `application/`
orchestrates UI use cases; `api/` performs typed backend HTTP; `components/`
renders; `types/` owns feature contracts.

All business logic and data access stay behind the backend API. Never generate
SQL, database clients/drivers, ORMs, migrations, schemas, or connection
strings. Route Handlers and Server Actions are thin session/token/protocol/
aggregation adapters only. They contain no domain rules. No ADR waives this.

Prefer Server Components, minimize client islands, and protect secrets. Follow
the approved brand/design; references remain advisory. Test loading, empty,
error, success, responsive, keyboard, focus, and reduced-motion states. Pass
typecheck, lint, Vitest, Playwright, accessibility, artifact, and API/database
boundary gates.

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
