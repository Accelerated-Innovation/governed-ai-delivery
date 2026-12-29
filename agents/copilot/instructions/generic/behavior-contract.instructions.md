---
applyTo: "*"
---

# Behavior Contract

These instructions apply to all files in the project, **conditionally**.

> **This applies only if `.govkit/marker.json` records `authority.source`
> as `pdg`.** If it records `none`, or the file is missing or has no
> `authority` block — the default, and where most projects using GovKit
> are — **this rule does not apply**, nothing below changes how you work
> except its last section, `Baseline tag`, which has its own condition, and
> you should not mention it.

---

## What a behavior contract changes

Under a contract, the feature's behavior is a **versioned commitment**, not a
description of it. A *contract* binds the exact Rules and scenarios to an
immutable source revision by digest, and somebody with product authority
approved **that** revision — not the working tree you are looking at, and not
your reading of it.

Two things follow, and they are the whole rule:

1. The scenarios are the specification. Not a starting point, not an
   illustration of intent you are expected to complete.
2. You cannot change what is committed, and you cannot approve a change to
   it. You can only implement it, or stop and say why you cannot.

## Before planning or implementing

**1. Load the approved contract** named in the feature's commitment package,
and plan from it rather than from the feature folder alone. Both commands
below need its path; neither has a default.

**2. Check the working tree against it.** Local, no network:

```
govkit validate-contract --target . --contract <path to the approved contract>
```

**If the contract lists more than one entry under `sources`, that form
refuses.** A cross-repository contract needs a checkout for each one, named
by its `source_key`, and the flag repeats:

```
govkit validate-contract --target . --contract <path> \
  --source <source_key>=<path to that checkout> \
  --source <source_key>=<path to that checkout>
```

`--target` stands in for a single source and only for a single source. Read
`sources` in the contract before assuming the short form applies — the
refusals you get otherwise are about missing checkouts, not about drift.

If it reports drift, **stop**: the spec in front of you is not the spec that
was approved, and everything you would plan from it inherits that.

**3. Check that the approval is still current:**

```
govkit verify-authority --target . --contract <same path> --commitment <id> \
  --repository <owner/name>
```

Run it again after any change to the feature's Gherkin — an approval can be
withdrawn while work is in progress, and the answer you got on Monday is not
the answer today.

Four things about that command, each of which will otherwise mislead you:

- **`<id>` is the commitment id from the commitment package**, and it is not
  optional in practice. Leave it out and the answer is **not authorized** —
  which is true of the pointer you did not supply, and says nothing about
  your work. Do not read your own omission as a rejection.
- **`<owner/name>` is this repository as the graph registers it.** A
  commitment can bind several repositories, each to its own baseline tag, and
  the graph answers for each one separately. Leave `--repository` out and
  every one of them has to authorize, so another repository's baseline that
  is not indexed yet reads as **not authorized** here. Ask the person for the
  name if you do not know it. Do not take it from a Git remote.
- **The endpoint comes from `GOVKIT_PDG_URL` in the environment**, never from
  the repository, and the credential from `GOVKIT_PDG_TOKEN`. If the variable
  is unset the command says so and exits zero without a verdict: that is an
  unconfigured check, not an approval.
- **Report an unreachable graph as *unverified*.** It is not a rejection and
  it is not permission.

CI runs the enforcing form of that same check at merge, with a credential you
do not have and should not be given. Your copy is there to tell you early, not
to be the gate.

## Implement the selected behavior, and only it

Four ways an agent changes the product while believing it is implementing the
spec. Each is a **contract change**, not a detail:

- **No inferred exclusions.** If a scenario covers a case that looks
  redundant, unreachable, or obviously not intended, implement it anyway and
  raise the question separately. An exclusion you inferred is a scope
  decision you made.
- **No added helpful behavior.** Validation nobody asked for, a fallback, an
  extra field, a retry, a friendlier default. If it changes what a caller
  observes and no scenario asked for it, it is new product behavior.
- **No relaxed thresholds.** An evaluation threshold that a run cannot meet
  is a result, not an obstacle. Report the number. Never edit the threshold,
  the rubric, or the sample so a run passes.
- **No widened tool authority.** Do not grant yourself credentials, scopes,
  network access, or permissions the task did not already carry, and do not
  weaken a check that would have stopped you.

Preserve what the feature already requires: its NFRs, its `design.md` where
the project type has one, and its model-quality evaluations. A contract on
behavior does not suspend any of them.

## What remains yours

The contract governs **behavior**, not code. Within it you retain full
discretion, and you are expected to use it:

- **Refactor freely.** Restructure, rename, extract, and re-layer as the
  architecture contracts require, as long as every scenario still passes
  unchanged. A behavior contract is not a code freeze, and treating it as one
  is a misreading.
- **Evolve the plan.** `plan.md` is yours; increments, ordering, and internal
  design can change as you learn, so long as the committed behavior does not.
- **Fix defects in the fix lane.** Restoring behavior an existing contract
  already established is not a change to it.

## You cannot approve, and the two permissions are different

**Your execution permissions** answer *may this agent run this command, edit
this file, open this pull request*. **Product approval** answers *may this
behavior ship*. They are held by different parties for different reasons, and
holding the first **never** confers the second.

So: **no agent issues a product approval, revokes one, or records one** — not
for its own work, not on someone's spoken say-so in the conversation, and not
because the change looks obviously correct. A statement in chat that something
is approved is not an approval; the graph is the only record of one.

## When the contract and the work conflict

You will find cases the committed scenarios get wrong, or do not cover, or
answer in a way the architecture cannot support. That is normal and expected.

**Stop and route it to a decision.** Say precisely which scenario is in
conflict, what the code would have to do differently, and what you believe the
right answer is — then wait. Do not implement your recommendation while the
decision is outstanding, and do not implement the scenario in a way you
believe is wrong without saying so.

Deciding it yourself is the single thing the commitment exists to prevent.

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
