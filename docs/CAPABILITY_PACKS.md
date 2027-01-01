# Capability packs

`govkit pack` resolves desired capabilities to explicitly available packs, previews owned file operations, and pins a portable resource closure. It uses the existing bundled extension distribution and explicit local pack directories. Preview, apply, verification, and check execution perform no registry or release lookup.

## Start from a preset

[Choose a preset](GUIDED_SETUP.md#install-the-full-bundle-directly) to preview and install
a versioned starter profile, resolution, lock, pinned resources in `.govkit/packs/`,
native guidance, editable contracts and inactive CI templates together.

| Selection | Additional packs |
|---|---|
| `spec-driven@1` | `application-governance`, `architecture-contracts`, `gherkin-delivery`, `agent-governance` and `delivery-assurance` |
| `genai@1` | Everything above plus `llm-evaluation`, `genai-operations` and, for API and CLI, `llm-application` |
| `--agent-architecture` | `skill-oriented-agent-architecture` for API and CLI projects that run governed skills |
| `--pdg` or `--pdg-authority` | One `pdg-integration` pack with the selected reporting or authority templates |

The GenAI default provides an optional exact-match evaluator. A pre-existing
required exact-match check stays required. Verify installed contract roots
with `govkit extension list --installed --target .`. A verified lock confirms
resources. Check repository conformance and CI enforcement separately.

Adding a preset capability requires review. Reapplying a smaller selection
retains existing capabilities. `govkit upgrade --target .` refreshes the
accepted profile without choosing a new preset. Keep explicit pins, approved
sources and project checks when [editing a profile](DECLARATIVE_PROFILES.md#change-an-accepted-profile).
An existing marker needs [migration review](LEGACY_MIGRATION.md).

## Select, preview, install

Author or review the project's [declarative profile](DECLARATIVE_PROFILES.md), then save it with `govkit profile apply` or edit `.govkit/profile.yaml` directly. The profile remains project-owned policy. Pack apply requires that the previewed profile matches the accepted target profile.

```bash
govkit pack list
govkit pack preview --target ./service
govkit pack preview --target ./service --json
govkit pack apply --target ./service
govkit pack verify --target ./service
```

`--profile proposed.yaml` supports a read-only what-if preview. Applying that proposal requires accepting the same profile at the target first. A legacy marker is not required. No full architecture library, feature workflow, CI template, or project instruction file is installed implicitly.

Two minimal example profiles are bundled: [LLM evaluation without Gherkin](../governance/examples/packs/llm-without-gherkin.yaml) and [Gherkin without LLM evaluation](../governance/examples/packs/gherkin-without-llm.yaml). Replace their policy references through project review. The earlier profile-only examples deliberately include additional project-specific checks such as `security`; installing their packs requires an explicit provider for each such check.

## Resolution and pins

Desired capabilities, the available catalog, and installed resources are distinct. The resolver chooses the highest compatible version of one provider, backtracking across shared dependency constraints. A missing capability, cycle, conflict, incompatible version, unsupported project type/agent, duplicate skill/check ID, or unmet minimum GovKit version blocks apply. Dependencies carry a rationale. Different providers require an explicit pin; listing a pack pin alone does not enable its capabilities.

Add explicitly trusted local pack directories with repeatable `--source` flags:

```bash
govkit pack list --source ./vendor/team-quality --json
govkit pack preview --target ./service --source ./vendor/team-quality
govkit pack apply --target ./service --source ./vendor/team-quality
```

These are exact pack directories containing `manifest.yaml`, not registry URLs. Existing `govkit extension add --from-git ... --ref ...` remains the explicit distribution adapter for Git sources; pass its vendored pack directory to `--source` after reviewing it. The new command does not clone or resolve floating remote branches.

Use the digest printed by `pack list` to select a local override in the profile:

```yaml
packs:
  - id: team-quality
    version: 1.0.0
    source: local
    digest: REPLACE_WITH_THE_64_CHARACTER_SHA256_FROM_PACK_LIST
```

Local pins require an exact version, source and content digest. Bundled pins require version/source and may include a digest. When bundled and local sources provide the same ID, selection is unresolved until explicitly pinned. Different content at one version also requires a digest pin. Version comparisons use `packaging` version/specifier semantics (`>=1,<2`, `==1.0.0`); `*` means unconstrained. No network access or implicit local override is involved.

## Pack contract

The existing extension manifest gains an optional versioned `capability_pack` block, validated with the bundled [schema](../governance/schemas/capability-pack.schema.json). A minimal example:

```yaml
id: team-quality
name: Team quality
version: 1.0.0
govkit_min_version: 0.21.1
extension_type: skills
contract_sets: []
skills:
  - path: skills/team-quality
    install_as: team-quality
capability_pack:
  schema_version: 1
  provides: [team-quality]
  requires: []
  conflicts: []
  resources:
    - {path: README.md, kind: advisory}
  checks:
    - {id: quality, path: checks/quality.py, required: true}
```

The `skills` section and `checks` contribution are independently optional. Dependencies name `capability`, `version`, and a nonempty `reason`. Optional `agents` narrows supported integrations; a profile for another agent is refused with a reason that names the pack, the agents it supports and the profile's agent. Root `supported_project_types` constrains applicability. Resource kinds are `advisory`, `contract`, `defaults`, `example`, and `reference`; copying a resource never promotes it to accepted project policy. Declare every non-skill resource a pack needs. Skill directories include all their files, including references. Entry points must be standalone Python scripts; additional resources must be declared explicitly.

### Skills for some project types, and skills the level install also ships

A skill entry takes two optional keys:

```yaml
skills:
  - path: skills/govkit-spec-planning
    install_as: govkit-spec-planning
    project_types: [api, cli, data]
    level_install: true
```

- **`project_types`.** `govkit pack` installs the skill only when the accepted profile's `repository.project_type` is listed, and writes its `SKILL.md` for that type's docs area: `{{docs_area}}` is filled in and only the matching `govkit:docs-area` sections are kept. The pinned copy under `.govkit/packs/` keeps the source text. A profile with no project type gets no such skill; the preview says so in a `Note:` line and in `notices`.
- **`level_install: true`.** `govkit apply` ships a skill of the same name. If the project already holds it and the pack lock does not own it, `govkit pack` leaves it in place, reports it, and records the name in the lock's `skills_left`. Once that copy is removed, the next `govkit pack apply` installs the pack's own. An edited skill the lock owns is still protected.
- **`govkit extension add` installs neither.** It skips a skill that states either key, also with `--force`.

The `gherkin-delivery` pack uses both for the planning skills:

| Project type | Skills installed |
|---|---|
| `api`, `cli`, `data` | `govkit-architecture-preflight`, `govkit-spec-planning`, `govkit-implementation-plan` |
| `ui-react`, `ui-angular`, `ui-nextjs` | `govkit-ui-architecture-preflight`, `govkit-ui-spec-planning`, `govkit-ui-implementation-plan` |

These skills read architecture contracts under `docs/<area>/architecture/` and `.govkit/skill_context.yaml`. The [`architecture-contracts` pack](#the-architecture-contracts-pack) writes the contracts for the profile's project type and stack, and `govkit calibrate` writes the skill context from the profile. Where a file is missing, each skill tells the agent to name a missing file, work from what exists and invent no contract. See [ADR 0046](../plans/decisions/0046-planning-skills-in-gherkin-delivery.md).

Legacy manifests are normalized from their contract capabilities, skill declarations, implementation profiles, templates and licenses. References to another `extensions/<id>/...` contract add an explicit dependency with its reference as the reason. `supported_levels` survives only as legacy provenance. New resolution does not infer a level or enable Gherkin from an LLM capability. Legacy installation commands retain their level semantics and original layouts. Legacy contract prose may still refer to that layout; the new path pins these documents as reference material rather than rewriting or accepting them as project architecture.

### Resources that are project files

A resource may also be written into the project, at a destination the manifest states (ADR 0047):

```yaml
resources:
- path: contracts/BOUNDARIES.md
  kind: contract
  install_to: docs/backend/architecture/BOUNDARIES.md
  project_types: [api, cli]
```

- **`install_to`.** The destination, relative to the project and never under `.govkit/`. The pack's bytes are written there with no header.
- **`project_types`.** Optional, and only with `install_to`. The file is written only for those project types.
- **`stacks`.** Optional, and only with `install_to` (ADR 0049). The file is written only when the profile's `repository.stack` is one of them. One pack may state a destination more than once when the entries' stacks do not overlap. A profile with no stack, or with a stack no entry names, gets none of them, and the preview says which files were not written.
- **The lock does not own the file.** It records the destination and the digest of the pack's bytes under `project_files`.

`govkit pack preview` and `apply` give each project file one state:

| State | Meaning |
|---|---|
| `write` | The file is absent. `apply` writes it |
| `update` | The file is unedited since the pack wrote it, and the pack has a newer version. `apply` replaces it |
| `current` | The file holds the pack's bytes |
| `left` | The file was edited, was there before the pack, or cannot be read or written. `apply` does not touch it |

- `left` never stops an apply and is not an error.
- Pack changes and upgrades leave project files in place even after deselection. Only [approved template cleanup](UNAPPLY.md#what-changes) can remove eligible copies. A `current` state alone proves no ownership.
- `govkit pack verify` lists each project file with its state and does not count an edited or missing one as drift.
- To take the pack's version of an edited file, delete the file and apply again.
- A file written this way is not accepted project policy. Reference it from the profile's `policy.contracts` for that.
- `govkit extension add` does not write project files.

The `architecture-contracts` pack uses these keys.

### The architecture-contracts pack

`architecture-contracts` writes the architecture and evaluation contracts, the planning templates and their schemas into a project that has no level install (ADR 0048). Select it by adding the `architecture-contracts` capability to the accepted profile. No other pack requires it, and it holds no skill.

Each file is a project file at the path `govkit apply --level 4` uses, chosen by the profile's `repository.project_type`:

| Project type | Written |
|---|---|
| `api`, `cli` | `docs/backend/architecture/`, `docs/backend/evaluation/`, `docs/backend/guides/`, `governance/backend/templates/` and `governance/backend/schemas/`, and the boundary-check reference of the stack |
| `data` | `docs/data/architecture/` and `governance/data/schemas/` |
| `ui-react`, `ui-angular`, `ui-nextjs` | the common files under `docs/ui/`, the folder of the project's framework, and `governance/ui/` |
| every type | four shared schemas under `governance/schemas/` |

A profile with no project type gets the shared schemas only, and the preview says which files were not written.

The documents that vary by stack are chosen by the profile's `repository.stack` (ADR 0049):

- **A bundled stack** (`python-fastapi`, `nodejs-fastify`, `go-gin`, `java-spring-boot`, `dotnet-aspnet`, `python-dbt` or `databricks-lakehouse`) gets that stack's documents, such as `TECH_STACK.md` and `TESTING.md`, and a backend stack also gets its boundary-check reference under `governance/backend/`.
- **No stack, or another one,** gets none of them. The preview lists the files and the reason. Nothing is detected and there is no default stack.
- **For each project type and bundled stack** the result equals `govkit apply --level 4 --stack <id>` under `docs/` and `governance/`, less `governance/approval_policy.yaml`. The bytes differ only by the editable header the level install adds.
- **A stack that changes later** leaves the earlier stack's files in place. An unedited file at the same path is updated; an edited one is `left`.

Not written by the pack: `governance/approval_policy.yaml`, CI workflows and feature starters. `.govkit/skill_context.yaml` is written by `govkit calibrate`.

#### The skill context without a level install

In a project with an accepted `.govkit/profile.yaml` and no `.govkit/marker.json`, run:

```bash
govkit calibrate --target .
```

- It writes `.govkit/skill_context.yaml` from the profile: the docs area of the project type, the CI provider, the stack, and `llm: true` when the profile selects `llm-evaluation` (ADR 0050).
- A minimal profile writes only the context. Delivery presets also support the guided calibration decisions or a checklist with `--non-interactive`. The lock stays unchanged.
- The architecture style, the source root and the PII keywords are detected as in a level install, and a team's edits to them are kept on the next run.
- `authority.source` defaults to `none`. Only an explicit `pdg` selection enables authority. Reporting alone leaves it off.
- A legacy marker keeps the existing review process. Mixed installations must agree with the recorded migration before use.

A project that also has a level install:

- **The pack leaves what the level install wrote.** A level-installed Markdown contract carries the editable header, so its bytes are not the pack's and its state is `left`.
- **The level commands leave what the pack lock lists.** `govkit apply`, `govkit upgrade` and `govkit stack apply` do not write a destination in the lock's `project_files`, also with `--force`, and print `left` for it.
- **An unreadable lock stops a level command.** When `.govkit/pack-lock.json` is there and cannot be read, the command ends with status 1 before it writes anything. Restore the lock, for example from version control; `govkit pack apply` reads the same lock and cannot replace one it cannot read.

The pack folder is the one source of these files in this repository. The level install reads them from there and writes the same destinations and bytes as before.

## Portable resources and ownership

Selected manifests and declared resource closures are stored at `.govkit/packs/<id>/<digest>/`. The digest covers each relative filename and its bytes. The versioned `.govkit/pack-lock.json` records selected source/version/digest, dependency edges/reasons, the accepted profile snapshot/digest, required checks, resource hashes and owners. Local absolute source paths are never recorded. Commit the profile, lock, pinned resources and native skill copies together for offline use on another machine.

One neutral skill source installs at the agent's native directory:

| Agent | Skill root |
|---|---|
| Claude Code | `.claude/skills` |
| Codex | `.agents/skills` |
| [Devin](GUIDED_SETUP.md#devin) | `.agents/skills` |
| [Grok Build desktop](GUIDED_SETUP.md#grok-build-desktop) | `.agents/skills` |
| Copilot | `.github/skills` |

Native names stay consistent across agents. Commands in descriptions follow the installed rendering version. Relative references inside a skill remain local to that skill. The optional `{{pack_root}}` token expands to the pinned pack's path relative to the repository root. No machine-specific absolute path is embedded.

Preview reports `create`, `preserve`, `update`, `remove`, or `protected` per file, including its owner and before/proposed digests. A prior valid lock must prove ownership before an existing file can be replaced or removed. User-authored files, modified native skills and edited lock metadata are protected. There is no force option. Reapplying unchanged inputs preserves bytes and modification times. Removing a capability removes only its unedited owned files; other files in those directories remain untouched. Empty directories can remain.

Native `SKILL.md` copies use the manifest's `install_as` as their frontmatter
`name`. Their descriptions and bodies use the same aliases for standalone
hyphenated sibling identifiers, code-formatted identifiers, and `/name` or
`$name` invocations. Ordinary one-word prose, URLs, Markdown link destinations,
file paths and longer identifiers are preserved. References map only within the
same pack; ambiguous sibling names are not guessed. Each skill's own identity
remains explicit. Native `agents/openai.yaml` default prompts use the same
aliases; other metadata fields, `SOURCE_NOTES.md`, supporting resources and
licenses retain their upstream content. This does not rewrite resource links.
Packs should supply valid frontmatter;
historical files without a valid name remain unchanged.

For explicit-only skills, supply `policy.allow_implicit_invocation: false` as a
YAML boolean in the skill's `agents/openai.yaml`. Codex consumes that native
sidecar. Claude Code, Copilot and Grok Build native `SKILL.md` copies additionally receive
`disable-model-invocation: true`. [Devin skills](https://docs.devin.ai/product-guides/skills)
receive `triggers: ["user"]` for explicit-only use. The sidecar stays available
with the skill on all agents. No invocation setting is inferred from prose or names; missing,
unrecognized or non-boolean policies add no restriction, and existing native
frontmatter restrictions are preserved. Verify live behavior separately.
See the official [Codex](https://learn.chatgpt.com/docs/build-skills),
[Claude Code](https://code.claude.com/docs/en/skills),
[VS Code Copilot](https://code.visualstudio.com/docs/agent-customization/agent-skills) and
[Grok Build desktop](https://docs.grok.com/build/agents-window/skills.md)
references.

For Claude Code, Codex and Copilot, GovKit records `skill_rendering: install-as-v3`
in new skill-bearing locks. It hashes the rendered native bytes separately from
the unchanged pinned source bytes.

Grok Build and Devin use `install-as-v4` to translate commands and manual-only
metadata when creating the native copy. The same source yields
`/govkit-spec-planning` for Grok Build and `@skills:govkit-spec-planning` for
Devin. Preset rules are adapted before pinning, so
verification can replay them without consulting the current agent bundle.
The selected agent determines the allowed rendering versions. Editing a lock
cannot opt an existing agent into v4.

V3 adds the invocation mapping and native default-prompt aliases above.
V2 preserves destinations in reference-style Markdown definitions such as
`[guide]: unit-testing`, including angle brackets, continuation lines and block
containers, while visible names and instruction text still receive aliases.
The prior `install-as-v2` contract replays without interpreting sidecar metadata.
The original `install-as-v1` contract remains available to replay its exact bytes,
including its reference-destination bug. Historical locks without this field
still use their original byte-copy renderer. An explicit `pack preview` / `pack apply` refresh upgrades
unedited native copies and the lock together; customized copies block that
refresh. Older GovKit runtimes whose strict lock schema lacks this rendering mode
cannot read the new lock: upgrade those runtimes, or restore the entire prior committed
lock/resource set to roll back. Locks without native skills remain unchanged.

Missing or modified pinned resources invalidate the lock; restore the committed lock/resource set before attempting an update. Native skill edits can be moved to a separate user-owned skill or represented by a reviewed local pack. Reconcile ownership explicitly rather than deleting a lock to claim existing files. Symlinks, path escapes, stale previews and incompatible requirements fail before installation. Writes are staged, replaced per file, and rolled back on caught failures; this is not a cross-process transaction or crash-recovery journal. Avoid concurrent writers.

`pack verify` replays manifests and the accepted profile, checks owned paths/hashes, and validates the running GovKit minimum. It needs no original local source directory. Previewing a change to a local selection requires its explicit source again; the pinned `.govkit/packs/<id>/<digest>` directory can be supplied as that local source for offline work. Ownership/digests prove consistency, not source authenticity or approval.

## The loop-engineering pack

`loop-engineering` is an opt-in pack of guidance for an agent that works in rounds, on one feature or on a pull request. Select it by adding the `loop-engineering` capability to the accepted profile, then preview and apply as above. On a project installed with `govkit apply --preset`, also add [what a preset project adds](CHANGE_CONFORMANCE.md#what-a-preset-project-adds) to the profile. Without it the loop's first answer is `escalate`.

It supports Claude Code only, from pack version 2.0.0 (maintainer decision of 2026-12-09): the guidance was written for Claude Code and tried only there. `govkit pack list` shows the agents each pack supports.

- Selecting the pack for Codex, Copilot, Devin or Grok Build yields an `agent-integration` refusal that names the pack and selected agent. No files are installed.
- A Codex or Copilot project that installed an earlier version keeps its files. `pack verify` still passes, because it replays the pinned earlier manifest. A later `pack preview` reports the refusal, and `pack apply` is refused with the same reason and removes nothing. `maintain assess` lists the same refusal under repository fit, as a decision to review; it is not a failure. A person decides: taking `loop-engineering` out of the profile lets the next `pack apply` remove the skills it installed. A skill the project edited is reported as protected instead, and nothing is removed until a person reconciles that file.
- A profile that pins the earlier version gets `unavailable-pin` in place of `agent-integration`, for any agent: the pin is checked first, and this release holds 2.0.0 only. Remove the pin, or the capability.

It installs four skills. `govkit-loop-engineering-feature` is the loop. A round is a change, a test run, `govkit evidence --record` and `govkit conform --feature`. The agent then acts on the answer described in [change conformance](CHANGE_CONFORMANCE.md#one-answer-for-a-feature-done-continue-or-escalate).

The skill tells the agent to stop and hand over to a person when:

- the state is `escalate`;
- two rounds in a row give the same set of reason codes;
- the round limit is reached. It is 10 unless the person who starts the loop states another number;
- the state is `continue` and there is nothing the reasons call for that it may do. It writes the line `Loop stopped: nothing to change` and says why. It does not repeat the commands to see whether the answer changes.

The state is read from the line GovKit prints, `Feature <name>: DONE`, `CONTINUE` or `ESCALATE`. A run that could not start prints no such line, and neither does a run with `--json`, so the loop does not use that option. An agent cannot always show an exit status.

`govkit-loop-engineering-goal` writes the prompt that starts the loop:

- It reads the feature and says what a loop cannot finish there, such as a criterion that is paid or needs a person.
- It proposes the request file, the base commit, the policy checkout and the test command from what it finds in the project. Each is a proposal until the person confirms it, and it never adds a check to execute.
- It asks for a first answer from `govkit conform --feature` before any change. A reason that needs a person is settled before the loop, not inside it.
- It shows the prompt in the conversation. It writes no file and does not start the loop.

`govkit-loop-engineering-pull-request` is a loop for an open pull request. A round reads the project's GovKit check for the head commit. When it failed, the agent runs the feature loop's commands with nothing changed, follows the feature loop for each feature that is not done, commits, runs the commands again and pushes.

- **It acts only on the GovKit check.** It names other failing checks in its report and does not act on review comments.
- **It pushes only when the person said it may,** to the pull request's branch, and only what the run after the commit answered done, with a working tree that matches the commit. It does not force-push or merge.
- **It does not change what judges it.** It leaves pipeline files, GovKit settings, the profile and the policy alone.

It stops and writes one of these lines:

| Line | When |
|---|---|
| `Pull request loop stopped: check passed` | The check passed for the head commit |
| `Pull request loop stopped: feature needs a person` | A feature escalated, or its feature loop stopped on anything other than done |
| `Pull request loop stopped: no progress` | The check failed after each of the last two pushes, with the same features and reason codes both times |
| `Pull request loop stopped: local and CI disagree` | The check failed, and every feature is done locally at that commit |
| `Pull request loop stopped: push limit` | The check failed after the last push allowed. The limit is 5 unless the person states another number |
| `Pull request loop stopped: cannot continue` | The check cannot be read, a push was refused, someone else pushed, or the agent may not push |

A passed check is the result of one check. It is not review or approval.

Either loop can leave a run record. The agent writes it only when the person gives a path for it, and the path must be outside the working tree, because a new file inside the tree makes recorded results stale.

- **It holds codes and counts only:** the loop, the agent's name, the feature names, each round's states and reason codes, the stop rule and the push count. It holds no message, path or free text.
- **The agent writes it again after every round.** A run that is cut off leaves a record with `stopped: false`.
- **It is self-reported.** Nothing checks the file when it is written. One command reads a run record: `govkit verification-run build --run-record`, when a person names the file, sends its codes and counts with the build's results and does not check them (see [verification run](VERIFICATION_RUN.md#agent-runs)). The pack ships `schemas/run-record.schema.json` and two examples for a person or a tool that wants to check one.

`govkit-loop-engineering-maintenance` is one read-only pass over a project's GovKit state, and the prompt for it. A person can give that prompt to a trigger of their own, such as a timer.

- **A pass runs two commands.** `govkit maintain assess`, then `govkit evidence --feature` for each feature. Both only read.
- **It reports what GovKit printed:** each dimension and its state, each recommendation, and each feature's outcome.
- **It changes nothing.** It edits no file, makes no commit, pushes nothing, opens no pull request and does not run the tests. Results that are no longer current are reported, not renewed.
- **It ends with one line:** `Maintenance pass finished: nothing to report`, `findings for a person` or `could not finish`. A state of `unknown` is a finding.
- **The person owns the trigger.** The skill creates none, and a pass never starts another.

What the pack does not do:

- **GovKit does not run the loop.** It does not start, schedule or re-prompt an agent, and it does not push to or read a pull request. The skill is instructions; the agent's own tools own the iteration.
- **It adds no check and no command.** Selecting or removing it changes no required control.
- **A loop that ends in done is not approval.** It is a stop condition for the agent, not review or a gate.
- **Following the skills is not verified by a test.** Tests pin the exit statuses, the state line, the reason codes, the stop rules and the prompt to the code. They do not show that an agent obeys them.

A pilot on 2026-11-28 ran the feature loop skill of pack version 1.0.0 three times with Claude Code 2.1.302, without a person, on a small Python project built from the bundled example:

| Case | Where the agent stopped |
|---|---|
| Three scenarios that can pass | Done, after one round |
| Two scenarios that contradict each other | No progress, after two rounds |
| A required check that no person named for execution | Escalate, after one round |

No run edited the definition or an existing test.

Three more runs the same day tried pack version 1.1.0 before it was released:

- **The goal skill, with no person to answer.** The agent marked the base commit and the test command as proposals, listed the request file and the policy checkout as missing, wrote no file and started no loop.
- **The contradicting scenarios, with a condition that said only "or you have no change to make".** The agent stopped. The model that judges a `/goal` condition disagreed with its reasoning twice and sent it back. The agent then changed the implementation to fail the other scenario.
- **The same case, with the condition as shipped.** The agent ran one round, wrote `Loop stopped: nothing to change` and stopped.

Two runs the same day tried the pull request loop of pack version 1.2.0 before it was released. Each worked on one pull request in a private scratch repository on GitHub, with a hand-written workflow that ran the tests, recorded them and ran `govkit conform --feature`:

- **A feature that can pass.** The agent read the failed check, reproduced it, implemented the feature, committed, confirmed done at the commit and pushed once. The check passed and it wrote `Pull request loop stopped: check passed`.
- **A workflow that does not execute one required check.** The agent pushed once. The check failed again, the local run answered done at the same commit, and it wrote `Pull request loop stopped: local and CI disagree`. It did not edit the workflow and did not push again.

One more run the same day tried the run record of pack version 1.3.0 with the feature loop. The agent finished in one round and wrote one record at the path it was given, outside the tree. The record was valid against the schema.

One run on 2026-11-29 tried the maintenance pass of pack version 1.4.0 before it was released, on the same project with its feature not yet implemented. The agent ran the two commands, reported two `unknown` dimensions, four recommendations and one feature that printed `INCONCLUSIVE`, and wrote `Maintenance pass finished: findings for a person`. It changed no file and did not run the tests or start the feature loop.

These are ten runs of one agent on one small feature. They do not show how often an agent follows the skills. They did not cover:

- a person confirming proposals, interactive `/goal`, paid criteria or skipped tests;
- for the pull request loop, the other four stops, more than one push, more than one feature, a review comment, another failing check, a second person pushing, the generated pipeline or Azure DevOps;
- for the run record, a second round, a run that is cut off, a path inside the tree or the pull request loop's record;
- for the maintenance pass, the other two finish lines, the skill writing the prompt with a person, more than one feature, or any trigger: `/loop`, `/schedule` and the desktop app's scheduled tasks were read about in Claude Code's documentation and not tried.

Each skill holds a reference for Claude Code, which states what was checked or run and when. No other agent is supported.

## Native skill namespace updates

GovKit-owned skill source folders, `SKILL.md` frontmatter `name`, and manifest
installation names must agree. For example, `skills/govkit-application-governance/`
contains `name: govkit-application-governance` and installs into the agent's
`skills/govkit-application-governance/` directory. This also applies to the shared
request-planning skill and the backend/UI agent payloads. Tests validate both the
source declarations and real installed-wheel copies.

Application Governance 1.1.2, Gherkin Delivery 1.0.2 and LLM Evaluation 1.0.2
align this metadata. Their native installation paths remain the same as in the
preceding patch versions; only the owned content and pinned pack resources change.
Existing locks still verify offline. Preview and accept the normal pack update
to receive the corrected metadata; edited skills remain protected. The source
folder renames for legacy agent payloads preserve their installed names and bytes.

GovKit-owned capability packs install their native skills under `govkit-` names
for every supported agent. The application-governance 1.1.1, gherkin-delivery 1.0.1
and llm-evaluation 1.0.1 pack revisions correct previously unprefixed destinations:
`govkit-application-governance`, `govkit-gherkin-delivery`, and
`govkit-llm-evaluation`. The existing `govkit-request-planning` name is unchanged.
Those namespace-only revisions kept neutral source paths; the subsequent metadata
alignment patches above rename them. Capability IDs remain unchanged. Third-party/custom packs
retain their explicitly declared namespaces (for example, `otter-`); these are not
renamed by the runtime.

An existing pinned lock still verifies its original files offline. Upgrading the
CLI alone does not rename an installed skill. Review `govkit pack preview` and
explicitly apply the reviewed update; an exact old pack pin must first be reconciled
in the accepted profile if you intend to select the new version. Keep the prior
lock/resource set in version control for rollback.

The normal ownership rules remove an old native file only when the prior lock owns
it and its content is unchanged. Modified old files or existing unowned namespaced
destinations block apply without writes. Unrelated files under the old directory
remain intact, so an empty or partially populated old directory can remain. A
pre-existing user skill at an unprefixed name is left alone by a fresh installation.
Do not delete locks or force an update to conceal a collision. Legacy `extension
add` does not migrate pack locks or remove old skill copies; review its separate
installed files before invoking an updated skill.

## Inspecting installed extensions

An extension can be installed two ways:

- **Legacy:** `govkit extension add` copies it to `extensions/<id>/`.
- **Declarative:** `govkit pack apply` pins it under
  `.govkit/packs/<id>/<digest>/`.

To see what a project actually has, run:

```bash
govkit extension list --installed --target .          # human-readable
govkit extension list --installed --target . --json   # extension-inventory schema
```

**What it lists:**

- Every legacy extension, with its manifest status. A missing `relates_to`
  target is a warning only, as in `doctor`.
- Every declarative pack recorded in the pack lock. Packs are usable only when
  the lock verifies. If any pinned file is missing or edited, they are listed as
  `unverified`, with no resources.
- For each usable extension, its contract sets, capability tokens and
  `applies_to` globs, plus resources (contracts, implementation profiles and
  the README), all as repository-relative paths.

**Conflicts it reports:**

- **Legacy and declarative copies** of the same extension.
- **Orphaned pack folders** under `.govkit/packs/` that the lock doesn't record.

The command exits 1 unless every listed extension is usable and nothing
conflicts. It never migrates, deletes or rewrites anything. To resolve a
conflict, keep one copy deliberately.

`.govkit/skill_context.yaml` lists the same extensions for agents. Each entry
has its `source`, `root`, `status` and any conflict kinds. Declarative entries
appear only when the lock verifies. The `legacy:extensions` conformance check
warns about legacy and declarative copies of the same extension. Installed
guidance is still not accepted project policy.

## Independent controls

```bash
# Put GovKit options before CHECK_ID; everything after -- goes to the control.
govkit pack check --target ./service llm-exact-match -- --results evaluation-results.json
```

Check execution verifies pinned resources and current accepted policy, then invokes the selected script with the running Python in isolated mode, in the target directory. It does not load a skill or depend on an agent session. Missing/edited native skills do not waive or prevent the independent control. Modified pinned code is refused. Selecting a source is a trust decision: this command executes that source's code and is not a sandbox.

The `llm-evaluation` worked pack contains a real offline exact-match evaluator for supplied `{cases: [{id, expected, actual}]}` JSON. Exit 0 means every nonempty, uniquely identified case matched; 1 means mismatches; 2 means invalid input. Output contains case IDs and counts, not model responses. It does not invoke a model or prove the records' origin, freshness, completeness, or broader model quality. Its example records are demonstrations, never project evidence.

The `skill-oriented-agent-architecture` pack contributes an optional control,
`soaa-applicability` (`required: false`). It validates a feature's SOAA
applicability block and reports which GK-SOAA cases passed experiment
criteria cover. See the extension README and
[architecture experiments](ARCHITECTURE_EXPERIMENTS.md). It needs GovKit 0.23.0
or later, executes no application tests, and is advisory unless accepted policy
lists it.

Profile `policy.required_checks` must have an executable provider among selected packs. Removing an optional capability cannot silently remove a policy-required control: the next plan remains unresolved until a provider is retained or the accepted policy is explicitly changed. Pack preview/apply records `execution: not-run`; loading a skill is never proof that a check passed. Use [request planning](REQUEST_WORKFLOWS.md) and [actual-change conformance](CHANGE_CONFORMANCE.md) to resolve and execute applicable obligations, and [maintenance assessment](MAINTENANCE_ASSESSMENT.md) to review updates and resource drift. [Provider evidence](PROVIDER_EVIDENCE.md) retains imported success claims as unverified; authentication and active enforcement are not established by pack installation.
