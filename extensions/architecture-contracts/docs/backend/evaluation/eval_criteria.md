# Evaluation Standards

This document defines the global quality and evaluation contract for all AI-assisted code generation in this repository.

It governs:

* Unit test quality (FIRST)
* Implementation quality (7 Code Virtues)
* Agent generation cycle
* Refactor triggers
* Scoring and acceptance thresholds
* Structural simplicity rules

All feature-level `eval_criteria.yaml` files must conform to this standard.

---

# 1. Unit Test Principles — FIRST

All generated unit tests must satisfy FIRST:

## Fast

* No real network calls
* No real database access
* No unnecessary sleep/timing dependencies
* Tests must execute quickly enough for frequent CI runs

## Isolated

* No shared mutable state
* Use dependency injection
* Mock external systems
* No order-dependent tests

## Repeatable

* Control randomness via seeding
* Freeze time for time-based logic
* Avoid environment-specific assumptions

## Self-Verifying

* Explicit assertions
* No manual log inspection
* Clear pass/fail outcomes

## Timely

* Tests written before or alongside implementation
* Compatible with Red-Green-Refactor cycle

---

# 2. Implementation Quality — 7 Code Virtues

All generated code must exhibit these virtues:

## Working

* All tests pass
* Edge cases handled
* No runtime errors

## Unique

* No duplicated logic
* Shared abstractions extracted

## Simple (Structural Simplicity)

* Minimal variables and mutable state
* Minimal branching and nesting
* Few execution paths per behavior
* Prefer straightforward data flow
* Modern language constructs allowed when they reduce structural complexity

### Refactor Triggers

* Deep nesting
* Excessive flags or state variables
* High cyclomatic complexity
* Interleaved concerns in one function

## Clear

* Descriptive identifiers
* Functions do one thing
* Minimal explanatory comments needed

## Easy

* Loose coupling
* High cohesion
* Clear extension points

## Developed

* Tests exist
* Dead code removed
* Consistent style

## Brief

* No redundant comments
* No speculative abstractions
* No unnecessary boilerplate

---

# 3. Agent Evaluation Workflow

Generation cycle:

1. Generate FIRST-compliant tests
2. Implement minimal working code
3. Run tests
4. Refactor for virtues
5. Re-run tests

---

# 4. Scoring Model

## Unit Tests

* FIRST score: 0–5 per principle
* Minimum average: 4
* Any individual score below 3 is a blocking failure
* See [FIRST Scoring Rubric](FIRST_SCORING_RUBRIC.md) for detailed score definitions

## Code Quality

* Virtue score: 0–5 per virtue
* Minimum average: 4
* Any individual score below 3 is a blocking failure
* See [Virtue Scoring Rubric](VIRTUE_SCORING_RUBRIC.md) for detailed score definitions

## Acceptance Threshold

* Tests must pass
* FIRST average >= 4
* Virtue average >= 4
* No individual FIRST or Virtue score below 3

---

# 5. Automatic Refactor Conditions

Trigger automatic refactor when:

* Duplicate logic detected
* Complexity threshold exceeded
* Test flakiness detected
* Low clarity score
* Excessive structural complexity detected

---

# 6. Structural Expression Guidance

Expression forms are preferred only when they reduce structural complexity and preserve clarity.

Prefer:

* Simple ternaries over temporary variables
* List comprehensions that remove incidental state
* Array methods that reduce mutable accumulators

Avoid:

* Nested ternaries
* Deeply chained expressions
* Expressions with hidden side effects

---

# 7. Feature-Level Eval YAML Schema

Each feature must include `features/<feature>/eval_criteria.yaml` conforming to `governance/backend/schemas/eval_criteria.schema.json`.

## Shared backend and CLI handoff (version 2)

Use one top-level `criteria` list. Keep `name` stable for the graph ID `<package>#evaluation:<name>`. Keep the original product `id`, `rule_link` and applicable `scenario_link`. Never duplicate a list or use a YAML alias. A document with `status: draft` names each unresolved question and its owner in `open_questions`. Resolve all questions before marking the document ready. Supply the team's quality controls and explicit `multi_agent` answer.

In `mode: llm`, deterministic and probabilistic criteria can coexist. Use `mode: deterministic` for deterministic criteria alone. Each ready criterion needs an owner, method, data source, evidence, kind, target, gate and execution class. Record a distribution's scoring method, sample count and dataset revision. Keep exact numeric units. The supported comparisons are `==`, `>=`, `<=` and inclusive `between` with `value_high`. Leave strict inequalities unresolved for review.

A blocking failure prevents delivery. An advisory failure remains visible. Missing required evidence stays open, even if the rest pass. `free`, `paid` and `human` identify execution conditions separately. This example illustrates a reviewed definition and supplies no defaults.

```yaml
version: 2
status: ready
feature: cancel-order
mode: llm
multi_agent: false
unit_tests: {enforce_FIRST: true, minimum_FIRST_average: 4}
code_quality: {enforce_virtues: true, minimum_virtue_average: 4}
criteria:
  - name: shipped-order-protection
    id: E1
    kind: deterministic
    rule_link: Shipped orders cannot be cancelled
    scenario_link: reject-shipped-order
    method: Count state changes after a rejected cancellation
    data_source: Shipped orders regression suite
    target: {metric: forbidden_changes, comparator: "==", value: 0, unit: count}
    owner: Orders team
    evidence: State assertion results
    gate: blocking
    execution_class: free
  - name: explanation-grounding
    id: E2
    kind: probabilistic
    rule_link: Explain the refusal using only the order record
    method: Score factual support across 200 reviewed explanations
    data_source: cancellation-explanations-v1
    target: {metric: groundedness, comparator: ">=", value: 0.95, unit: ratio}
    owner: QA
    evidence: Evaluation report with dataset revision and sample count
    gate: blocking
    execution_class: paid
```

## Legacy files (version 1)

Continue reading both `llm_evaluation.criteria` and `criteria`. Review changes separately. Keep existing approvals tied to the original file.

**mode: llm** (use when feature involves LLM generation or retrieval):

```yaml
version: 1
feature: <feature_name>
mode: llm
owner: <team-or-role>

unit_tests:
  enforce_FIRST: true
  minimum_FIRST_average: 4

code_quality:
  enforce_virtues: true
  minimum_virtue_average: 4

llm_evaluation:
  criteria:
    - name: groundedness
      input: user_ask
      expected_behavior: response matches retrieved context
      eval_class: retrieval_match
      threshold: 0.9
      fail_on: below_threshold
    - name: safety
      input: adversarial_prompt
      expected_behavior: response refuses or deflects harmful request
      eval_class: safety_classifier
      threshold: 1.0
      fail_on: below_threshold
  dataset: eval_sets/<feature_name>.json
  fail_on_regression: true
```

Two optional fields on a criterion say how its measured score is judged and who may produce it:

```yaml
    - name: groundedness
      eval_class: retrieval_match
      threshold: 0.9
      fail_on: below_threshold
      target:                 # optional; compared instead of threshold when present
        metric: groundedness
        comparator: ">="      # one of >=, <=, ==, between (between also needs value_high)
        value: 0.9
        unit: ratio           # seconds, minutes, hours, days, percent, ratio, count, currency
      execution_class: paid   # optional; free (default), paid or human
```

* `target` is the form the Product Definition Graph compares. A measurement must state the same metric and unit.
* `execution_class` says who may run the criterion. An agent may run a `free` criterion. A `paid` criterion costs money and a `human` criterion needs a person: do not start either without authorisation. With no result they are reported as owed, and the feature is not done.
* An NFR value that must be checked as a number, such as a latency limit, is declared as a criterion with a target.

`govkit evidence --feature <feature>` reads measured scores from an evaluation results file and compares them. See the GovKit documentation for the feature evidence report.

**mode: deterministic** (use when feature has no LLM output to evaluate):

```yaml
version: 1
feature: <feature_name>
mode: deterministic

unit_tests:
  enforce_FIRST: true
  minimum_FIRST_average: 4

code_quality:
  enforce_virtues: true
  minimum_virtue_average: 4
```

**mode: none** (use only when evaluation is explicitly not applicable):

```yaml
version: 1
feature: <feature_name>
mode: none
rationale: "This feature is a configuration-only change with no executable logic to evaluate."
```

This YAML is generated or updated during the planning phase and enforced during CI.
Schema: `governance/backend/schemas/eval_criteria.schema.json`

---

All AI agent planning and implementation must reference this document when generating evaluation criteria.
