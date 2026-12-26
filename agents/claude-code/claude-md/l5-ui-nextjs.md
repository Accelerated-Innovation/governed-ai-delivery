# Governed AI Delivery — Next.js UI (Level 5)

Apply the Level 4 Next.js UI contract plus applicable GenAI extension
contracts. Read architecture, brand/design, feature artifacts, and versioned
backend API contracts before planning or code.

Use server-first App Router feature slices. All business logic, persistence,
model access, provider SDKs, guardrails, prompts, and model controls remain
behind the backend API. Never add SQL, database dependencies, an ORM,
migrations, schemas, or connection strings. A thin BFF may only handle
session/token/protocol/limited aggregation concerns. No ADR waives this rule.

Represent streaming, guardrail rejection, fallback, rate-limit, timeout, and
unavailable states as typed UI states. Preserve backend safety metadata and
citations. Never render untrusted model output as executable HTML or expose
secrets in client bundles.

Follow approved visual direction; references stay advisory. Test accessibility,
reduced motion, streaming and recovery states. Pass typecheck, lint, Vitest,
Playwright, axe, API/database boundary checks, and referenced backend
quality/adversarial/retrieval evaluation gates.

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
