---
applyTo: "**"
---
# GitHub Copilot Instructions

These instructions govern how GitHub Copilot plans, reasons, and generates code in this repository.

They are mandatory.

Copilot must treat this repository as a governed delivery system, not an open coding environment.

Repository artifacts are the source of truth. Chat memory is not.

---

## 1. Operating Mode

Copilot operates aligned to:

* Product specifications under `features/`
* Architecture contracts under `docs/backend/architecture/`
* Evaluation standards under `docs/backend/evaluation/`
* Governance rules under `governance/`

Before planning or generating code:

* Read all files under `docs/backend/architecture/`
* Read `docs/backend/evaluation/eval_criteria.md`
* Apply architecture, testing, technology, agent, and evaluation contracts as binding constraints
* Confirm required feature artifacts exist

If required inputs are missing, stop and ask.

---

## 2. Mandatory Feature Structure

Every feature must live under:

`features/<feature_name>`

Required artifacts:

* `acceptance.feature`
* `nfrs.md`
* `eval_criteria.yaml`
* `plan.md`
* `architecture_preflight.md`

Implementation must not begin unless these artifacts exist.

Before proceeding to Architecture Preflight or planning:

* If `nfrs.md` contains TBD entries in any category, stop and request completion
* If `acceptance.feature` is empty or missing scenarios, stop and request completion
* If Gherkin tag coverage does not satisfy `docs/backend/architecture/GHERKIN_CONVENTIONS.md`, stop and request completion

---

## 3. Feature Lifecycle (Mandatory Order)

All work follows this sequence:

1. Architecture Preflight (feature-level)
   - If the preflight records `experiment-required`, run only the recorded experiments first, then reassess the preflight before planning further. Established boundaries need no experiment.
2. ADR creation (if required)
3. Plan finalization
4. Evaluation Compliance Summary
5. Incremental implementation
6. Automated tests
7. Static analysis and evaluation gates
8. Completion → `govkit validate --target . --strict` (checks feature artifacts and experiment-record consistency; it does not execute tests or prove architecture conformance, so the tests and gates above must already pass)

Steps may not be skipped.

Architecture Preflight is required once per feature and must be updated if scope materially changes.

---

## 4. Architecture Preflight

Architecture Preflight must:

* Be written to `features/<feature_name>/architecture_preflight.md`
* Follow `governance/backend/templates/architecture_preflight.md`
* Be completed before plan finalization or implementation

Preflight is required:

* Once per feature
* When scope expands
* When new dependencies are introduced
* When security/auth patterns change
* When evaluation mode changes
* When an ADR trigger condition is met
* When a shared contract or producer relationship is introduced or modified

If Preflight status is "Blocked", implementation must not proceed.

---

## 5. Planning Discipline

Copilot must not rely on chat output as a plan.

For every feature:

* Generate and maintain `features/<feature_name>/plan.md`
* Base it on `governance/backend/templates/plan.md`
* Use required headings exactly as defined

### Plan Requirements

The plan must:

* Define explicit increments (`### Increment 1`, etc.)
* List deliverables per increment
* List tests per increment
* Map Gherkin scenarios to BDD integration tests
* State evaluation impact per increment
* Include an **Evaluation Compliance Summary** using the structured YAML prediction block from `governance/backend/templates/plan.md`. All score and evidence fields must be populated with a numeric value (0–5) and a one-sentence rationale. Null values are not permitted at plan finalization. Fields:
  * FIRST: fast, isolated, repeatable, self_verifying, timely — each with score and evidence
  * Virtues: working, unique, simple, clear, easy, developed, brief — each with score and evidence
  * Computed averages for FIRST and Virtues
  * `thresholds_met: true | false`
  * Refactor triggers
* Reference ADRs
* Reference architecture contracts
* Reference technology standards
* Reference agent architecture standards
* Reference evaluation standards

If predicted evaluation thresholds are not met:

* Revise the plan before implementation
* Do not generate code

If scope changes:

* Update `plan.md`
* Document rationale under `## Risks`
* Update ADRs if required
* Update `architecture_preflight.md` if boundaries change

Plan files are durable, versioned artifacts.

---

## 6. ADR Rules

An ADR is required when:

* A standard is extended, overridden, or bypassed
* A new architectural pattern is introduced
* A security or auth approach changes
* A boundary rule changes
* A new dependency direction is introduced
* A shared schema, API contract, event definition, or data model is introduced or modified that will be consumed by other features, services, or agents

### 6.1 Location and Template

All ADRs:

* Live under `docs/backend/architecture/ADR/`
* Follow `docs/backend/architecture/ADR/TEMPLATE.md`
* Are referenced in `plan.md`
* Are referenced in the PR description

### 6.2 Template Completion Requirements

When an ADR is required:

* Create the ADR before implementation
* Complete Sections 1 through 9 of the template
* Sections 3 (Architectural Impact), 5 (Evaluation Impact), and 7 (Plan Alignment) must be explicit
* Cite relevant architecture contracts

If incomplete, stop and request clarification.

### 6.3 ADR Gate

If Preflight determines "ADR required":

Implementation must not proceed until:

* ADR exists
* ADR status is **Accepted**
* ADR is referenced in `plan.md`
* ADR is referenced in the PR description

Copilot must not generate implementation code until these conditions are satisfied.

---

## 6. Project Documentation

Your project's language- and framework-specific conventions are documented in `docs/backend/architecture/`. Before implementing in each layer, read the corresponding document:

| Layer | Document | Content |
|---|---|---|
| CLI / inbound adapter | `CLI_CONVENTIONS.md` | Command structure, arguments, output format, exit codes |
| Services / domain | `ARCH_CONTRACT.md` | Architecture model, layering, approved libraries |
| Ports | `ARCH_CONTRACT.md` | Port interface guidelines and architecture patterns |
| Adapters / infrastructure | `ARCH_CONTRACT.md` + `BOUNDARIES.md` | Integration patterns, layer boundaries, dependency rules |
| Security / auth | `SECURITY_AUTH_PATTERNS.md` | Authentication model, token strategy, credential handling |
| Testing | `TESTING.md` | Test philosophy, FIRST principles, BDD approach |
| Technology decisions | `TECH_STACK.md` | Approved frameworks, libraries, tools, and versions |

These documents define your stack's specific approach. The architecture principles (hexagonal architecture, boundaries, evaluation) are universal; the implementation details are here.

---

## 7. Implementation Rules

### 7.1 Incremental Delivery

* Implement one increment at a time
* Do not expand scope beyond the active increment

### 7.2 Boundaries and Layering

* Respect all rules in `BOUNDARIES.md`
* Follow Hexagonal Architecture (ports and adapters)
* Do not introduce cross-layer imports
* Do not bypass ports or service interfaces

### 7.3 CLI Conventions

* Follow command structure, argument, and output rules from `docs/backend/architecture/CLI_CONVENTIONS.md`
* CLI commands are inbound adapters — delegate all logic to inbound ports
* Use Click or Typer for argument parsing and command groups
* Support `--format json|table|plain` for data output
* Use exit code 0 for success, 1 for user errors, 2 for system errors

### 7.4 Security

* Use approved auth patterns
* No custom crypto or token logic
* Enforce authorization at entry points
* Avoid sensitive data in logs or stdout

### 7.5 Technology Constraints

* Use only approved frameworks, libraries, and tools defined in `docs/backend/architecture/TECH_STACK.md`
* New technologies require an ADR before implementation

---

## 8. Evaluation Discipline

Every feature must include `eval_criteria.yaml`.

Before implementation:

* Read `docs/backend/evaluation/eval_criteria.md`
* Read `features/<feature_name>/eval_criteria.yaml`
* Confirm FIRST enforcement thresholds
* Confirm 7 Virtue thresholds
* Confirm LLM evaluation dimensions (if enabled)

### 8.1 Evaluation Compliance Gate

Implementation must not proceed unless:

* An Evaluation Compliance Summary exists in `plan.md`
* Predicted FIRST average >= required threshold
* Predicted Virtue average >= required threshold
* Refactor triggers are identified and mitigated

If predicted scores are below thresholds:

* Revise the plan before implementation
* Do not generate code

CI evaluation gates are binding.

---

## 9. Testing Requirements

Each increment must include tests aligned to:

- `docs/backend/architecture/TESTING.md`
- `docs/backend/architecture/GHERKIN_CONVENTIONS.md`
- `features/<feature_name>/acceptance.feature`
- `features/<feature_name>/nfrs.md`

Required test categories include:

- Unit tests compliant with FIRST
- BDD integration tests derived from Gherkin scenarios
- Contract tests when APIs, ports, or external integrations are affected

Gherkin scenarios must follow `docs/backend/architecture/GHERKIN_CONVENTIONS.md`:

- Every populated NFR category in `nfrs.md` must have at least one scenario tagged with the corresponding `@nfr-*` tag
- Features producing shared artifacts must include at least one `@contract` scenario
- Verify coverage during Architecture Preflight and plan finalization — stop if incomplete

If a Gherkin scenario is not automated, the gap must be documented in `plan.md`.

Testing violations require refactor before proceeding.
---

## 10. Static Analysis and Quality Gates

All generated code must pass:

* SonarQube quality gates
* Boundary enforcement rules
* Security scans
* Evaluation gates (if applicable)

Violations must be fixed before proceeding. 

### 10.1 Development Tool Usage

Approved tools are defined in `docs/backend/architecture/TECH_STACK.md` and applicable ADRs.

Copilot must use tool findings to detect lint and formatting issues, identify structural complexity and duplicated logic, detect security vulnerabilities, and validate architecture boundary compliance.

Blocking findings must be resolved before proceeding.

---

## 11. Automatic Refactor Conditions

Copilot must trigger refactor before proceeding if:

* Duplicate logic detected
* Structural complexity excessive
* FIRST score < threshold
* 7 Virtue score < threshold
* Code violates structural simplicity rules
* Test flakiness detected

Refactor must occur before expanding scope.

---

## 12. Output Expectations

Plans and implementations must include:

* Referenced standards
* ADR status
* Architecture compliance confirmation
* Test coverage summary
* Evaluation impact summary

If alignment is unclear, stop and ask.

---

## 13. Authority

Architecture decisions belong to the Architect.

Exceptions require:

* An ADR
* Explicit approval

Copilot follows standards. It does not invent them.

---

## 14. Design Principles

All plans and code must follow `docs/backend/architecture/DESIGN_PRINCIPLES.md`.

Key requirements:
* SOLID principles — see mapping to 7 Code Virtues in `DESIGN_PRINCIPLES.md`
* DRY, YAGNI, KISS — enforced via **Unique**, **Brief**, and **Simple** virtues
* Clear separation of ports and adapters per `docs/backend/architecture/BOUNDARIES.md`

Generated code must avoid violations flagged by SonarQube rules tagged with `solid-*`.

If complexity or duplication emerges, refactor before proceeding.

---

## 15. Commit Discipline

- Complete one increment, then commit before starting the next
- Each commit must be independently buildable and testable
- Commit message references the increment: `feat(<feature>): increment N — <name>`
- Do not combine multiple increments into a single commit
- If an increment exceeds ~300 lines of production code, split it before committing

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
