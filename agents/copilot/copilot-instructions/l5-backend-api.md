---
applyTo: "**"
---
# GitHub Copilot Instructions — Level 5 GenAI Operations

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

* Find installed extensions with `govkit extension list --installed --target .`, which prints each extension root: `extensions/<id>/` (legacy) or `.govkit/packs/<id>/<digest>/` (declarative). Read a path written as `extensions/<id>/<path>` under that root. Stop if the listing reports a conflict or exits non-zero
* If the feature calls language models (`mode: llm`), confirm `llm-application` is installed. If it is missing, stop and request `govkit extension add llm-application --target .`
* Read all files under `docs/backend/architecture/`
* Read `docs/backend/evaluation/eval_criteria.md`
* For a feature that calls language models, read the contract sets declared by the `llm-application` manifest under its installed root
* If the feature uses governed runtime skills, an adaptive agent loop, or their control boundaries, including a single agent with fixed skills, read `extensions/skill-oriented-agent-architecture/docs/backend/architecture/SKILL_ORIENTED_AGENT_ARCHITECTURE.md` and the applicable runtime, authority, resilience, and completion contracts. Agent count does not decide this. If the extension is missing, stop and request `govkit extension add skill-oriented-agent-architecture --target .`
* Multi-agent topology (`agent_topology.md`) applies only when `eval_criteria.yaml` declares `multi_agent: true`; such a feature also needs the SOAA contracts above
* Confirm required feature artifacts exist

If required inputs are missing, stop and ask.

---

## 2. Mandatory Feature Structure

Required artifacts:

* `acceptance.feature`
* `nfrs.md` (including LLM Latency, LLM Cost, LLM Fallback, LLM Safety)
* `eval_criteria.yaml` (with configured quality/adversarial/retrieval evaluators criteria for mode: llm)
* `plan.md` (with model gateway, Guardrails, and extended evaluation_prediction)
* `architecture_preflight.md` (sections 1-9 standard + sections 10-14 GenAI)

Implementation must not begin unless all artifacts exist and are complete.

---

## 3. Feature Lifecycle (Mandatory Order)

0. **Multi-agent features only (`multi_agent: true`):** run `/govkit-multi-agent-design` before architecture preflight to produce `agent_topology.md`
1. Architecture Preflight
   - If the preflight records `experiment-required`, run only the recorded experiments first, then reassess the preflight before planning further. Established boundaries need no experiment.
2. GenAI Preflight (if mode: llm; L5 model validation)
3. ADR creation (if required)
4. Plan finalization
5. Evaluation Suite Planning (if mode: llm; configured quality/adversarial/retrieval evaluators)
6. Evaluation Compliance Summary
7. Incremental implementation
8. Automated tests (unit + LLM evaluation)
9. Static analysis and evaluation gates
10. Completion → `govkit validate --target . --strict` (checks feature artifacts and experiment-record consistency; it does not execute tests or prove architecture conformance, so the tests and gates above must already pass)

Steps may not be skipped.

---

## 4. GenAI Contracts (Level 5)

All LLM features must comply with:

* **model gateway:** the configured model gateway is the sole gateway — no direct provider SDK calls
* **Observability:** model telemetry uses the observability port and approved adapters — via ObservabilityPort
* **Guardrails:** declared input, context, output, and tool-call controls — via GuardrailPort
* **Evaluation:** versioned criteria use the configured evaluator adapters — in tests/eval/

---

## 5. Project Documentation

Your project's language- and framework-specific conventions are documented in `docs/backend/architecture/`. Before implementing, read the relevant documents:

| Aspect | Document | Content |
|---|---|---|
| API / inbound adapter | `API_CONVENTIONS.md` | Routing, request/response, authentication, error mapping |
| Services / domain | `ARCH_CONTRACT.md` | Architecture model, layering, approved libraries |
| LLM gateway | `LLM_GATEWAY_CONTRACT.md` | provider-neutral port, logical routing, resilience, and budgets |
| Guardrails / safety | `MODEL_GUARDRAILS_CONTRACT.md` | input, context, output, and tool-call policy with fail-closed behavior |
| Observability | `LLM_OBSERVABILITY_CONTRACT.md` | privacy-aware telemetry, immutable provenance, usage, and trace correlation |
| LLM evaluation | `LLM_EVALUATION_CONTRACT.md` | versioned datasets, oracles, slices, thresholds, gates, and evidence |
| Technology decisions | `TECH_STACK.md` | Approved frameworks, libraries, tools, and versions |

These documents define your stack's implementation. The architecture principles (hexagonal architecture, boundaries, evaluation) are universal; the specific tools and patterns are here.

---

## 6. Implementation Rules

* Implement one increment at a time
* Follow Hexagonal Architecture (ports and adapters)
* All LLM calls through the configured model gateway (no direct provider imports outside adapters/llm/)
* Guardrails match the declared policy in architecture_preflight.md
* Observability via the configured model instrumentation + the configured telemetry backend

---

## 6. Evaluation Discipline

* FIRST and 7 Virtues apply to all code
* declared quality criteria required for mode: llm
* the configured adversarial evaluator required for user-facing features
* the configured retrieval evaluator required for RAG features
* CI gates: deepeval-gate, promptfoo-gate, guardrails-check

---

## 7. Testing Requirements

Each increment must include:

* Unit tests (FIRST compliant)
* BDD integration tests from Gherkin scenarios
* declared model-quality tests for LLM output
* declared adversarial tests (if user-facing)
* declared retrieval tests (if RAG)

---

## 8. Commit Discipline

- Complete one increment, then commit before starting the next
- Each commit must be independently buildable and testable
- Commit message: `feat(<feature>): increment N — <name>`

---

## 9. Authority

Architecture decisions belong to the Architect. Exceptions require an ADR and explicit approval. Copilot follows standards — it does not invent them.

Multi-agent ADR triggers: adding/removing/rerouting agent-topology nodes, material system prompt changes, runtime state schema changes.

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
