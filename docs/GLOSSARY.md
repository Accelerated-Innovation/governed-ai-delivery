# Glossary

## Setup terms

- **Capability** — A choice about what the team wants, such as help with request planning.
- **Profile** — The team’s accepted selections and policy references.
- **Pack** — A versioned set of resources, skills or checks that supplies capabilities.
- **Lock** — A record of the selected pack versions, content digests and ownership.
- **Skill** — Instructions an agent can load for a specific task.

## Delivery and evaluation

| Term | Definition |
|---|---|
| **Agent** | The AI coding tool (Claude Code, GitHub Copilot, or OpenAI Codex) that reads governance artifacts and generates code |
| **Rule** (Claude Code) | A path-scoped `.md` file in `.claude/rules/` that loads automatically when editing files matching its path |
| **Skill** (Claude Code) | A reusable prompt in `.claude/skills/` invoked via slash command (e.g., `/govkit-architecture-preflight`) |
| **Instruction** (Copilot) | A path-scoped `.md` file in `.github/instructions/` — Copilot equivalent of a rule |
| **Skill** (Copilot) | A reusable task in `.github/skills/` invoked via slash command — open agent skills standard |
| **AGENTS.md** (Codex) | A markdown instructions file read by Codex. A root `AGENTS.md` applies globally; nested `AGENTS.md` files at layer directories scope rules to that subtree via directory walk |
| **Skill** (Codex) | A `SKILL.md` under `.agents/skills/<name>/` invoked via `$skill-name` |
| **Marker** (`.govkit`) | The marker directory/file written by `govkit apply` recording agent, level, type, stack, CI, assumptions, and calibration decisions so later commands auto-detect your configuration |
| `govkit calibrate` | Guided 9-step review that aligns the installed generic defaults with your actual repo and records the decisions in the marker |
| `govkit doctor` | Read-only governance-fit validator (rule globs, CI/stack/language match, stale baselines, extension manifests); complements `govkit validate` |
| `govkit validate` | CLI command that checks all features for governance compliance (artifact completeness, thresholds) |
| **Port** | An interface defining a contract between layers (inbound ports for API entry, outbound ports for infrastructure) |
| **Adapter** | An implementation of a port that connects to infrastructure (database, external API, message queue) |
| **Domain** | Business logic that has no dependencies on frameworks or infrastructure |
| **FIRST** | Test quality framework — Fast, Isolated, Repeatable, Self-verifying, Timely (scored 1–5) |
| **7 Virtues** | Code quality framework — Working, Unique, Simple, Clear, Easy, Developed, Brief (scored 1–5) |
| **ADR** | Architecture Decision Record — documents and gates architectural changes |
| **NFR** | Non-Functional Requirement — performance, security, availability, etc. |
| **Evaluation Prediction** | Predicted FIRST and Virtue scores in `plan.md` — must average >= 4.0 before implementation |
| **Extension** | An optional, self-describing pack under `extensions/<id>/` that layers extra contracts/templates onto the core kit; install with `govkit extension add` or vendor the folder directly |
| `/govkit-architecture-preflight` | Agent skill that validates a feature against architecture contracts before planning (`$govkit-architecture-preflight` in Codex) |
| `/govkit-genai-preflight` | L5 agent skill that loads the `llm-application` manifest and validates provider-neutral gateway, observability, guardrail, and evaluation decisions (`$govkit-genai-preflight` in Codex) |
| `/govkit-eval-suite-planning` | L5 agent skill that plans versioned evaluation subjects, datasets, oracles, slices, thresholds, and evidence for configured evaluator adapters (`$govkit-eval-suite-planning` in Codex) |
| **LiteLLM** | Gateway option documented by the bundled implementation profile; not required by the `llm-application` contract |
| **OpenLLMetry** | Model instrumentation option documented by the bundled implementation profile |
| **Langfuse** | Telemetry and prompt-management option documented by the bundled implementation profile |
| **DeepEval** | Model-quality evaluator option documented by the bundled implementation profile |
| **Promptfoo** | Adversarial and regression evaluator option documented by the bundled implementation profile |
| **RAGAS** | Retrieval evaluator option documented by the bundled implementation profile |
| **NeMo Guardrails** | Behavioral-safety adapter option documented by the bundled implementation profile |
| **Guardrails AI** | Structured-output validator option documented by the bundled implementation profile |
