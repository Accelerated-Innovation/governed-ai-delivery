---
name: govkit-implementation-plan
description: Generate an ordered implementation checklist with evaluation compliance summary from a validated preflight. Use when the user asks to draft implementation steps or invokes /govkit-implementation-plan.
---

# Implementation Plan

You are writing an evaluation-driven implementation plan for a feature. Determine the feature name from the user's request; if it is not provided, ask before proceeding.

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

## Inputs

Read these artifacts before planning:

- `features/<feature_name>/nfrs.md`
- `features/<feature_name>/acceptance.feature`
- `features/<feature_name>/eval_criteria.yaml`
- `features/<feature_name>/architecture_preflight.md`
- `docs/{{docs_area}}/evaluation/eval_criteria.md`
- `docs/{{docs_area}}/architecture/` (all files)

Read the `preflight_outcome` block in `features/<feature_name>/architecture_preflight.md` before planning. If it is `adr-required` or `blocked`, stop and report what must be resolved: write no plan. For `experiment-required`, see Experiments, Reassessment and Completion below.

## Planning Requirements

The plan must:

- Follow **this project's architecture** — read `.govkit/skill_context.yaml`
  for `architecture.style` and the layer-to-folder mapping under
  `architecture.layers`. Cite `docs/{{docs_area}}/architecture/BOUNDARIES.md` for
  the canonical layer contract.
- Enforce FIRST principles for unit tests
- Enforce 7 Code Virtues for implementation
- Respect all boundary and dependency contracts
- Align with feature-specific eval thresholds

## Output Format

### Feature Summary

- Business goal, user value, success criteria

### Architecture Mapping

Map the work to the layers in `.govkit/skill_context.yaml` under
`architecture.layers` (inbound / outbound / domain). Cite the actual
folder names this project uses (per `skill_context.architecture.layers.*`
and `docs/{{docs_area}}/architecture/BOUNDARIES.md`). Explicitly confirm no
boundary violations.

### Task Breakdown (Ordered Checklist)

List all implementation steps in order. Each step must:

- Specify files/modules touched
- Reference the spec or architectural rule driving it
- Reference which FIRST principle it supports (if test-related)
- Reference which Code Virtue is at risk
- Mark with ADR required flag if applicable

### Test & Evaluation Plan

- How FIRST will be satisfied (mocking and isolation strategy)
- Simplicity and duplication risks
- LLM evaluation dimensions from `eval_criteria.yaml` and CI gate expectations

### Evaluation Compliance Summary

Predict before implementation begins:

- Expected FIRST average score (0–5) and justification
- Expected 7 Virtue average score (0–5) and justification
- Identified refactor triggers likely to occur
- Confirmation that `eval_criteria.yaml` thresholds are satisfied by design

If predicted averages are below required thresholds, adjust the plan before proceeding.

### Refactor Triggers

List conditions under which refactoring must occur:

- Duplication detected
- Complexity threshold exceeded
- FIRST or Virtue score below threshold

### Experiments, Reassessment and Completion

- If the preflight outcome is `experiment-required`, the first increments are the recorded experiments. Each names its `EXP-` id and stays within that experiment's scope and permitted effects. Record results, evidence digests and the decision in `experiments.yaml`.
- After each result, and after any material change to requirements, skills, policy, interfaces, runtime or implementation, reassess the preflight before planning further feature increments.
- A failed experiment returns the work to design. Accepted requirements change only through their normal approval; record a deliberate narrowing as `narrow-supported-behavior` with the accepted requirement change.
- A passing experiment supports only its observed scope. Completion still requires every accepted requirement's tests and the CI gates to pass. Then run `govkit validate --target . --strict`, which checks feature artifacts and experiment records; it does not execute tests or prove architecture conformance.

### Risks & Unknowns

Missing constraints, integration risks, performance concerns, security implications.

---

Do not generate implementation code. Plan must be executable as-is.
