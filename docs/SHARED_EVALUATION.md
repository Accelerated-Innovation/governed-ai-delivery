# Shared evaluation criteria

Version 2 is a backend and CLI handoff between the specification plugin, GovKit CLI and the Product Definition Graph. A product manager can draft it offline. Engineering takes the reviewed `eval_criteria.yaml` into `features/<package>/` unchanged. The installed GovKit and CI templates must support this version before a team switches its default. UI and data projects keep their own schemas.

[Schema](../governance/backend/schemas/eval_criteria.schema.json) · [Fixture revision evaluation-v2.1](../governance/fixtures/evaluation-v2/expected.json) · [Evidence reports](EVIDENCE_REPORT.md)

## Choose an example

| Example | Question | Expected result |
|---|---|---|
| [Draft](../governance/fixtures/evaluation-v2/draft.yaml) | Who decides the missing threshold? | QA owns the question. Execution stays blocked. |
| [Deterministic](../governance/fixtures/evaluation-v2/deterministic.yaml) | Did a shipped order change state? | Zero changes passes. One fails. |
| [Probabilistic](../governance/fixtures/evaluation-v2/probabilistic.yaml) | Are explanations grounded in the order? | A ratio of 0.95 meets the target. 0.94 fails. |
| [Mixed](../governance/fixtures/evaluation-v2/mixed.yaml) | Did the API protect the order and explain the rejection? | Both results must pass independently. |

These numbers illustrate the contract. A project supplies its own decisions.

## From draft to handoff

1. Use `version: 2`, `status: draft`, `mode` and one `criteria` list. Record missing decisions as `open_questions` with a question and owner. A draft can have an empty list. Give each known entry a stable name and owner.
2. Keep the graph identity `<package>#evaluation:<name>` stable. Preserve the product `id`, rule and applicable scenario links. Names and product IDs must each be unique in the file. The revision of **every** criterion is the SHA-256 of the original file bytes.
3. Choose `mode: deterministic` for deterministic tests or `mode: llm` when model behavior is involved. A model feature can also have deterministic checks. Record each entry's `kind`, `method`, `data_source`, `target`, `evidence`, `owner` and `rule_link`. Include the scorer, sample count and dataset revision for a distribution. Add `tool`, `eval_class` and `tags` where applicable.
4. Decide each `gate` independently of `execution_class`. Blocking failures prevent delivery. Advisory outcomes stay in the report and counts. Missing blocking evidence is unresolved, with `missing` for free checks and `owed` for paid or human checks. GovKit starts no evaluation.
5. Confirm the team's `multi_agent` answer, unit test and code quality settings. Resolve all questions and remove `open_questions` before setting `status: ready`. Review the entire file and validate it before indexing or execution. A valid definition establishes neither approval nor a measured result.

## Exact targets

A target binds a metric, comparator, value and unit. Measurements must use the same metric and unit. Supported units are seconds, minutes, hours, days, percent, ratio, count and currency. Supported comparators are `>=`, `<=`, `==` and inclusive `between` with ordered bounds `value` and `value_high`. A strict target such as `< 3 seconds` excludes exactly three seconds. Preserve it verbatim as an unresolved question. The current graph cannot compare it, so readiness must stop. Do not round it, convert it to a normalized score or substitute `<=`.

## Older packages

Continue reading version 1 `llm_evaluation.criteria` and `criteria` with their existing execution and threshold rules. Keep `mode: none` with a rationale in version 1 for features without evaluation. Legacy AIPOS files can mirror `evaluation_criteria` with a YAML alias. Review the source in AIPOS and propose a separate file with one entry per expectation. GovKit rejects aliases, duplicate keys and ambiguous identities. Never overwrite the approved source or carry approval over a behavior change.

For example, after the owner confirms the metric and unit, E2's old `pass_threshold: ">= 0.95"` can become `target: {metric: groundedness, comparator: ">=", value: 0.95, unit: ratio}`. Preserve the graph name and E2 reference. Confirm the gate and execution class independently, then review the diff and establish a new revision.

## Reproduce the contract checks

Run `python -m pytest tests/test_shared_evaluation.py` in the GovKit CLI and specification plugin repositories, and `python -m pytest tests/unit/engine/test_shared_evaluation.py` in discovery-engine. Each repository carries the same fixture bytes and expected results. When changing the contract, review the schema and [semantic validator](../cli/evaluation_contract.py) together, assign a new fixture revision, regenerate the hashes, and refresh the downstream pins. Keep the specification plugin usable offline.
