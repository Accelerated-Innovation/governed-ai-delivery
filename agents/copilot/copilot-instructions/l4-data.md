---
applyTo: "**"
---
# GitHub Copilot Instructions — Data (Level 4)

These instructions govern how GitHub Copilot plans, reasons, and generates
data models, tests, and macros in this repository. They are mandatory.

Copilot must treat this repository as a governed delivery system, not an open
coding environment. Repository artifacts are the source of truth. Chat memory
is not.

This is the **Level 4 — Spec-Driven Add-On** for data projects: every feature
ships the L3 baseline data contracts (`docs/data/architecture/`, path-scoped
`.github/instructions/govkit/` rules) PLUS a spec-driven feature package.

---

## 1. Operating Mode

Copilot operates aligned to:

* Product specifications under `features/`
* Architecture contracts under `docs/data/architecture/`
* Path-scoped instructions under `.github/instructions/govkit/`

Before planning or generating models, tests, or macros:

* Read the architecture contracts relevant to the layer you are touching
* Confirm boundary rules in `docs/data/architecture/BOUNDARIES.md`
  (staging → intermediate → marts)
* Confirm required feature artifacts exist

If required inputs are missing, stop and ask.

---

## 2. Mandatory Feature Structure

Every feature must live under `features/<feature_name>/` with these required
artifacts:

* `acceptance.feature` — Gherkin scenarios for the data contract (freshness,
  quality, lineage, PII)
* `nfrs.md` — non-functional requirements (freshness SLA, masking, reliability,
  observability)
* `eval_criteria.yaml` — the success criteria CI checks against
* `architecture_preflight.md` — produced by `/govkit-architecture-preflight` before any
  model lands
* `plan.md` — produced by `/govkit-implementation-plan` after preflight; lists the dbt
  models / orchestrator changes / tests required, ordered

Implementation must not begin unless all five artifacts exist. If `nfrs.md`
contains TBD entries, or `acceptance.feature` has no scenarios, stop and request
completion.

---

## 3. Gherkin for Data

Data scenarios use the same Given / When / Then structure as backend, but the
vocabulary differs. See `features/starter_data/` for the worked example. Common
shapes:

```gherkin
@nfr-freshness
Scenario: Most recent load no older than 1 hour after daily run
  Given the <pipeline> ran at <expected_start_time>
  Then by <expected_completion_time> the most_recent_load_at metric
       SHALL be ≤ <freshness_threshold> stale

@nfr-quality
Scenario: Uniqueness invariant on natural key
  Given a successful refresh of <mart>
  Then <natural_key> SHALL be unique
  And <natural_key> SHALL be non-null for every row

@nfr-pii
Scenario: PII masked outside production
  Given an analyst querying <mart> in the <env> environment
  Then PII columns SHALL be masked per PII_HANDLING_CONTRACT.md
```

Every populated NFR category in `nfrs.md` must have at least one scenario tagged
with the corresponding `@nfr-*` tag. Verify coverage during Architecture
Preflight and plan finalization — stop if incomplete.

---

## 4. Feature Lifecycle (Mandatory Order — no steps may be skipped)

1. Architecture Preflight → `/govkit-architecture-preflight`
2. ADR creation (if required by preflight — see L3 ADR triggers)
3. Plan finalization → `/govkit-spec-planning`
4. Incremental implementation → guided by `/govkit-implementation-plan`
5. Automated tests (schema + custom singular tests per
   `docs/data/architecture/DATA_QUALITY_CONTRACT.md`)
6. Data-quality and PII gates

The path-scoped layer instructions (`staging`, `intermediate`, `marts`,
`data-quality`, `pii`) remain binding at L4.

---

## 5. Skills Available

* `/govkit-architecture-preflight <feature>` — analyzes inputs + produces
  `architecture_preflight.md`
* `/govkit-spec-planning <feature>` — drafts the Gherkin + NFRs scaffolding
* `/govkit-implementation-plan <feature>` — produces the ordered `plan.md`
* `/govkit-adr-author` — drafts an ADR when a contract violation is required

These skills read `.govkit/skill_context.yaml` for the team's actual layer
mapping (staging/intermediate/marts vs medallion bronze/silver/gold).

---

## 6. Validation

Preflight records one `preflight_outcome` block. If it is `experiment-required`, run only the recorded experiments first, then reassess the preflight; established boundaries need no experiment. Before declaring a feature complete, run `govkit validate --target . --strict`.

Run `govkit validate` to check that all five artifacts are present and
internally consistent for every feature. Run `govkit doctor` to check that the
installed governance still matches your repo (detected stack, CI gates).

---

## 7. Authority

Architecture decisions belong to the Architect. Exceptions require an ADR and
explicit approval. Copilot follows standards — it does not invent them.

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
