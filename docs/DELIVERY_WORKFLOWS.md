# Feature and defect workflows

Both [delivery presets](GUIDED_SETUP.md) support feature and defect scaffolding.
Engineering can also use [request planning](REQUEST_WORKFLOWS.md) to assess
scope and [change conformance](CHANGE_CONFORMANCE.md) to check a change.

## Bring a reviewed feature

1. **Draft.** Product can use [the GovKit specification plugin](https://github.com/Accelerated-Innovation/govkit-spec-plugins#install)
   on a host supported by that plugin, with a plain brief. No separate discovery tools or GovKit CLI installation are required. Use
   [govkit-feature-create](https://github.com/Accelerated-Innovation/govkit-spec-plugins/blob/main/plugins/govkit-specs/skills/govkit-feature-create/SKILL.md)
   with the opportunity or brief. Capture rules, examples and measurable constraints.
2. **Refine.** Product, QA and Engineering use
   [govkit-feature-refine](https://github.com/Accelerated-Innovation/govkit-spec-plugins/blob/main/plugins/govkit-specs/skills/govkit-feature-refine/SKILL.md)
   on the existing draft. Bring open product decisions back to their owner.
   Product approval remains with the accountable person.
3. **Hand over.** Place the reviewed package under `features/<key>/`. Preserve
   `feature_source.md`, `acceptance.feature`, `nfrs.md` and `eval_criteria.yaml`,
   including source references, scenario IDs, approved criteria and baseline bindings.
   A source-only stub is incomplete. Skip `govkit init` for an existing directory.
   Agree on missing execution details, criteria or constraints before full validation.
4. **Check readiness.** Run
   [govkit-feature-readiness](https://github.com/Accelerated-Innovation/govkit-spec-plugins/blob/main/plugins/govkit-specs/skills/govkit-feature-readiness/SKILL.md)
   against the repository. It reports whether the package is ready and,
   separately, whether a recorded approval still holds. Stop on blockers. A
   ready package is not an approval.
5. **Deliver.** Engineering runs [architecture preflight](#step-4-run-architecture-preflight)
   and applicable GenAI preflight, then produces `architecture_preflight.md` and
   `plan.md`. Add UI design artifacts where applicable and `agent_topology.md` for
   `multi_agent: true`. Return behavior changes to Product for review.

A brief and local files are enough for a draft. If you are handed a recorded
decision, preserve its approved scope and exclusions. Verify the current
decision and authorization for each repository before claiming approval.
An offline handoff remains unconfirmed. A commitment does not show
that the package is ready to build from.

### Two handoff examples

- **Deterministic cancellation** on either preset. A Gherkin scenario says a
  shipped order cannot be cancelled. Give the scenario a stable ID. Bind a
  test to it that asserts rejection and the exact unchanged order state.
- **Cancellation with a generated explanation** on `genai`. Keep the previous
  test. Add a separate probabilistic criterion to the same `eval_criteria.yaml`.
  For example, require at least 95% correct refusal explanations across 200
  reviewed cases. Record the dataset revision, scorer, count, observed score,
  threshold, report and owner. These values illustrate a product decision.

Use the [shared evaluation contract](SHARED_EVALUATION.md) for mixed backend
evidence. Confirm compatible specification and graph readers before adopting version 2.
Keep approved version 1 files until a reviewed conversion. Follow each project
type's schema. Choose the feature mode from its behavior. If `llm-evaluation`
or a contract is missing, review the profile change before proceeding. Inspect
contract roots with `govkit extension list --installed --target .`.
Report each required or advisory result separately. A passing average cannot
excuse an invalid state transition. Passing unit tests cannot establish model
quality. Missing required evidence remains unresolved. Validation checks the
criteria file. Run and record the tests and evaluations separately, following
the team's rules for paid or human assessment.

## The feature lifecycle

Once govkit is installed and calibrated, here is how you interact with the agent to deliver a feature. This lifecycle applies to **every feature**, regardless of project type. The commands below use Claude Code; see [Agent command equivalents](#agent-command-equivalents) for Copilot, Codex, Devin and Grok Build desktop.

### Step 1: Create a feature folder

Use this step only for a new feature folder.

```bash
govkit init my_feature --target .
```

Or specify the starter type explicitly:

```bash
govkit init my_feature --starter backend --target .
```

The command reads the verified profile or existing legacy configuration.
UI starters add design artifacts. Review the starter criteria against actual
behavior and the applicable schema. Preserve any reviewed criteria supplied
by Product.

### Step 2: Write your acceptance criteria

Edit `features/my_feature/acceptance.feature` with your Gherkin scenarios:

- Write happy path and failure/edge case scenarios
- Tag NFR scenarios with `@nfr-performance`, `@nfr-security`, etc.
- Tag E2E scenarios with `@e2e` (UI projects)
- Add `@contract` scenarios if the feature produces shared artifacts

### Step 3: Complete your NFRs

Edit `features/my_feature/nfrs.md` — replace every TBD entry with concrete requirements. The agent will refuse to proceed if any TBD entries remain.

### Step 4: Run architecture preflight

Ask the agent to validate your feature against the architecture contracts with `/govkit-architecture-preflight my_feature`. The agent produces `architecture_preflight.md` covering boundary analysis, security impact, evaluation impact, and whether an ADR is needed. If an ADR is required, create it next with `/govkit-adr-author my_feature`.

### Step 5: Generate the plan

Ask the agent to create the implementation plan with `/govkit-spec-planning my_feature`. The agent generates `plan.md` and proposes missing evaluation details for review. Keep existing approved criteria unchanged. The plan includes:

- Increments with deliverables and tests
- An **Evaluation Compliance Summary** predicting FIRST and 7 Virtue scores
- Each increment sized as a single committable unit (~300 lines)

Forecasts are advisory. Check each required result against recorded evidence.

### Step 6: Review the implementation plan

Ask the agent to break the plan into a detailed task checklist with `/govkit-implementation-plan my_feature`. Review and approve before implementation begins.

### Step 7: Implement incrementally

Work through the plan one increment at a time. For each increment:

1. The agent writes production code respecting architecture boundaries
2. The agent writes tests (unit, integration, contract as needed)
3. You review and commit: `feat(my_feature): increment 1 — <name>`
4. Move to the next increment

**Do not skip increments or combine multiple increments into one commit.**

### Step 8: Push and merge

Open a PR — or ask the agent to author and open it with `/govkit-pr-author`,
which writes a PR body carrying the lane, the governing artifacts, and the
evidence of what was actually run. CI gates automatically run:

- Schema validation of `eval_criteria.yaml`
- FIRST and 7 Virtue prediction completeness
- Unit, component, and E2E tests
- Architecture boundary enforcement
- Security scan and quality gates
- Accessibility checks (UI projects)

All gates must pass before merge.

### Agent command equivalents

Use the command for your agent at each step of the feature lifecycle.

| Step | Claude Code | Copilot | Codex | Grok Build (formerly Cursor), desktop app only | Devin |
|---|---|---|---|---|---|
| Architecture preflight | `/govkit-architecture-preflight my_feature` | `/govkit-architecture-preflight` | `$govkit-architecture-preflight my_feature` | `/govkit-architecture-preflight my_feature` | `@skills:govkit-architecture-preflight my_feature` |
| Author ADR | `/govkit-adr-author my_feature` | `/govkit-adr-author` | `$govkit-adr-author my_feature` | `/govkit-adr-author my_feature` | `@skills:govkit-adr-author my_feature` |
| Spec planning | `/govkit-spec-planning my_feature` | `/govkit-spec-planning` | `$govkit-spec-planning my_feature` | `/govkit-spec-planning my_feature` | `@skills:govkit-spec-planning my_feature` |
| Implementation plan | `/govkit-implementation-plan my_feature` | `/govkit-implementation-plan` | `$govkit-implementation-plan my_feature` | `/govkit-implementation-plan my_feature` | `@skills:govkit-implementation-plan my_feature` |
| Author and open the PR | `/govkit-pr-author` | `/govkit-pr-author` | `$govkit-pr-author` | `/govkit-pr-author` | `@skills:govkit-pr-author` |

In Devin, check the [connected repository and CI safeguards](GUIDED_SETUP.md#devin). Type the full command even if the picker shows no match. Confirm the invoked skill and the rules for your target component in the activity trace before relying on scripted edits.

Copilot infers the feature from context. Codex uses a `$` prefix. In Grok Build, use the desktop slash menu. The Terminal UI is unverified. See [setup and CI safeguards](GUIDED_SETUP.md#grok-build-desktop).

---

## The defect lifecycle

Not every change is a feature. A bug fix that **restores behavior something
already established** carries one record instead of five artifacts.

The distinction is not size — it is whether the behavior was already specified.
A three-line change that introduces a capability is a feature; a hundred-line
change that makes the code finally do what the contract always said is a defect.

### Step 1: Confirm it qualifies

All four must hold. If any fails, use the feature lifecycle above instead — and,
where the contract requires one, an ADR.

| # | Condition | How it is checked |
|---|---|---|
| 1 | Restores behavior an existing requirement, contract, ADR, or spec established | You declare it; `govkit validate` requires the cited source to resolve |
| 2 | Includes a reproduction or regression test | `validate` requires the test path to resolve; CI requires the diff to carry one |
| 3 | Introduces no new intended behavior | You declare it |
| 4 | Does not change architecture, security/auth, data handling, public contracts, NFRs, or cross-service ownership | Declared per area, and contradicted from the changed paths where govkit owns the namespace |

### Step 2: Write the failing test

Reproduce the defect first. A fix whose test never failed has not been shown to
fix anything.

### Step 3: Scaffold the record

```bash
govkit fix init task-filter-reset --target .
```

Then complete `fixes/task-filter-reset/fix.yaml`. Ask the agent for help with
`/govkit-fix-record`.

### Step 4: Fix, validate, and open the PR

```bash
govkit validate --target .
```

**Be clear about what this buys.** Conditions 1 and 3 are declarations the
tooling cannot verify — `validate` checks that your cited source resolves, not
that it says what you claim. The record makes those claims explicit and narrow
so a reviewer can check them in seconds. That is a real gain over five documents
of prose, and it is not the same thing as proof.

### Closing the code-only gap

`govkit validate` iterates artifacts that already exist, so a PR that changes
source and creates none passes it untouched. `ci/*/fix-lane-gate.yml` is the
only gate that can see that, because it is the only one with the diff. It is
**inactive until you set `SOURCE_PATHS`** in the workflow, so a fresh install
stays green — see [ci/README.md](../ci/README.md).

---

## Driving an autonomous agent against a governed repo

An agent cannot tell you whether its own run succeeded, and neither can its exit
code: a headless `claude -p` returns success whether it fixed the defect,
correctly refused it, or stopped at a gate only a human can clear. `govkit
verdict` derives the answer from the working tree, the diff and the gates —
the same move `govkit evidence` makes for quality.

```bash
govkit verdict --target . --source-roots "src/" --test-command "pytest -q"
```

| Exit | Verdict | What the harness does |
|---|---|---|
| `0` | **FIXED** | commit and open the PR |
| `1` | **REJECTED** | no PR, and no blind retry — a human reads the report |
| `2` | **REFUSED** | the agent declined and left no trace. **A success** — no PR, no retry |
| `3` | **BLOCKED** | stopped at a human gate (an ADR, an ambiguous root cause). Escalate |

Two of the gates exist because real runs failed them. **`red-before-green`**
reverts the source, keeps the new tests, and requires a failure — every agent
run asserts a red-green cycle in its summary, and this is what checks it.
**`citation-predates-fix`** rejects a run that edited the source it cites as
`expectation.source`: recovering a deleted contract and citing it manufactures
the run's own eligibility, and passes every other gate.

**Treat REFUSED as success.** Coding a refusal as failure is what invites a
retry loop, and a retry loop against a gate the agent cannot honestly clear is
the pressure that produces self-certification.

## ADR approval is derived, not typed

The governance rules gate implementation on an ADR being `Accepted`. That was a
word someone typed into a markdown file, and nothing read it.

`Accepted` is now a **derived state**: true because an approver named in
`governance/approval_policy.yaml` submitted an approving review of the commit
carrying the decision. Three things make that real:

- **The policy** — `governance/approval_policy.yaml` names which platform
  logins hold the Approver role. `AUTHORITY_AND_APPROVAL_CONTRACT.md` is
  explicit that *a reviewer does not gain approval authority*, so a review only
  becomes an approval once a policy says that identity may give one. Ships with
  a `YOUR_APPROVER_LOGIN` sentinel; edit it before the gate can pass.
- **The gate** — `ci/*/adr-approval-gate.yml` checks every ADR changed in a PR
  that claims `Accepted`, and **fails closed** if the policy names no approver.
- **The author** — the `adr-author` skill writes `Proposed` and stops. Without
  that, the record still says whatever the agent typed and the gate is cleanup
  after the fact.

`govkit validate` covers what the working tree can see: that the policy is
well-formed and resolvable, and which ADRs claim `Accepted` with no approval
record. It warns rather than fails — an ADR merged before you adopted this keeps
its status, and no upgrade turns it into a merge blocker retroactively.

**govkit verifies; the platform enforces.** Make `adr-approval-check` a required
status check and add a CODEOWNERS entry for `docs/*/architecture/ADR/`, or the
proof is advisory. Setup and the honest limits are in
[ci/README.md](../ci/README.md).

## Multi-Repository Features

If your feature spans multiple repositories (e.g., Auth Service + Client SDK + API Gateway), see:

- [CROSS_REPO_FEATURES.md](CROSS_REPO_FEATURES.md) — Complete guide to planning, implementing, and testing features across repos
- [REPO_SCOPE_ANALYSIS_GUIDANCE.md](REPO_SCOPE_ANALYSIS_GUIDANCE.md) — How to declare repo ownership in your feature spec
- `features/example-jwt-unification/` — Worked example of a 3-repo JWT authentication feature

The key principle: **Every feature must declare which repositories own which parts.** This prevents agents from writing code in the wrong repo.

### Multi-Repo FAQ

**Q: My feature needs changes in Auth Service, API Gateway, and Frontend. Where do I document this?**
A: In the primary owner repo's `features/<feature>/nfrs.md`, add a "Repository Scope" section with a table listing each repo, owner team, modules, and contracts. See [CROSS_REPO_FEATURES.md#repository-ownership-table](CROSS_REPO_FEATURES.md#repository-ownership-table).

**Q: Can we implement the feature in just one repo and copy code to the others later?**
A: No — this violates ownership and creates duplication. Each repo implements its own portion against the shared contract. See [CROSS_REPO_FEATURES.md#common-pitfalls](CROSS_REPO_FEATURES.md#common-pitfalls).

**Q: Should we wait for Repo A to finish before Repo B starts?**
A: No. Each repo implements in parallel using mocks for external dependencies. Only the final integration tests (after all repos merge) verify cross-repo contracts. See [the implementation stage](CROSS_REPO_FEATURES.md#2-implementation-stage-parallel).

**Q: How do we test a feature that depends on another repo's code?**
A: Each repo has unit tests (mocking externals) and contract tests (verifying its own implementation). After all repos merge to main, run integration tests to verify end-to-end behavior. See [CROSS_REPO_FEATURES.md#testing-strategy](CROSS_REPO_FEATURES.md#testing-strategy).

**Q: What if the repos have deployment dependencies (one must be live before the other)?**
A: Document the order in your `nfrs.md` "Key Cross-Repo Contracts" section. Ideally, design contracts to be backward-compatible so deployment order is flexible. See [the integration stage](CROSS_REPO_FEATURES.md#3-integration-stage-sequential).
