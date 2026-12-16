# Baseline and contract plan

Status: every increment is merged or closed. B1 to B7, B6a, B9 and B10 are merged; B8 is closed as not needed (D24); #319 and #320 are merged. Installing the architecture contracts through a pack (D30) is planned in `plans/CONTRACTS_THROUGH_PACKS_PLAN.md` (#352). Section 9 is the record.
Plan version: 0.6.
Prepared: 2026-12-09. Revised: 2026-12-10 (D15 to D22, Section 5.7).
Baseline inspected: govkit 0.24.0, commit 649b097; `discovery-engine` `main` after its pull request 335, read-only.
Epic: #321. Engine tracking issue: Accelerated-Innovation/discovery-engine#344.

## 1. Purpose and how to use this plan

This plan makes the baseline one thing that GovKit resolves, checks and publishes, so that a delivery pipeline can send results to the Product Definition Graph with no person in the loop and no result recorded against a definition the feature has left.

- Follow current maintainer instructions and CLAUDE.md first. Use this plan for scope, order and completion evidence.
- Each increment is delivered test first, through its own issue and pull request, under CLAUDE.md *Delivery review*.
- Update the ledger in Section 9 after each increment. An unchecked item stays unchecked until the behavior is demonstrated.
- Writing this document implements nothing.

## 2. Background

Group 13 of the delivery lifecycle, "confirm readiness to build", has four steps: write the approved baseline into the repository unchanged, check each feature's readiness, issue the Development Token, and sequence the features into a release. The `aipos` skills do the authoring. GovKit's part is to check, and to carry facts to the graph.

A review on 2026-12-09 started from one claim: nothing calls the graph's requirements ingest or its commitment confirmation. Both halves are true. Only the first is GovKit's to close.

## 3. Evidence

### 3.1 Found by reading the code

1. **Nothing asks the graph to index a baseline.** The graph's documentation names the build repository's pipeline as the caller. GovKit ships no step for it, and `docs/VERIFICATION_RUN.md` leaves it to a person.
2. **Nothing approves or confirms a commitment outside a fixture.** The only caller is `scripts/aipos_pilot.py`. A real approval would read `COMMITMENT_INCOMPLETE`, so `verify-contract --require-authority --enforce` could not pass.
3. **The pipeline template cannot hold a working token.** `ci/{github,azure}/verification-run.yml` read a stored `GOVKIT_PDG_SERVICE_TOKEN`. An engine behind an identity provider issues tokens that live at most an hour.
4. **Two things are called a baseline.** `validate-baseline` and `cli/baseline.py` mean a commitment's record. `verification-run build --baseline` means a Git tag.
5. **The behavior-contract rule reads the wrong file** (#296), so an agent on an opted-in project skips the start-of-work checks. Found while fixing it: the file it read holds a copy of the opt-in written at install time, and the planning skills and Codex `AGENTS.md` files read the same copy.
6. **The Development Token record is written under `.govkit/` by another tool,** and GovKit neither defines nor reads it.
7. **The HTTP rules exist twice,** in `pdg_client.py` and `verification_push.py`.

### 3.2 Found on the harborlight-claims recordings

Three recordings (2026-12-05 to 2026-12-09) ran GovKit 0.24.0 against a deployed graph.

1. **A push against a stale baseline succeeded.** Planning added about 30 lines of scenarios to a feature after the baseline tag. `verification-run build` listed what it left out, exited 0, and `push` sent the rest.
2. **`conform --feature` could not see it.** Its definition guard compares with `--base`, a commit, not with the baseline tag.
3. **An expired token stopped a push.** A person fetched a fresh token before every online step.
4. **Three steps needed a second, reading credential,** to count what the graph held and to read results back.
5. **Four smaller defects:** #317, #318, #319, #320.

### 3.3 Found in the engine

1. A baseline's predecessor is the one ingested last, not its Git ancestor.
2. An engine indexes one repository.
3. A verification run is keyed by its run reference alone.
4. The `service` role is not bound to a repository and can read nothing.
5. A verification run does not state the definition it ran against, so the engine cannot see a requirement added after the baseline.

## 4. Decisions

Made by the maintainer on 2026-12-09; D15 to D22 on 2026-12-10; D23 to D29 on 2026-12-15; D30 to D33 on 2026-12-16. This section is the record of these decisions: nothing that decides this work is kept only in an issue comment or a session note.

| # | Decision |
|---|---|
| D1 | "Baseline" means the `baseline/*` Git tag the graph indexes. The commitment side is renamed "contract" |
| D2 | The current baseline is derived from Git: the nearest `baseline/*` ancestor tag. It replaces the `GOVKIT_BASELINE_TAG` variable |
| D3 | This is new feature work. Released commands and settings may be renamed, with a changelog entry and no compatibility layer |
| D4 | The engine's requirements may change to get the right design. GovKit is not designed around an engine limit |
| D5 | One engine per organization, deployed as a container, not multi-tenant, with several repositories. A product may span repositories |
| D6 | A feature never spans repositories. Its definition lives in the repository that builds and tests it |
| D7 | One commitment per opportunity, binding every repository it touches |
| D8 | A product manager approves a commitment through a skill over the engine's governed write. Never GovKit, never a pipeline |
| D9 | No person in the loop for a pipeline's credential. Standards-based sign-in only; nothing specific to one identity provider |
| D10 | GitHub first for Git hosting. Both pipeline templates stay |
| D11 | GovKit ships the Development Token record schema. The readiness skill keeps writing the record |
| D12 | Demonstration data in the deployed graph may be cleared or indexed again |
| D13 | Every change applies to all three coding agents: Claude Code, Codex and Copilot. No agent is the reference and none is deferred |
| D14 | Loop engineering is the one exception: the loop-engineering skills are for Claude Code only, and the pack stops installing for Codex and Copilot (#322) |
| D15 | GovKit is open source and complete without the graph. The graph is an optional extension that most projects do not have. No command, check, rule or template outside the graph's own parts may need it, name it as a requirement or change its result because of it |
| D16 | When the graph cannot be reached, GovKit carries on and the graph is not updated. Only the authority gate, which a project installs on purpose, stops a merge |
| D17 | A pipeline job that could not reach the graph passes with a warning that names what was not sent. A refusal or a wrong setting still fails it. A missed run is sent by running the job again; no queue is planned |
| D18 | A definition reaches a team's repository when a person runs the feature-authoring skill's baseline mode there. There is no central definition repository, and the engine writes nothing to Git |
| D19 | A hosted pipeline can reach the engine over HTTPS. The design assumes no private network path |
| D20 | The renamed command is `govkit validate-contract`, and the commitment's file is `commitments/<key>/contract.json`. The skill pack that writes the file changes in step |
| D21 | `validate-contract` stays a separate command from `verify-contract`: the first checks local files only, the second contacts the graph |
| D22 | The rename (B3c) is done first and does not wait for the commitment shape change in engine package 41 (#340). B7 changes the shape later |
| D23 | On GitHub a pipeline signs in with the job's own identity token and stores no secret (engine package 40). Publishing a baseline is a workflow of its own that the tag push starts; `verification-run.yml` checks that the tag is indexed and does not publish. The token request lives in the template, so the CLI's sign-in stays standards only (D9). Azure keeps client credentials. No template creates a tag: a person tags |
| D24 | B8 (#315) is closed as not needed. GovKit reads features only from `features/<name>/`, so the directory name already makes a feature identifier unique in a repository. It is reopened if a layout that holds features elsewhere is added |
| D25 | #319 is built with a `{feature}` placeholder in an artifact reference of the accepted conformance configuration. The feature comes only from the request or `--feature`, never from the inspected tree. A configuration with no placeholder is unchanged. An ADR amends ADR 0007 |
| D26 | #320: the planning skills install through the `gherkin-delivery` pack, for all three agents from one source under `extensions/`. That pack already stands in for level 4, so this is a step away from the level install. It is tracked apart from #220 |
| D27 | No pipeline template tags a commit. A person pushes a `baseline/*` tag and the push starts `baseline.yml`. This replaces what #312 asked for. In `verification-run.yml`, `GOVKIT_GRAPH_REPOSITORY` is required on GitHub too, the build is under digest contract version 2 only, a baseline the graph does not hold fails the job, and `baseline indexed` uses the write credential (ADR 0044) |
| D28 | The authority check as built in B7 stays: without `--repository` the whole commitment must authorize; a commitment's baseline is compared feature by feature and any difference is drift; behavior outside `features/<name>/acceptance.feature` fails once the repository is named. `scripts/aipos_pilot.py` keeps its out-of-step note and is not rewritten (ADR 0043) |
| D29 | `baseline publish` reads a null `revision_digest_contract_version` as not stated, the same as an absent one. A stated version must be 1 or 2 |
| D30 | #320 installs the planning skills now. Installing the architecture contracts and `skill_context.yaml` through a pack is a later increment of its own. Until then each skill says what to do when a contract file is absent |
| D31 | `gherkin-delivery` carries both the backend and the UI set, chosen by the profile's `repository.project_type`. A profile with no project type gets neither and is told why |
| D32 | The pack holds one copy of each planning skill. The three agents' level-install copies stay, and a test keeps all four equal. Copilot's spec-planning is brought into line with the other two |
| D33 | `govkit pack` never overwrites a planning skill the level install put there. It leaves the copy in place, reports it and installs the rest |

## 5. Design

### 5.1 Principles

1. **The graph enforces its own rules.** GovKit checks early and offline. A guard that lives only in one client protects only that client.
2. **A baseline is one record, ordered by Git.** The tag and the graph's baseline have one identity and one order.
3. **A pipeline's credential is bound to its repository,** and can read back what it wrote.
4. **No person and no stored bearer token in the pipeline.**

### 5.2 The life of a feature

Plan, accept by merging, baseline (tag, publish), build, record, check for drift, push.

### 5.3 Parts

| Part | What it does | Online |
|---|---|---|
| Resolver | Finds the current baseline tag from `refs/tags/`; `--baseline` overrides | No |
| Drift comparer | Compares each feature's definition in the tree with the tag's, by identifier | No |
| `govkit baseline check` | Exit 0 when equal, 1 on drift | No |
| `verification-run build` | Withholds a drifted feature whole and exits non-zero; states the definition it ran against | No |
| `conform --feature` | Escalates on drift; the base defaults to the baseline commit | No |
| Transport | One module for HTTPS, no redirects, no retries, refused versus unanswered | Yes |
| Sign-in | Exchanges client credentials for a fresh token on each run | Yes |
| `govkit baseline publish` | Asks the graph to index the tag; a no-op when indexed | Yes |
| `verification-run push` | Unchanged in purpose; uses the transport and sign-in | Yes |

### 5.4 Rules kept

- GovKit never approves, confirms, invalidates or replaces a commitment.
- GovKit creates no tag.
- The address and every credential come from the environment only.
- Response text is data: print a status, a reason code and named identifiers only.
- `verification-run build` stays offline.
- The read credential and the write credential stay separate.
- Public sets (codes, exit statuses, check identifiers) are added to, never renamed, from the release that introduces them.

### 5.5 Rules that change

Each needs its ADR and the matching CLAUDE.md edit in the same pull request.

| Today | Becomes | Increment |
|---|---|---|
| `push` is the one write GovKit makes to the graph | `baseline publish` is a second | B4 |
| The baseline tag is never guessed from the tags in Git | It is derived from Git, and the pipeline ensures it is indexed | B3, B5 |
| `build` exits 0 when anything was built | It exits non-zero when a feature drifted | #306 |
| The service token is read from the environment as given | It may be obtained by sign-in (ADR 0036) | B2 |
| The `verification-run.yml` job fails when the graph gives no answer | It passes with a warning; a refusal still fails it | B5 |

### 5.6 All three agents

The command-line changes are the same for every agent. The payload changes are made for Claude Code, Codex and Copilot in the same pull request, with identical behavior and byte-identical skill frontmatter (D13). Pipeline templates are chosen by provider, never by agent, and change for GitHub and Azure together.

| Increment | Agent payload work |
|---|---|
| B1 #296 | The behavior-contract rule in all three agents reads the one source of the opt-in |
| B2 #308 | None. Both pipeline templates |
| B3 #309 | The behavior-contract rule, the spec-planning and implementation-plan skills (backend and UI) and the entry instructions say the same three things: show what planning changed in the definition files; a definition change after the baseline needs a new baseline, which is a person's step; run `govkit baseline check` before building |
| B3a #306 | None beyond the documentation |
| B3b #307 | The loop-engineering feature and goal skills, for Claude Code only (D14) |
| B3c #310 | Every rule, skill, entry instruction and Codex `agents-md` file that names the renamed command or file |
| B4 #311 | One sentence in agent guidance: the agent never tags or publishes a baseline unless the person says so |
| B5 #312 | None. Both pipeline templates and `ci/README.md` |
| B6 #313, B6a #305 | The loop-engineering skills only, for Claude Code only (D14) |
| B7 #314 | The behavior-contract rule in all three agents |
| B8 #315, B9 #316 | None |
| B10 #322 | The pack supports Claude Code only; a Codex or Copilot profile that selects it is refused |
| #320 | The planning skills install through a pack for all three agents, from one agent-neutral source under `extensions/` |

Completion evidence for any increment with payload work:

- the three agents' inventories are diffed before and after, and match;
- `pytest -k parity`, `tests/test_agent_skills.py` and `tests/test_govkit.py` pass;
- the installed-wheel smoke runs the increment for all three agents;
- loop-engineering changes are tried with Claude Code only (D14).

D14 differs from CLAUDE.md, which says the four loop-engineering skills install for all three agents. B10 (#322) changes the pack and that line together. Until it merges the pack still installs for all three, and this plan owes no Codex or Copilot work for those skills.

### 5.7 Without the graph, and when it does not answer

D15, D16 and D17 as rules for every increment.

D17 was proposed from D15 and D16 and accepted by the maintainer on 2026-12-10. Text in this repository calls the graph an optional extension and says nothing more about how it is offered.

**A project with no graph.**

- Nothing is installed, selected or run for the graph by default. The graph's templates are in no manifest and do nothing until a project configures them.
- A project with no `baseline/*` tag behaves as it does today. `conform --feature` keeps its base and adds no drift check, and no command fails for the missing tag. Only `govkit baseline check` and `verification-run build`, which are asked for a baseline, say that there is none.
- The resolver, the drift comparer and `govkit baseline check` read Git only. A project may use baseline tags with no graph.
- Agent guidance about baselines is conditional: it applies when the project has a baseline tag, and says nothing to do otherwise.
- No graph address or credential is asked for unless an online command is run.

**A project with a graph that does not answer.**

| Step | Result | Work continues |
|---|---|---|
| Every offline command, check and gate | Unchanged. None opens a connection | Yes |
| `verification-run push`, `baseline publish` | Exit 3. Nothing is retried. Running the same step again is safe | Yes |
| The `verification-run.yml` and `baseline.yml` jobs | Pass with a warning that names what was not sent. A refusal (exit 1) or a wrong setting (exit 2) still fails the job | Yes |
| `verify-contract` and `verify-authority` without `--enforce` | Report that authority could not be read, exit 0 | Yes |
| The same with `--enforce` (`pdg-authority-gate.yml`) | Exit 1 | No: merges wait. This is the gate's purpose, and it is installed only on purpose |

- A later run does not send an earlier build's results. A missed run is sent by running that job again.
- A baseline that was not published is published by the next run of `baseline.yml`, because publishing is a no-op when the tag is indexed.
- Before B5 the `verification-run.yml` job failed when the graph did not answer. It now passes with a warning.

## 6. Increments

| ID | Issue | Increment | Waits for |
|---|---|---|---|
| B1 | #296 | One source for the authority opt-in | — |
| B2 | #308 | One transport and a sign-in | — |
| B3 | #309 | Resolver, drift comparer, `govkit baseline check` | — |
| B3a | #306 | `verification-run build` stops on drift | B3 |
| B3b | #307 | `conform --feature` checks the definition against the baseline | B3 |
| B3c | #310 | Rename the commitment side to contract | — |
| B4 | #311 | `govkit baseline publish` | B2, B3 |
| B5 | #312 | Unattended pipeline templates; both variables removed | B4, engine package 38 (#337), engine package 39 (#338) |
| B6 | #313 | The run states its definition | B3, engine package 37 (#336) |
| B6a | #305 | Agent runs on the same contract version | B6, engine package 34 |
| B7 | #314 | `verify-contract` on baseline-bound commitments | B3c, engine package 41 (#340) |
| B8 | #315 | Feature identifiers unique within a repository | — |
| B9 | #316 | Development Token record schema | — |
| B10 | #322 | The loop-engineering pack installs for Claude Code only | — |

Found on the recordings and independent of the rest: #317, #318, #319, #320.

**Order.** B1, then B2 and B3 in either order, then B3a, B3b, B3c and B4. B8, B9, B10 and the four recording issues fit anywhere. B10 is best done before B3b, so the loop skills change once. B5, B6 and B7 wait for the engine.

**B5 must not ship before engine package 38 (#337).** Unattended publishing can otherwise index baselines out of order.

**Names.** The contract names are decided (D20 to D22). The names of the sign-in's environment variables (#308) are still open; they are proposed in B2's pull request and decided before B3 ships, because `govkit baseline` and the renamed contract commands become public together (D1).

## 7. Engine dependencies

Work in `Accelerated-Innovation/discovery-engine`. Each row is one feature package, the folder under the engine's `features/`, and its issue. This plan calls each one by its number: "engine package 37" is `37_engine_run_definition`. Tracking issue #344 there.

| Short name | Feature package | Engine issue | Requirement | GovKit increment it unblocks |
|---|---|---|---|---|
| Engine package 37 | `37_engine_run_definition` | #336 | A run states its definition and digest contract version | B6 |
| Engine package 38 | `38_engine_baseline_ancestry` | #337 | Baselines ordered by Git ancestry; the tag time is recorded | B5 |
| Engine package 39 | `39_engine_repository_bound_service` | #338 | A service credential bound to one repository, with a baseline read; the ingest report states the digest contract version | B5 |
| Engine package 40 | `40_engine_pipeline_identity` | #339 | The pipeline's own identity is the credential | Removes the stored client secret |
| Engine package 41 | `41_engine_commitment_baseline_binding` | #340 | A commitment binds indexed baselines; the engine confirms it from the index | B7 |
| Engine package 42 | `42_engine_multiple_repositories` | #341 | Several repositories per engine | A second team. Merged in the engine; GovKit sends the repository in lower case (pull request 339) |
| Engine package 43 | `43_engine_run_repository_key` | #342 | A run keyed by repository and run reference | A second team. Merged in the engine; nothing owed here |
| Engine package 44 | `44_engine_repository_scoped_reads` | #343 | A read that names a feature requires the repository when the identifier is shared | A second team. Merged in the engine; nothing owed here |

Engine packages 37 to 44 were drafted on 2026-12-10 from the issues, as first drafts for refinement. They are merged as drafts (the engine's pull request 345) and are not reviewed. Since then packages 37 to 45 were refined, built and merged in the engine, each with its production rollout recorded (through discovery-engine 9d523d4b); they were read on 2026-12-15 against GovKit's code. Package 45 puts the error code in the engine's request log and owes nothing here.

Three engine packages already merged (the engine's pull request 335) are in step with this plan, with one change each, recorded on #344:

| Short name | Feature package | What it adds | GovKit increment | Change |
|---|---|---|---|---|
| Engine package 34 | `34_engine_agent_runs` | A run may carry the agent's self-reported run record | B6a | Shares one contract version with engine package 37 |
| Engine package 35 | `35_engine_baseline_changes` | A read of what changed between two baselines | None | Superseded in the engine (maintainer, 2026-12-12) |
| Engine package 36 | `36_engine_requirement_history` | Each requirement's results across its revisions, and lead time | None | Superseded in the engine (maintainer, 2026-12-12) |

## 8. Not verified

- No pipeline template has run on either provider.
- No outage was produced. Section 5.7 describes today's behavior from reading the code and templates.
- The recordings used Claude Code only. Nothing in this plan has been tried with Codex or Copilot.
- No test reaches a real graph.
- What the engine's confirmation step protects inside its commitment service was not traced. Engine package 41 (#340) depends on it.
- What the deployed identity provider supports for engine package 40 (#339) was not checked.
- What a read returns today for a feature identifier two repositories share was not traced.
- #317 was reported from a recording run and was not reproduced while this plan was written. It was reproduced on 2026-12-10: any `..` in an output path was refused.

## 9. Ledger

| ID | Issue | State | Evidence |
|---|---|---|---|
| B1 | #296 | merged (pull request 325) | The rule, the six planning skills and the eleven Codex `AGENTS.md` files read `authority.source` from `.govkit/marker.json`, identically for all three agents. `govkit doctor` D021 warns when the copy in `skill_context.yaml` differs. `tests/test_behavior_contract_rule.py`, `tests/test_planning_skills_contract.py`, `tests/test_doctor.py` (D021) and `tests/wheel_authority_source_smoke.py` (six installs, three agents, from a clean wheel). Not tried with a running agent |
| B2 | #308 | merged (pull request 326) | `cli/pdg_transport.py` carries every call; `pdg_client.py` and `verification_push.py` use it and keep their messages and exit statuses. `cli/pdg_signin.py` exchanges client credentials for a token; `verification-run push` uses it. Both templates take the client identifier and secret and no stored token. ADR 0036. `tests/test_pdg_transport.py`, `tests/test_pdg_signin.py`, `tests/test_verification_push.py`, `tests/test_verification_run_template.py`, `verification_run` in `tests/wheel_evidence_smoke.py`. No identity provider and no graph was reached. Open in ADR 0036: the setting names, sign-in for the read credential, the `resource` check |
| B3 | #309 | merged (pull request 328) | Resolver, comparer, `govkit baseline check`, guidance for all three agents, ADR 0037. `verification-run build`, `conform --feature` and the pipeline templates do not use it yet |
| B3a | #306 | merged (pull request 334) | `build` compares every feature with the baseline tag, withholds a drifted feature whole (`definition-changed`), lists `drift` and exits 3. Both templates post nothing on 3. ADR 0038 |
| B3b | #307 | merged (pull request 335) | `baseline:definition` joins a judged feature's checks when a baseline tag resolves; `definition-not-baselined` escalates first; `--baseline` overrides; no tag adds nothing. ADR 0039. Refinement answers: derived from Git with an override, never a file in the tree; escalate with its own code; one comparer serves `build` too |
| B3c | #310 | merged (pull request 336) | Command, option, file, schema, fixtures, modules, the rule and six skills of all three agents. No compatibility layer; `verify-contract` names a package left under `baseline.json`. `aipos-feature-create` still names `baseline.json` at 439b68e and must change in step (D20) |
| B4 | #311 | merged (pull request 337) | `baseline_publish.py`, `govkit baseline publish`, ADR 0040, `docs/BASELINE_PUBLISH.md`, one guidance sentence for all three agents. The engine route exists (`POST /v1/requirements/ingest`, discovery-engine 07d597a). Counts are not compared and the digest contract version is not printed; no test reaches a real graph |
| B5 | #312 | merged (pull request 345; review fixes in a follow-up) | `build` derives the baseline from Git when `--baseline` is not given; `govkit baseline indexed` (`baseline_index.py`) compares the graph's entry with the local tag; `baseline.yml` for both providers publishes a pushed tag; `verification-run.yml` drops both variables, checks before it posts and warns on no answer; GitHub can use the job's identity token (D23). `publish` prints the digest contract version, which B4 could not. ADR 0044. No template tags a commit, which #312 asked for. Engine packages 38, 39 and 40 are merged (discovery-engine 9d523d4b). No template has run and no test reaches a graph or GitHub's token endpoint |
| B6 | #313 | merged (pull request 340) | `build` states each reported feature's definition and the digest contract version; `contract_version` 3; `push` reads `/health` and removes the statement for an older graph; refusals explained. ADR 0041. Written against the engine's branch `feat/37-contract-version-3`, since merged (discovery-engine 4335719). No retry during a rolling deploy, by a maintainer decision of 2026-12-12: `push` reports the mismatch and the caller pushes again |
| B6a | #305 | merged (pull request 342) | `build --run-record` reads the pack's run record and sends one agent run for each feature the run sends a result for; `push` removes them for a graph before version 3 and prints the key or bound a refusal names. ADR 0042. Engine package 34 is merged (discovery-engine aef5c656). The loop skills' run record guide and the pack README name the one reader. Confirmed by the maintainer on 2026-12-13: agent runs only for features with a sent result; a record that has not stopped is not sent; the record's schema stays in the pack; the pack stays at version 2.0.0 |
| B7 | #314 | merged (pull request 344) | `verify-contract` and `verify-authority` read the commitment shape of engine package 41 (discovery-engine 9ea5dd9a): `--repository` selects this repository's answer, and `verify-contract` compares each authorized contract's features with the bound baseline tag. The two fields the engine removed are no longer read; against the current engine the old check refused every contract that declares a source. Both gate templates pass `--repository`. ADR 0043. `scripts/aipos_pilot.py` no longer runs against the graph and is not rewritten here |
| B8 | #315 | closed, not built (D24) | Features are read only from `features/<name>/`, so an identifier cannot repeat in a repository |
| B9 | #316 | merged (pull request 331) | Schema, two examples, doctor D022 (a warning), `docs/DEVELOPMENT_TOKEN.md`. The fields are copied from `aipos-plugins` at commit 439b68e. `conform --feature` does not read a token |
| B10 | #322 | merged (pull request 329) | Pack 2.0.0 names `claude-code` alone. Refinement answers: the existing `agents` manifest field is used; refused at resolution (a profile that pins the earlier version gets `unavailable-pin` first, where no source holds that version, as with the bundled catalog); an earlier Codex or Copilot install keeps its files and a later apply is refused; the skill sources are unchanged |
| — | #317 | merged (pull request 330) | Reproduced: the bound output directory refused any `..`. A `..` is now accepted where it names the same directory read as text and followed on disk |
| — | #318 | merged (pull request 332) | The refusal is deliberate (ADR 0002); the message and the guide now name the supported step. |
| — | #319 | merged (pull request 348) | `artifact_references.py`: a `{feature}` path segment in an artifact reference stands for each judged feature; no judged feature is unknown (`feature-not-selected`); a literal configuration is unchanged. ADR 0045 |
| — | #320 | merged (pull request 349) | `gherkin-delivery` 1.1.0 carries the six planning skills, chosen by project type and written for the docs area; a level-installed copy is left and reported (`skills_left`); `extension add` skips them. ADR 0046. Review follow-up in the same pull request: a skill for another project type is not a `duplicate-skill`; `extension add` counts a skipped skill's name when it rewrites references; the missing-contract section confirms nothing unchecked, asks before a gated step and covers `governance/` files and a missing `skill_context.yaml`. The pack's `govkit_min_version` was raised to 0.25.0 with the source version, in a later pull request. Left for a decision: four findings in unchanged skill text (no stop in implementation-plan for a blocked preflight, no preflight outcome in UI spec-planning, and the Next.js hooks and literal `src/` paths in the UI implementation checklist). The architecture contracts are not installed by a pack yet |
