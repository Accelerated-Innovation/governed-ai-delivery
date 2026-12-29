---
name: govkit-spec-planning
description: Generate a feature plan (plan.md) and eval_criteria.yaml from NFRs and acceptance scenarios. Use when the user asks to plan a feature or invokes /govkit-spec-planning.
---

# Spec Planning

Plan the implementation of the named feature. When invoked, determine the feature name from the user's request; if it is not provided, ask before proceeding.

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

## Multi-service repos

Read `.govkit/skill_context.yaml` before planning. When it lists more than
one entry under `architecture.services`, this repo holds several services
and every path in your output has to land inside one of them:

```yaml
architecture:
  source_root: ''
  services:
    - name: billing
      root: src/billing
    - name: orders
      root: src/orders
```

1. Work out which service the feature belongs to. Take it from the request
   when it names one — by service name, or by a path under that service's
   `root`.
2. If the request names none, **ask which service to plan for** and list the
   names. Do not guess, and do not plan across all of them at once.
3. Prefix every file path in your output with that service's `root`. A task
   touching `services/pricing.py` in the `orders` service is
   `src/orders/services/pricing.py`.
4. Name the chosen service in the plan summary, so a reader knows which part
   of the repo the plan applies to.

When `architecture.services` is absent, the repo holds a single service.
Use `architecture.source_root` as the prefix instead — an empty value means
the layer folders sit at the repo root and paths need no prefix.

## Preflight outcome

Read the `preflight_outcome` block in `features/<feature_name>/architecture_preflight.md` before planning.

- `approved-for-planning`: plan the feature.
- `experiment-required`: plan only the experiment increments for the listed `EXP-` entries in `experiments.yaml`. Plan the rest of the feature after the preflight is reassessed.
- `adr-required` or `blocked`: stop and report what must be resolved.

Do not reverse the preflight's ADR decision or its outcome. If you disagree, say so and ask.

## Inputs to read

Feature specs:
- NFRs: `features/<feature_name>/nfrs.md`
- Acceptance: `features/<feature_name>/acceptance.feature`

Architecture standards:
- `docs/{{docs_area}}/architecture/` (all files)

Evaluation standards:
- `docs/{{docs_area}}/evaluation/eval_criteria.md`

Existing artifacts (read if present, update if needed):
- `features/<feature_name>/eval_criteria.yaml`

## Instructions

1. Read all inputs listed above.
2. Summarize the business goal and scope of the feature.
2a. Populate the plan's `### Out of scope` from `nfrs.md` `## Out of scope`:
   - If `nfrs.md` has a non-empty `## Out of scope` section, copy its entries into the plan verbatim (author-declared — no marker).
   - If `## Out of scope` is missing or empty, infer the deferred capabilities from the spec's negative space (domain neighbors with no scenarios), then BOTH:
     - insert `<!-- INFERRED: not declared in nfrs.md ## Out of scope; confirm with feature owner -->` directly under the plan's `### Out of scope` heading, and
     - state in the planning summary that Out-of-scope was inferred and should be confirmed.
3. Identify required design elements per **this project's architecture**:
   - Read `.govkit/skill_context.yaml` for the architecture style and the
     folder hints under `architecture.layers` (inbound / outbound / domain).
   - Read `docs/{{docs_area}}/architecture/BOUNDARIES.md` for the canonical layer
     contract and `LAYER_IMPLEMENTATION.md` for the layer-by-layer guidance.
   - List the inbound entry points, domain logic modules, outbound
     dependencies, and any infrastructure adapters the feature needs —
     using the project's own folder names, not generic ones.
4. Flag any deviation from architecture contracts:
<!-- govkit:docs-area backend -->
   - `ARCH_CONTRACT.md`, `BOUNDARIES.md`, `API_CONVENTIONS.md`, `SECURITY_AUTH_PATTERNS.md`
<!-- /govkit:docs-area -->
<!-- govkit:docs-area data -->
   - `ARCH_CONTRACT.md`, `BOUNDARIES.md`, `DATA_QUALITY_CONTRACT.md`,
     `PII_HANDLING_CONTRACT.md`, `LINEAGE_CONTRACT.md`, `ENVIRONMENTS.md`
   - Query conventions from the selected stack overlay, when installed
<!-- /govkit:docs-area -->
5. Determine ADR need. Mark **ADR required** if any of these occur:
   - New outbound dependency or external integration
   - Boundary change or exception
   - New pattern or approach not already documented

## Output A: Plan

Write `features/<feature_name>/plan.md` with:
- Task checklist (files/modules to create or edit)
- Test plan (unit, integration, contract)
- LLM eval hooks and where they run
- Risks, open questions, and follow-ups
- ADR status (required or not required)

## Output B: Feature Eval Criteria

<!-- govkit:docs-area backend -->
For a reviewed version 2 handoff, preserve the original file bytes, names, product IDs and links. Plan each deterministic assertion and probabilistic score in the single `criteria` list separately. Carry forward the exact target, owner, evidence, method, data source, execution class and gate. Stop on draft questions, missing targets or unsupported comparisons. Return any proposed change to the owner for review and a new baseline. Skip the starter instructions below when the reviewed criteria already exist.
<!-- /govkit:docs-area -->

Write or update `features/<feature_name>/eval_criteria.yaml` conforming to `docs/{{docs_area}}/evaluation/eval_criteria.md`. Include at minimum:
- FIRST enforcement settings
- 7 Virtues enforcement settings
- Any LLM-specific dimensions required by this feature
- Dataset or prompt-set reference placeholder
- Fail-on-regression behavior

Output A first, then Output B. No implementation code in this step.

<!-- govkit:docs-area data -->
### Data projects

Use these data-specific output contracts:

- NFR categories are `freshness`, `quality`, `pii`, `lineage`, `cost`
  (plus `reliability`, `observability`, `compliance` where relevant).
  Tag scenarios `@nfr-<category>` — the eval gate cross-checks every
  populated category against the tags.
- `eval_criteria.yaml` uses the data schema: `mode: deterministic` (or
  `none`), and each criterion's `measurement` names a query or CI check
  with `threshold` as a predicate string. No LLM evaluator tools.
- Cite the data quality, freshness, and lineage contracts under
  `docs/data/architecture/`.
<!-- /govkit:docs-area -->
