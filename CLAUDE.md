# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is (read this first)

This repo is the **source for `govkit`**, a Python CLI that installs governance artifacts into *other people's* projects. It now demonstrates limited self-hosting through the explicit `.govkit/profile.yaml`, source policy, generated resolution and empty pack lock. It selects no consumer packs or agent skills, has no legacy marker, and does not use the consumer `features/` workflow. Follow [source self-hosting](plans/SOURCE_SELF_HOSTING.md); do not run blanket `govkit apply` here.

The installer/payload distinction still governs development. The tree splits into two kinds of product content:

- **The installer** — `cli/*.py`. Real Python source. This is the code you test and lint.
- **The payload** — `agents/`, `docs/`, `governance/`, `ci/`, `features/`, `extensions/` (the contract documents are under `extensions/architecture-contracts/`). Markdown specs, YAML configs, Gherkin, and JSON schemas that `govkit apply` copies into a target project. Editing these changes what *users* receive, not how the CLI behaves.

`.govkit/`, `plans/` and the source Tests workflow are source-specific configuration/guidance. Local self-hosting executes a bounded profile-test suite and source pipeline contract through canonical conformance; protected-caller and semantic architecture evidence remain unknown. Select a separately reviewed policy snapshot, request and base explicitly. The recurring maintenance request must not relabel arbitrary implementation work as low impact. Keep test-first development and the full delivery checks below.

When a task says "fix the API conventions" or "update the spec-planning skill," you are almost always editing **payload**, not the installer. When it says "apply is writing the wrong marker" or "doctor crashes," you are editing the **installer**.

## Commands

```bash
pip install -e ".[test]"      # development install with test dependencies
./run_tests                   # fast tier = pytest -m "not e2e"; takes several minutes
./full_test                   # fast loop, then the e2e tier — same coverage as CI's plain `pytest`
pytest                        # full suite, including tests requiring external toolchains
pytest tests/test_doctor.py                          # one file
pytest tests/test_doctor.py::TestRunDoctor           # one class
pytest -k parity                                     # by keyword (parity checks span several files)
ruff check cli/ && ruff format cli/   # lint + format (fix=true is on; scope to changed files, never a dir-wide run)
govkit list                   # smoke-run the CLI after an editable install
```

Ruff has `fix = true` in `pyproject.toml`, so `ruff check` **rewrites files**. Scope it to the files you changed rather than the whole tree, or it will reformat unrelated code into your diff.

### Local end-to-end smoke (PowerShell, Windows)

```powershell
.\scripts\smoke.ps1 -Agents claude-code -Levels 4 -Force   # apply+validate across agent×type×level
```

Bootstraps its own `scripts/.venv/` (gitignored) and writes sandboxes under `scripts/projects*/`. See [scripts/README.md](scripts/README.md). L4/L5 `validate` is **expected to fail** in these sandboxes — the script writes its own `hello_world_api` feature with only the three spec inputs, omitting `plan.md` / `architecture_preflight.md`. `govkit init` starters ship both files.

## Delivery review

CodeRabbit reviews each PR. Evaluate its findings, including outside-diff findings in review bodies, and fix verified bugs test first; reply on the PR with the actual result or the reason for declining. Do not claim a review completed that did not run. Keep the implementation plan and issue status current, then follow the user's standing commit/push/PR instruction. Merging requires separate authorization.

## Installer architecture (`cli/`)

The CLI is deliberately layered so command modules depend **inward** only, avoiding import cycles:

- **`paths.py` — the dependency-free kernel.** Every module resolves bundled-asset locations (`AGENTS_DIR`, `EXTENSION_PACKS_DIR`, `REPO_ROOT`) through it. It imports nothing internal. **Reference attributes at call time (`paths.AGENTS_DIR`), never `from .paths import AGENTS_DIR`** — tests monkeypatch these attributes to point govkit at a fake bundle, and a copied binding won't see the patch.
- **`govkit.py` — dispatch only.** Each subcommand lives in its own `cmd_*.py` (or `doctor.py`/`calibrate.py`) module exposing a `register(subparsers)` that binds its handler via `set_defaults(func=...)`. Adding a command = new module + append to `_REGISTRARS`.
- **Domain modules** — `manifest.py` (loading, prompts, and compatibility selection facade), `legacy_resolution.py` (legacy levels and ordered manifest selection), `resolution.py` / `resolution_models.py` (pure explicit-requirement resolution and typed plans), `marker.py` (`.govkit/` read/write), `stack_select.py`/`overlay.py` (stack overlays), `detect.py` (repo inference), `headers.py` (edit-protection markers), `install_common.py` (copy loop shared by apply + upgrade), `extensions.py` (extension-pack discovery), `extension_inventory.py` (read-only view of installed legacy and lock-verified declarative extensions, with conflicting copies; backs `extension list --installed` and skill-context extension facts).

The resolution foundation is described in [ADR 0001](plans/decisions/0001-resolution-boundaries.md). `resolution.py` accepts explicit typed inputs and returns versioned plans; it performs no filesystem access, network access, printing, or process exits. Keep level interpretation in the legacy boundary. A selected resource/check or a plan's `ready` property is not approval to overwrite a file or evidence that a control ran.

`profiles.py` validates versioned desired profiles and replayable resolution records using bundled JSON Schemas and typed inputs. `profile_store.py` previews/applies only the two profile metadata files, preserving project-owned content and the legacy marker. `cmd_profile.py` exposes the dedicated preview/apply commands. [ADR 0002](plans/decisions/0002-profile-materialization.md) and the [profile guide](docs/DECLARATIVE_PROFILES.md) describe authority, ownership and runtime dependency choices. Request routing lives in `workflows.py`; release/maintenance assessment lives in `release_metadata.py` and `maintenance.py`. When changing a profile schema, keep the embedded resolution-schema definitions and every paired example aligned; tests enforce this parity and runtime replay.

### Two behaviors that recur across the codebase

**Bundled-asset path resolution (dev vs. wheel).** In an editable install, assets are read from the repo root (`agents/`, `extensions/`). In the built wheel, `pyproject.toml`'s `force-include` remaps them under the `cli/` package (`agents/`→`cli/agents/`, `extensions/`→`cli/ext/`, etc.). `paths.py` has the `if (_HERE / "agents").exists() else _HERE.parent / "agents"` fallback for exactly this. **Consequence:** editable-install tests can pass while the wheel is broken (missing force-include). The `wheel-smoke` job in `.github/workflows/test.yml` builds a real wheel and installs into a clean venv to catch this — mirror it if you touch packaging or add a new bundled asset dir. The compact `cli/ext/` asset root preserves the Windows wheel path budget; `extensions/` ships there, **not** `cli/extensions/` — the latter name is the discovery *module* `cli/extensions.py`.

**File categories + edit-protection.** `apply`/`upgrade` treat installed files in three categories with different overwrite rules: **agent config** (govkit-owned namespace — always overwritten), **governed contracts** (write-once on apply, overwritten on upgrade), and **project artifacts** (never overwritten once present). User edits to governed docs are detected by content: the `<!-- govkit:editable -->` header (`headers.py`) records a SHA-256 of the installed body, and a differing body hash means user-edited (headers without a `hash:` field — pre-hash installs — fall back to file mtime vs. the marker's `applied_at`); `--force` overrides. govkit **never** writes or touches a file the user authored.

## Payload architecture

### Three agents, enforced parity

The payload ships for three agents — `agents/{claude-code,codex,copilot}/` — that install to different locations (`.claude/`, `AGENTS.md`+`.agents/`, `.github/`) but must stay behaviorally identical. **The test suite enforces parity.** In particular, a skill's `SKILL.md` frontmatter (`name:`, `description:`) must be **byte-identical** across all three agents. When you add or change a skill, rule, or governance doc, **change it for all three agents in lockstep** and run the parity tests (`pytest -k parity`, plus `tests/test_agent_skills.py`, `tests/test_govkit.py`). Do not claim a per-agent gap without diffing the three inventories first — they are meant to match.

Skills follow the **Open Skills** standard: frontmatter is `name`+`description` only (no `argument-hint:`, no `user-invocable:`, no `$ARGUMENTS`). Feature names are derived from natural language. Skills install with a `govkit-` prefix (`.claude/skills/govkit-spec-planning/`) so they never collide with a user's own skills.

For GovKit-owned skills, keep the source folder basename, `SKILL.md` frontmatter `name`, and manifest installation basename identical (including `govkit-` and any `ui-` qualifier). Preserve native installation paths when reorganizing sources. Vendored upstream skills have a separate provenance/sync contract; do not silently rewrite them as part of first-party payload maintenance.

Native vendored skills may map an explicit upstream `agents/openai.yaml` policy into agent-specific metadata: boolean `allow_implicit_invocation: false` adds `disable-model-invocation: true` for Claude/Copilot, while Codex consumes the sidecar. This is a deliberate exception to the first-party frontmatter restriction. Preserve raw source/pinned bytes, alias native default prompts and keep historical renderer versions replayable; see `docs/CAPABILITY_PACKS.md`.

Shared first-party skill bodies can select installed-type prose with flat, whole-line `<!-- govkit:docs-area data -->` / `<!-- /govkit:docs-area -->` sections (`backend`, `data`, or `ui`). `skill_templating.py` selects the known docs area before expanding path tokens; missing/unknown context leaves sections visible. Do not nest sections. Apply/upgrade recopy the bundled source before rendering. Keep all three agent sources aligned and exercise real installs plus the installed-wheel instruction tests.

### Variant manifests

Each agent's `manifest.json` declares install sets as **variants** keyed by options (`level` ∈ {3,4,5}, `type` ∈ {api,cli,ui-react,ui-angular,ui-nextjs,data}, `ci` ∈ {github,azure}). `manifest.py` expands the bundled `ci_catalog` reference from `governance/ci/legacy-selection.json`, then merges/replaces variant declarations (`by_type`, `by_stack`) into a concrete `(files, shared, governed)` list. Keep shared CI dispatch in that table; custom inline `variants.ci` manifests remain supported. Never combine inline CI and a shared reference. A flat `files` format is retained for legacy/custom agents (`_apply_legacy_install`). The chosen options are recorded in the target's `.govkit/marker.json` so later commands (`calibrate`, `doctor`, `validate`, `upgrade`) need no re-specification.

### Maturity levels are additive

L3 ⊂ L4 ⊂ L5. **L3** = agent rules + architecture contracts, no `features/` dir (`govkit init` errors, `validate` no-ops). **L4** adds five common feature artifacts; UI types require `design.md` as a sixth. **L5** adds GenAI-ops contracts via `extensions/`. Only the governance file is re-issued per level; lower-level files are never replaced by higher levels.

### Stack overlays

Only 6 architecture docs vary per backend/data stack (`TECH_STACK.md`, `API_CONVENTIONS.md`, `TESTING.md`, `LAYER_IMPLEMENTATION.md`, `SECURITY_AUTH_PATTERNS.md`, `OBSERVABILITY_PORT_CONTRACT.md`). They live in `cli/stacks/<id>/` with an `overlay.yaml`, and the `architecture-contracts` pack holds a copy of each under `stacks/<id>/`. Everything else under `extensions/architecture-contracts/docs/` is stack-agnostic baseline. `govkit stack apply <id>` swaps overlays post-install, respecting edit-protection.

UI project types are standalone and reject both `--stack` and
`govkit stack apply`. `ui-nextjs` uses its own server-first API-first payload;
direct SQL/database dependencies are a non-waivable boundary enforced by
doctor D016. The `nextjs/` docs folder is intentionally larger than `react/`
and `angular/` — its extra docs are server-first concerns with no SPA
equivalent. Do not replicate them for parity; see
`extensions/architecture-contracts/docs/ui/architecture/README.md`.

## When changing behavior, keep the payload internally consistent

A change is rarely one file. Changing a schema means updating starter templates and worked examples that must still validate against it. Changing a CI gate template means updating both `ci/github/` and `ci/azure/` and `ci/README.md`. Changing an architecture doc that agents read means reflecting it in the affected skills/rules. Tests assert this cross-consistency (`tests/test_schemas.py`, `tests/test_fixtures.py`, the per-extension tests). The commit convention is `type(scope): description` with types `feat|fix|docs|test|refactor|chore`.

### Declarative packs

`govkit profile` saves metadata; `govkit pack` separately resolves and installs pinned resources and native skills without a legacy marker. See `docs/CAPABILITY_PACKS.md` and ADR 0003. Keep the strict manifest/profile/lock schemas synchronized, and verify payload resources from a clean wheel. Agent-neutral pack skill sources live under `extensions/`; do not create three divergent copies. Pack resources, examples and detection are not accepted project policy.

### Planning skills in the gherkin-delivery pack

`extensions/gherkin-delivery/` carries the six planning skills so a profile-only project can plan (#320, ADR 0046).

- **Four copies, kept equal.** The pack copy and the three agents' level-install copies of each skill are byte-identical; `tests/test_gherkin_delivery_planning.py` keeps them so. Change all four together.
- **`project_types` on a skill entry** selects it by the profile's `repository.project_type` and writes its `SKILL.md` for that docs area through `expand_skill_tokens`. A skill without the key is never rendered that way: existing packs must install the bytes they installed before.
- **`level_install: true`** lets `govkit pack` leave a copy its lock does not own and record it in `skills_left`. It is never a way around protection: a skill the lock owns is still protected when edited, and a lock that leaves another skill is refused.
- **No change without the keys.** `skills_left` and a preview's `notices` exist only when there is something to state. Keep other locks and previews byte-identical.
- **`expand_skill_tokens` is replayed by locks now.** A change that alters a typed skill's bytes needs a renderer version.
- **`govkit extension add` skips a skill with either key,** also with `--force`.
- **The pack needs GovKit 0.25.0,** the first version that reads the two keys (ADR 0046). Do not lower its `govkit_min_version`: an older GovKit would install all six skills unrendered.
- **Not done.** The `architecture-contracts` pack is selected on its own, and `.govkit/skill_context.yaml` is written only when a person runs `govkit calibrate`. The skills' section `## Project contracts that are not installed` covers a missing file. Nothing removes the level install's skills.
- **Keep aligned.** The manifest, the pack README, both schemas, `tests/test_pack_typed_skills.py`, `tests/test_gherkin_delivery_planning.py` and `tests/wheel_pack_smoke.py`.

### Project files from a pack

A pack resource may state `install_to` and be written into the project (#352, ADR 0047), for some `project_types` and `stacks` (ADR 0049). `plans/CONTRACTS_THROUGH_PACKS_PLAN.md` is the plan; C1 built the mechanism and the `architecture-contracts` pack uses it.

- **The lock does not own a project file.** It is never in `files` or `owners`, never `protected` and never drift. `project_files` holds the digest of the pack's bytes.
- **`project_files` comes from the manifests and the profile alone.** Do not record there what was found in the project: the lock must replay.
- **Four states:** `write`, `update`, `current`, `left`. `update` only when the file's bytes equal the digest the replaced lock recorded. They and `duplicate-project-file` are a public contract: add, never rename.
- **`left` never stops an apply,** and a project file is never deleted.
- **No header is added.** The bytes written are the pack's.
- **No key, no change.** Keep every other lock, preview and verify report byte-identical.
- **Level commands leave what the lock lists** (C-D11, ADR 0048). `pack_left.py` reads `project_files` from the lock as data; `copy_governed_or_shared`, `apply_overlay` and `install_agent_file` skip those destinations, also with `--force`. A lock that cannot be read stops `apply`, `upgrade` and `stack apply` before they write; never read it as empty.
- **A known limit, pinned by a test.** A level install rewrites a pack skill for every project type that still holds a `{{docs_area}}` token. Do not ship one in a bundled pack.
- **Keep aligned.** Both manifest schemas, the lock schema, `tests/test_pack_project_files.py`, `tests/test_pack_stack_files.py` and the project-file scenario in `tests/wheel_pack_smoke.py`.

### The architecture-contracts pack

`extensions/architecture-contracts/` holds the architecture and evaluation contracts, the planning templates and copies of their schemas (#352, ADR 0048). It is both a pack and the source the level install reads.

- **One source.** `docs/backend/`, `docs/data/`, `docs/ui/` and `governance/{backend,ui}/templates/` exist only in the pack folder. Edit them there. Installed paths did not change.
- **`install_common.bundled_source` finds a governed or shared entry** in the pack folder first, then under `paths.REPO_ROOT`. The agent manifests name destinations and did not change; do not add the pack path to them.
- **The pack holds a bundled manifest's entry whole or not at all.** A folder that exists both in the pack and under the bundle root, which only a custom manifest names (`governance/`, `docs/`), is copied from both by `bundled_sources`.
- **Nine schemas are copies.** The CLI loads them from `governance/` at run time, so they stay there and the pack copy is kept equal by a test. Change both.
- **What it writes** equals `govkit apply --level 4 --stack <id>` for every project type and bundled stack, less `governance/approval_policy.yaml`. A test runs both installs for all three agents.
- **Stack files are chosen by the profile's `repository.stack`** (ADR 0049): a resource states `stacks`, only with `install_to`. No stack, or one no entry names, selects none and adds a notice. Never detect a stack and never add a default.
- **`stacks/<id>/` holds copies of `cli/stacks/<id>/`,** which `govkit stack apply` still reads. Change the overlay's file and copy it; add a resource entry for a new document or stack. A test compares bytes and entries with every `overlay.yaml`.
- **The five boundary-check references live in the pack folder** and are stated for the stack `governance/ci/legacy-selection.json` gives them.
- **One destination, several entries** is allowed only for stacks that do not overlap.
- **A new file in the pack folder needs a resource entry** with `install_to` equal to its path and the right `project_types`. A file under `stacks/<id>/` is the exception: its `install_to` is the destination its `overlay.yaml` in `cli/stacks/<id>/` states, with `stacks: [<id>]`.
- **Migration.** The proposed profile does not select the pack; a person may add it. A migrated project's contracts are then `left` or `current`. A project file the migration wrote is listed in the receipt's `project_files`, never in `created`, and rollback leaves it; `tests/test_migration_contracts.py` keeps this.
- **Keep aligned.** The manifest, the pack README, `tests/test_architecture_contracts_pack.py`, the pack list and the level-install scenario in `tests/wheel_pack_smoke.py`, and the guide section.

### The skill context from the profile

`skill_context.py` builds `.govkit/skill_context.yaml` from `ContextFacts` (#352, ADR 0050).

- **Two adapters.** `facts_from_marker` for a level install, `facts_from_profile` for an accepted profile. Add a configuration fact to the dataclass and both adapters, never by reading the marker inside the builder.
- **With a marker nothing changes.** `govkit calibrate` reads the marker, never the profile, and the bytes written must stay the same.
- **Without a marker it writes the skill context only.** No checklist, no decision, no marker, and no rendering of installed skills or rules: a pack's skill bytes must stay equal to its lock.
- **`authority` is `none` on the profile route** until the profile has the field (item 1 of #220). Do not read it from anywhere else.
- **The profile is read through `contained_file`.** Missing, a link or invalid is status 1 with nothing written.
- **Keep aligned.** `tests/test_skill_context_profile.py` and the calibrate step in `tests/wheel_pack_smoke.py`.

### The loop-engineering pack

`extensions/loop-engineering/` is an opt-in pack of guidance for working in rounds: on a feature against `govkit conform --feature`, and on a pull request against the project's GovKit check. See `plans/LOOP_READY_GATES_PLAN.md` (L11) and `docs/CAPABILITY_PACKS.md`.

- **GovKit does not run loops.** The pack is prose. Do not add a command, a check, a hook or anything that starts, schedules or re-prompts an agent.
- **Only the pack carries the word "loop".** Core options, schemas and commands are named for what they do.
- **The skill restates the code's contract.** Exit statuses, reason codes and their groups come from `feature_verdict.py`; `tests/test_loop_engineering_pack.py` keeps them equal. Change the code first, then the skill.
- **Stop rules are a maintainer decision:** escalate, the same reason codes two rounds in a row, no change to make after a `continue` answer, or the round limit (default 10). Do not change them without one.
- **A stop rule must be something the driver can read.** The no-change stop is the line `Loop stopped: nothing to change`. A condition that asks the driver to judge the agent's reasoning was overruled in the pilot.
- **The stop condition is the printed state line,** `Feature <name>: DONE`, `CONTINUE` or `ESCALATE`, not the exit status. A test ties it to `feature_verdict.render`; change that line and the skills together.
- **Four skills, for Claude Code only (#322).** The feature loop; `govkit-loop-engineering-goal`, which writes the prompt that starts it; the pull request loop; and the maintenance pass. The manifest's `agents` names `claude-code` alone, so a Codex or Copilot profile that selects the pack is refused at resolution with `agent-integration`, and nothing is installed. This is the one exception to changing all three agents together; no Codex or Copilot work is owed for these skills. An earlier Codex or Copilot install keeps its files; nothing removes them until a person takes the pack out of the profile. The Claude Code guidance is a reference file inside each skill. Check Claude Code's own documentation before changing it, and update the date it states.
- **The pull request loop acts only on the project's GovKit check.** It does not act on another check or on a review comment. It pushes only with the person's statement, to the pull request's branch, and only what a run after the commit answered done. Its stops are the lines `Pull request loop stopped: <rule>` and a push limit (default 5); these are maintainer decisions too. It reuses the feature loop's commands and never restates the reason codes.
- **The run record is self-reported.** The agent writes it, only at a path the person gave, outside the working tree, after every round. It holds codes and counts only: every string in the schema is an enum, a pattern or a time. Do not add a free-text field, a GovKit command that checks a record, or a default path. One command reads a record: `govkit verification-run build --run-record` (maintainer decision of 2026-12-09, #305), which copies its codes and counts and checks nothing; do not add a second reader. The schema's states, reason codes and stops must equal `feature_verdict.py` and the skills; `references/run-record.md` is byte-identical in both loop skills and its examples equal `examples/`.
- **The goal skill proposes and the person confirms.** It writes no file, starts no loop and never adds a check to execute. Its prompt and the Claude Code example must state the same condition; a test keeps them equal.
- **The maintenance pass reads and reports only.** It runs `govkit maintain assess` and `govkit evidence --feature`, and nothing that writes: no tests, no `--record`, no `conform`, no commit and no push. It ends with one line, `Maintenance pass finished: <rule>`; the three rules are a maintainer decision. `unknown` is a finding. The skill writes the prompt and never a trigger, a schedule or a file. Its dimension names, states and outcomes must equal the code; a test keeps them equal. It is not a loop for the defect route.
- **Not verified by a test.** No test shows that an agent follows a skill. The pilots of 2026-11-28 and 2026-11-29 were ten runs on one small feature, two of them for the pull request loop, one for the run record and one for the maintenance pass; no trigger was tried; do not claim more than `docs/CAPABILITY_PACKS.md` states.
- **Keep aligned.** The manifest, the pack README, the pack list in `tests/wheel_pack_smoke.py` and the guide section.

### Check and evidence foundation

`cmd_conform.py` renders the report assembled by `conformance.py` through typed models, an explicit registry/runner and legacy/pack adapters. See [ADR 0004](plans/decisions/0004-check-evidence-foundation.md) and [check reports](docs/CONFORMANCE.md). Required unknown/skipped/unconfigured evidence cannot pass; a validated result file does not authenticate its origin. Keep runtime schemas and examples aligned. Default inspection is offline and read-only: never use the migrating legacy marker reader in this path. Preserve the legacy commands' behavior through injected external boundaries. Pack execution requires explicit opt-in and is not sandboxed. Actual-diff routing is composed by `change_conformance.py`; `maintenance.py` reuses the canonical check/evidence contract.

### Brownfield discovery

`cmd_discover.py` renders bounded read-only observations from `discovery_scan.py` and decisions/previews from `discovery.py`. See [ADR 0005](plans/decisions/0005-brownfield-discovery.md) and [discovery](docs/BROWNFIELD_DISCOVERY.md). Observed docs/imports are not accepted policy; only explicit accepted profiles feed existing protected installers. Baselines are explicit caller-reviewed records, never written/accepted automatically. Incomplete/changed coverage cannot prove removal. Keep report schema, four bundled example repositories and runtime-only wheel smoke aligned. `maintenance_outcome()` uses I04's facts contract; actual-change conformance and canonical maintenance consume these observations without promoting them to accepted policy.

### Request workflow planning

`cmd_request.py` prints proposed templates and per-request plans. `workflows.py` resolves only validated snapshots; `workflow_store.py` owns bounded local reads and deterministic replay. See [ADR 0006](plans/decisions/0006-request-workflows.md) and [request workflows](docs/REQUEST_WORKFLOWS.md). Preserve additive policy/check requirements, existing defect eligibility, independent LLM evaluation and verified pinned guidance. Agent normalization stays outside the deterministic boundary. Planning readiness is not approval or conformance. Supplied scope observations do not replace actual Git capture in `change_conformance.py`. Keep schemas, eight examples and runtime-only wheel smoke aligned. An `experiment` reference escalates defect/bounded work to full-feature and adds the `experiment-record` artifact; requests without one must replay unchanged (`tests/fixtures/request-replay-v1`). `preset_sources.py` holds what a preset's own `govkit:preset/…` and `govkit:policy/…` references name. Only the profile's source and policy source are read from it, never a request's or a contract's. The content of a published revision is fixed: `tests/test_preset_loop.py` pins the digests, and a change needs a new revision. A preset writes no architecture contract, so `change:architecture` stays unknown until a person adds one.

### Architecture experiments

`experiments.py` assesses an optional per-feature `experiments.yaml` and the single `preflight_outcome` block in `architecture_preflight.md`. It is pure: callers supply parsed records, a digest reader and an optional clock. `experiment_store.py` owns bounded, contained, no-symlink reads, and returns `None` when a feature declares neither record. See ADR 0020 and `docs/ARCHITECTURE_EXPERIMENTS.md`.

- **What makes evidence stale.** A changed requirement, dependency or evidence file, edited criteria, re-pinned inputs or an expired result. A preflight relying on stale evidence is an error.
- **Rules that guard requirements.** `adopt` requires a pass. Narrowing behavior requires an accepted requirement change. The schema has no waiver field, and synthetic evidence never satisfies an application requirement.
- **What a clean assessment means.** The records are consistent and current. It is not execution or conformance.
- **Where it runs.** `govkit validate` reports experiment findings per feature, at any level; `--only experiments` runs just these checks. Errors FAIL. Outstanding or unknown findings WARN, or FAIL with `--strict`. Both `quality-gate.yml` templates run the non-strict `--only experiments` check when a non-starter feature declares either record. Every feature install ships both schemas.
- **Agent guidance.** The backend, CLI and data preflight, GenAI preflight, spec-planning and implementation-plan skills, the generic spec-compliance rule, the entry instructions, both preflight and plan templates, and the backend, CLI and data starters carry the loop, identically for all three agents. Starters ship `status: blocked` with the reason "Preflight not yet completed." UI payload is a later increment.
- **Request and change wiring.** An `experiment` request reference routes work to full-feature; `change_conformance.py` assesses the referenced records through `experiment_store` (errors FAIL, outstanding/unknown UNKNOWN) and honors a declared preflight outcome. It never executes experiments.
- **Keep aligned.** The schemas and the six example scenarios, together with their expected results. `tests/wheel_experiment_smoke.py` runs the loop (acceptance scenarios S1–S6) from a clean wheel for all three agents on the legacy and declarative routes.

### Feature-scoped validate and known failures

`validate_scope.py` runs the same checks as `validate.run_validation` for a `--feature` selection and classifies failures against a `--known-failures` record; `known_failures.py` owns the bounded record read, schema validation, digest and rendering. See ADR 0021 and `docs/KNOWN_FAILURES.md`.

- **No options, no change.** `cmd_validate.py` calls the legacy runner unless one of the four options is given. Keep that path byte-identical; identifiers and the new summary line belong to the scoped path only.
- **Identity.** Scope kind and name, check identifier, optional finding code. Never message text. Check identifiers (`FEATURE_CHECK_IDS`, `CHECKS_BY_SCOPE`) are a public contract: add, never rename. `_named_checks` is the single source for both runners and for `check_adapters`.
- **Authority.** GovKit never writes or accepts a record. An unusable record stops the run and is never read as empty. A valid record or a matching digest is not evidence of review.
- **Resolved versus ignored.** Only an entry whose check was evaluated for its scope and is no longer failing or warning is resolved. Entries outside the selection are ignored.
- **Keep aligned.** The schema, the bundled example, `tests/test_validate_scope.py` and `tests/wheel_validate_smoke.py` (all three agents). `govkit conform` keeps positional feature codes until #253. Payload skills, rules and CI templates do not use these options yet.

### Feature evidence report

`evidence_report.py` builds the canonical report for `govkit evidence --feature`: each scenario in a feature's `acceptance.feature` bound to JUnit test results, and each criterion in its `eval_criteria.yaml` compared with a measured score. `scenario_identity.py` supplies identifiers and revision digests; `evidence.py` reads test cases. See ADRs 0022 to 0024 and `docs/EVIDENCE_REPORT.md`.

- **Mirrored identity.** `scenario_identity.py` copies the `discovery-engine` reader and the `govkit-spec-plugins` slug rule. Do not make it more forgiving or more correct than its sources: its digests must equal the graph's.
- **Two digest contract versions.** The engine publishes its rule as a versioned contract (ADR 0034). Version 2, the default, puts a governing `Background` in each scenario's digest and refuses a misplaced or repeated one; version 1 does neither.
  - `tests/fixtures/scenario-identity/revision-digest-fixtures/` is the engine's published set, copied unchanged at the commit `revision_digest_fixtures_source.json` names. Refresh it by copying the whole folder at a newer commit, never by editing an expectation. It is `-text` in `.gitattributes`: one file is CRLF and one is not UTF-8 on purpose.
  - Local reports use version 2 and state it. Only `verification-run build --digest-contract 1` computes version 1, for a baseline indexed under it; the caller states the version and GovKit never reads it from the graph.
  - `definition_change.py` reads version 1 on purpose and compares the shared steps itself. Do not move it to version 2: its reports must not change.
  - The digest contract version, the verification run `CONTRACT_VERSION` and a document's `schema_version` are three separate numbers.
- **Binding.** A `govkit.scenario` property (`id`, then `tag`), then the reduced title. A test that carries the property is never matched by title. Only `id` is exact across features.
- **Outcome.** `PASS` only when every scenario passed. Missing, skipped and unmarked skips are `INCONCLUSIVE`. Exit 0 only on `PASS`; 2 is a bad invocation.
- **No feature option, no change.** Without `--feature` the command and its output are unchanged. Feature mode reads no marker and writes nothing.
- **Public contract.** Requirement identifiers, states, binding names, refusal reasons and exit codes: add, never rename.
- **Criteria.** `criterion_identity.py` mirrors the engine's criterion identity, target reading and comparison, pinned by `criteria_parity.json`. `evaluation_results.py` reads `govkit-eval-results*.json`, bounded and without following links; an unusable file is an error, never an empty result. See ADR 0023.
- **Classes.** `execution_class` is `free`, `paid` or `human`. With no result, free is `missing` and the others are `owed`. An unknown class is an error, not `free`. GovKit never starts an evaluation.
- **Backend form only.** `target` and `execution_class` exist only in the backend `eval_criteria` schema. Data-form criteria are not compared and prevent `PASS`; UI files have none. Do not add the fields to the other two schemas without a criterion they apply to.
- **Freshness.** `evidence_record.py` writes and checks `govkit-evidence-record.json`; `tree_identity.py` identifies the working tree through Git. Results count only when the record's commit, tree digest and result-file digests still hold; otherwise the feature is `INCONCLUSIVE` and the result states stay visible. See ADR 0024.
  - `--record` is the only option that writes, and it is its own step: never record inside the report.
  - The tree digest leaves out the record's own list of result files and the record. Keep that set identical when recording and checking.
  - An unusable record is `unavailable`, never `unrecorded`.
  - A record is an observation, not proof that tests ran. Do not describe a local `PASS` as a gate.
  - Tests pass a stand-in `observe`; `tests/test_tree_identity.py` uses real Git.
- **Result location.** `--record --junit PATTERN` replaces the default file-name search for test results; the record keeps the patterns and the report reads them from it. See ADR 0025.
  - Every stated match must be JUnit XML inside the target. Recorded files are left out of the tree digest, so do not loosen this.
  - Check patterns when reading a record as well as when writing one.
  - Only JUnit XML is read, and binding is verified with pytest-bdd only. Do not claim another runner works without a real run.
- **Changed features.** `--changed-since BASE` reports each feature with a changed file under `features/<name>/`, found through `tree_identity.changed_paths`. No touched feature exits 0 and judges none; a removed directory is listed and not judged. It has no JSON form. Both `evidence-gate.yml` templates run tests, `--record`, then this; `tests/test_evidence_gate_template.py` runs each template's own script, so keep the two in step.
- **Not claimed here.** The report cannot detect a removed scenario or criterion. `change:definition` in change conformance does (ADR 0026).
- **Keep aligned.** The three schemas, the bundled example (its report must equal the real output for its own inputs), the closed sets shared by `criterion_identity.py` and the schemas, `tests/test_evidence_report.py` and `tests/wheel_evidence_smoke.py`.

### Verification run

`verification_run.py` builds the `govkit.verification-run` document for `govkit verification-run build`: the request the Product Definition Graph accepts for one build's results, with what was left out and why. See ADR 0031 and `docs/VERIFICATION_RUN.md`.

- **Offline.** Nothing in `verification_run.py` opens a connection. Posting lives in `verification_push.py`; do not merge the two.
- **The request is an allowlist.** Exactly the keys the engine accepts: identifiers, digests, kinds, outcomes, the run's facts, an evaluation's one measurement (metric, value, unit, sample size) and the stated definition. Never a title, path, message or the file a score came from. The engine refuses unknown keys.
- **Copied rules.** The patterns and limits come from `discovery-engine` (`src/engine/domain/verification.py` and `findings.py`), contract version 3. Do not loosen them. The repository is written in lower case, as the graph registers it (engine package 42).
- **Scores (ADR 0035).** Only an evaluation result that passed or failed, with exactly one measurement inside the engine's bounds, carries it. Any other score travels as an outcome only and is listed in `scores_left_out`; never leave the result out for its score, and never choose among several. `SCORE_CODES` is a public contract. No currency code is sent: do not add one without the field in the results file.
- **The stated definition (ADR 0041).** Each feature that sends a result is stated whole, from its evidence report: identifier, kind and digest of every scenario and criterion, with or without a result, and the digest contract version. A feature with no result to send is not stated. A statement that is not the baseline's is never built: its feature is left out as `definition-changed`. `DEFINITION_BUDGET` is the engine's bound. Do not add a title or text to it.
- **`contract_version` is the lowest version that accepts the request,** 3 for every request because each states its definition, and 1 for a document with none. `build` never asks the engine which it accepts.
- **The baseline is the tag.** `tree_identity.tag_commit` reads only `refs/tags/`; `file_at` refuses links, directories and large files. A feature the tag does not hold at the same revisions is left out whole, never sent.
- **What counts.** Only results whose record is current and whose recorded tree was clean. The commit and `executed_at` come from the record, so a rebuilt run is identical. Do not use the clock.
- **Drift stops the build (ADR 0038).** Every feature is compared with the tag through `baseline_drift.py`, whether or not it has results. A feature with a requirement added, revised or removed sends nothing (`definition-changed`), `drift` lists the changes by identifier, and the exit status is 3 whatever else was built. A side that cannot be read is not drift. Do not go back to sending the rest of a drifted feature, and do not make 3 pass in a template.
- **Public contract.** `CODES`, `DRIFT_CODES`, the document kind, the option names and the exit codes (0, 1, 2, 3): add, never rename.
- **Keep aligned.** The schema, `CODES`, `SCORE_CODES` and `DRIFT_CODES` (tests keep them equal), the three bundled examples (each must equal the real output for its inputs), `tests/test_verification_run.py` and `verification_run` in `tests/wheel_evidence_smoke.py`.

`agent_runs.py` backs `build --run-record` (ADR 0042): the self-reported run record of the `loop-engineering` pack, sent as `request.agent_runs`.

- **A person names the file.** No default path and no search. An unusable record stops the build and is never read as empty; the message repeats no value from it.
- **Self-reported, never evidence.** No result, reason code or exit status may depend on a record, and without the option the document must stay byte-identical: the keys are added only when a record is given.
- **Codes and counts only.** The entry is an allowlist: feature, kind, agent, times, rounds (round, state, reasons), stop and `self_reported`. Never add a field the engine does not accept; it refuses unknown keys.
- **The schema is the pack's,** read from the bundled `extensions/loop-engineering/schemas/`. Do not copy it into `governance/schemas/`.
- **Copied rules.** The pattern, states, kinds and the four bounds come from `discovery-engine` (`src/engine/domain/agent_runs.py`, package 34). Stop and reason codes are checked by pattern only there, so a new code needs no change here.
- **Left out, not refused.** An agent run the graph would refuse is listed with a code from `agent_runs.CODES` (a public contract) and the results are still sent. Only three bounds stop the build: the graph's two totals for what is sent, and `RECORD_BUDGET` records in one build, which keeps `agent_runs_left_out` within the schema's bound.
- **Not verified.** No test reaches a real graph.
- **Keep aligned.** The verification-run schema, `agent_runs.CODES`, the third bundled example, `tests/test_agent_runs.py`, `TestAgentRuns` in `tests/test_verification_run.py` and `verification_run` in `tests/wheel_evidence_smoke.py`.

`verification_push.py` backs `govkit verification-run push` (ADR 0032): one of the two writes GovKit makes to the graph. `baseline_publish.py` is the other.

- **Explicit and separate.** It posts the `request` of a built document and nothing else. `build` never posts, and `pdg_client.py` stays read-only.
- **It asks `/health` only for a request that carries a score or states its definition,** judged from the request and not from the stated `contract_version`, without the token. An engine before version 3 gets the request without the stated definition and without `agent_runs`, and one on version 1, or one whose body states no version, also without its measurements; these removals are the only changes `push` makes to a request. No answer there is exit 3 with nothing posted. A refusal that states another version than `/health` did is reported, never retried.
- **Environment only.** `GOVKIT_PDG_URL`, and either `GOVKIT_PDG_SERVICE_TOKEN` or the client identifier and secret that `pdg_signin.py` exchanges for a token. Never add an option or a repository file for any of them, and never use the read-only `GOVKIT_PDG_TOKEN` here.
- **Refused versus unanswered.** A 4xx is a refusal (exit 1). A 5xx, a timeout, a redirect or a success that is not the stored run is no answer (exit 3). Do not follow redirects or add retries.
- **Response text is data.** Print only the status, a reason code and named identifiers or keys, through `_plain`. Never print a response body or the token.
- **Nothing to send is exit 0,** with no address or token needed.
- **The template is not a gate and is in no manifest.** `ci/{github,azure}/verification-run.yml` run on the default branch only and are skipped until `GOVKIT_GRAPH_REPOSITORY` is set (ADR 0044).
  - No setting names the baseline or its digest contract version. Do not add one back: the build reads the tag from Git.
  - The last step runs `govkit baseline indexed`, then `push`, and is the only step that holds a credential. It never publishes.
  - No usable answer (status 3) passes with a warning. From `indexed` nothing was sent; from `push` the run may have been recorded, so the warning must not say it was not. A refusal or a wrong setting fails the job. Do not make status 1 or 2 pass.
  - No token is stored. On GitHub, with `GOVKIT_PDG_AUDIENCE` set, the step asks for the job's own identity token; that request lives in the template, never in `pdg_signin.py`.
  - Keep the two in step; `tests/test_verification_run_template.py` runs each template's own scripts.
- **Not verified.** No test reaches a real graph, and the templates have not run on either provider. Do not claim otherwise.

`pdg_transport.py` and `pdg_signin.py` carry every call to the graph (ADR 0036).

- **One transport.** `pdg_client.py`, `verification_push.py` and the sign-in send through `pdg_transport.send`. Do not open a connection anywhere else, follow a redirect or add a retry. It knows no route, credential or setting: callers keep their own meaning for a refusal and their own exit statuses.
- **Refused versus unanswered is decided once.** A 4xx is `Refused`. A 5xx, a redirect, a timeout, a broken connection or a body over 1 MiB is `Unanswered`.
- **The sign-in is standards only.** Client credentials (RFC 6749), the graph's protected-resource metadata (RFC 9728), then the issuer's OpenID Connect Discovery or RFC 8414 metadata. Never add a branch for one identity provider.
- **The secret goes only to the issuer.** A discovered token address must be `https://` on the issuer's origin, and the issuer's metadata must name that issuer. Several issuers are never chosen among. Do not loosen these; `GOVKIT_PDG_TOKEN_URL` is the stated way around them.
- **A token is never stored or printed.** It is asked for once, just before the call that needs it, and held in memory. A refused sign-in prints the status and a code from `ERROR_CODES` only.
- **A token and client credentials together are refused.** Do not add a precedence.
- **Each credential has its own names.** `pdg_signin.SERVICE` is the write credential. The read path does not sign in yet; that and the setting names are open in ADR 0036.
- **Not verified.** No test reaches an identity provider. The exchange was tried against none.

### Baseline check

`baseline_tag.py` finds a repository's current baseline, `baseline_drift.py` compares a feature's definition with it, `baseline_tree.py` reads both sides, and `cmd_baseline.py` backs `govkit baseline check`. See ADR 0037 and `docs/BASELINE_CHECK.md`.

- **"Baseline" means the `baseline/*` Git tag.** The commitment side is the "contract": `behavior_contract.py`, `contract_check.py`, `govkit validate-contract` and `commitments/<key>/contract.json` (#310, no compatibility layer). Do not call it a baseline, and do not mix the two. `contract_gate.renamed` reports a package left under `baseline.json`; it does not read one. `discover_at` takes a package's key from either file name at the base revision, so a package deleted with the rename is still asked about.
- **The baseline is derived from Git:** the nearest `baseline/*` tag the judged commit descends from, by ancestry, read from `refs/tags/` only. Never order tags by name or date, and never choose between several: that is an error that names them. No tag is an error, never an empty answer.
- **GovKit creates no tag.** A new baseline is a person's step.
- **No graph.** Nothing here opens a connection, and no message, rule or skill text for it may name the Product Definition Graph as a requirement.
- **`baseline_drift.py` is pure.** It reuses `scenario_identity.py` and `evidence_report.criteria_in` and changes neither. `verification_run.baseline_of` uses its index.
- **It does not judge.** Any difference is drift. Messages hold identifiers and codes, never a step, a title or a value.
- **The tree is not trusted.** A link, a non-regular file or a file over 1 MiB is `unreadable`, which is not equal.
- **A listed tag is not read again.** `tree_identity.tags_reaching` takes each tag's commit from the listing that passed the ancestry filter, and a Git failure there is an error, never a tag left out.
- **`definition_change.py` is separate.** It stays on digest contract version 1 and compares with `--base`.
- **Public contract.** `CODES` in both modules, the option names and the exit codes (0, 1, 2): add, never rename.
- **One guidance block.** The section `## Baseline tag (skip unless this project has one)` is byte-identical in the behavior-contract rule, the four planning skills and the level 4 and 5 entry instructions of all three agents; `tests/test_baseline_guidance.py` keeps it so. It applies when the project has a `baseline/*` tag. Without one it is skipped, except that a profile holding `publishing: true` makes the agent say, after planning changed a definition, that a person needs to tag the first baseline. Keep that condition free of the graph's name. The rule's opening exempts the section from the rule's own graph condition; keep that. Exit 0 is worded as what the check compares: do not restore "every definition equals the baseline".
- **`baseline_publish.py` and `baseline_index.py` are the two modules here that open a connection.** `baseline_publish.py` (ADR 0040, `docs/BASELINE_PUBLISH.md`) backs `govkit baseline publish`, the second write GovKit makes to the graph.
  - It sends the repository and the tag and nothing else, through `pdg_transport` and `pdg_signin` with the write credential. Never add a file, a digest or a count to the request.
  - The repository is the `--repository` option, sent in lower case: the graph registers a repository in lower case and matches it exactly (engine package 42). Never read it from a Git remote.
  - GovKit creates no tag, pushes none and does not ask the Git host for one.
  - The report is read as data. Print counts, the commit, a plain package name and a reason from `REASONS`; never a path, a response body or the token.
  - `REPOSITORY`, `COUNTS` and `REASONS` are copied from `discovery-engine` (`src/engine/api/schemas.py`). Do not loosen them.
  - `CODES` and the exit statuses (0, 1, 2, 3) are public contracts.
  - `check` must stay offline; a test keeps it so. No test reaches a real graph.
- **`baseline_index.py` backs `govkit baseline indexed`** (ADR 0044): it reads the graph's list of a repository's baselines and compares one entry with the local tag.
  - It writes nothing, sends the repository's name only, and uses the write credential, never `GOVKIT_PDG_TOKEN`: its caller is the pipeline that posts the run.
  - It compares the commit, the digest contract version and `partial`. It never compares feature files.
  - `CODES` and the exit statuses (0, 1, 2, 3) are public contracts. The page bound is `MAX_PAGES`; when the graph lists more baselines than the bound and the tag was not among those read, that is no usable answer (exit 3). `not-indexed` is only for a list read to its end.
- **`ci/{github,azure}/baseline.yml` publish the tag the job ran on** and refuse any other ref. They create no tag, are not gates and are in no manifest. `tests/test_baseline_template.py` runs each template's own script; keep the two in step.
- **Where the resolver is used.** `verification-run build` without `--baseline` (ADR 0044), `conform --feature` (ADR 0039), `baseline check`, `publish` and `indexed`.
- **Not verified.** No test shows that an agent follows the guidance.
- **Keep aligned.** `tests/test_baseline_tag.py`, `tests/test_baseline_drift.py`, `tests/test_baseline_tree.py`, `tests/test_baseline_guidance.py`, `tests/test_baseline_publish.py` and `tests/wheel_baseline_smoke.py` (all three agents).

### Commitment authority

`authority_check.py` reads the graph's answer about one commitment for `govkit verify-authority` and `govkit verify-contract`; `contract_gate.py` runs it for every package under `commitments/`; `contract_baseline.py` compares an authorized package's features with the baseline tag its commitment binds. See ADR 0043.

- **A commitment binds baselines** (engine package 41): for each repository a `baseline/*` tag, its commit and the selected identifiers. The graph derives authority from its index. `source_scope`, `source_revision` and the confirmation route are gone; do not read or call them.
- **`--repository` names this repository,** in lower case, and the answer is then this repository's own. Without it the whole commitment must authorize. Never read the name from a Git remote, the contract or any file in the tree.
- **Unreadable is unknown.** An answer without usable `repositories`, or an authorizing entry without a tag and a full commit, is undetermined, never a verdict. A commitment withdrawn as a whole authorizes nowhere.
- **Response text is data.** Print a code only when it reads as one; count missing requirements and never name them.
- **The local comparison is `baseline_drift` through `baseline_tree`,** whole features, only for a package the graph authorizes in a named repository. The tag is read from `refs/tags/` in this checkout and must name the bound commit. It opens no connection.
- **Not equal is not ok.** `tag-not-here`, `tag-differs`, `outside-baseline` (selected behavior outside `features/<name>/acceptance.feature`), `nothing-here`, `unavailable` and `drifted` all fail an enforced gate. `contract_baseline.CODES` is a public contract: add, never rename.
- **GovKit never approves, invalidates or replaces a commitment.** The credential is the read-only `GOVKIT_PDG_TOKEN`.
- **Both `pdg-authority-gate.yml` templates pass `--repository` and fetch tags.** Keep the two in step; Azure takes `GOVKIT_GRAPH_REPOSITORY`.
- **Not verified.** No test reaches a real graph, no real approval has passed this check, and neither template has run. `scripts/aipos_pilot.py` still uses the old request and no longer runs against the graph.
- **Keep aligned.** `tests/test_authority_check.py`, `tests/test_contract_gate.py`, `tests/test_contract_baseline.py`, the two command tests, `tests/test_pdg_authority_gate.py` and the behavior-contract rule of all three agents.

### Development Token record

`development_token.py` backs doctor check D022: each `.govkit/tokens/*.json` record is compared with `governance/schemas/development-token.schema.json`. See `docs/DEVELOPMENT_TOKEN.md`.

- **The skill writes, GovKit reads.** `govkit-feature-readiness`, outside this repository, writes the record. GovKit never issues, changes or deletes one, and no command, check or template may pass or fail because of one.
- **The schema is a copy of the skill's contract** (`to_record` in `aipos-plugins`, commit 439b68e). Required fields and closed sets must equal the skill's; a test pins the field set. An unknown extra field is accepted on purpose.
- **A warning only.** Do not raise D022 to an error, and do not describe a matching record as an approval: `kind` is `execution_readiness`.
- **The record is not trusted.** A link, a non-regular file or one over `MAX_BYTES` is not read. A finding names the file and field paths taken from the schema; it never repeats a value from the record.
- **Public contract.** The check identifier and `CATEGORIES`: add, never rename.
- **Keep aligned.** The schema, `DECISIONS`, `STATES` and `KIND`, the two examples, `tests/test_development_token.py` and `tests/wheel_token_smoke.py` (all three agents).

### Telemetry export

`telemetry_export.py` backs `govkit telemetry build` (ADR 0033): saved evidence reports written as two OTLP JSON Lines files, events and feature-level gauges. See `docs/TELEMETRY_EXPORT.md`.

- **Offline, standard library only.** It opens no connection, reads no clock and no environment variable, and imports no OpenTelemetry package. Sending with the SDK is a later, separate increment; do not add it here.
- **The input is a saved report,** validated against the bundled schema. An unusable report stops the run and is never read as empty.
- **The time is the record's.** A report with no `recorded_at` is left out as `not-recorded`. Stale results are exported with `govkit.provenance.state`.
- **Events are an allowlist.** `EVENT_ATTRIBUTES` and `METRIC_ATTRIBUTES` name everything that may leave. Titles and notes are included by a maintainer decision. Never add a test name, class name, path, tag or file digest, and never copy the report's `detail`: it names a result file when results are stale.
- **A scenario, a commit or a score is never a metric attribute.**
- **Every line stays under `LINE_MAX_BYTES`.** A Collector's file receiver reads a line of at most 1 MiB by default. Small exports are one line in each file.
- **Public contract.** Event names, metric names, attribute names, `CODES` and the exit codes (0, 1, 2): add, never rename.
- **The conventions are not stable.** `test.*` and `gen_ai.evaluation.*` are in development and `vcs.*` is a release candidate. Check the current semantic conventions before changing a name, and update the date and version the module and the guide state.
- **Not verified.** One Collector version read the example and a 120-feature export by hand on 2026-11-30. No test runs a Collector and no backend was tried.
- **Keep aligned.** The bundled example in `governance/examples/telemetry/` (it must equal the real output for the bundled evidence report, so it changes when that report does), `tests/test_telemetry_export.py` and `telemetry_run` in `tests/wheel_evidence_smoke.py`.

### Actual-change conformance

`change_scope.py` captures bounded Git observations; `change_policy.py` reads accepted provider configuration; `change_architecture.py` measures scoped literal constraints; `change_defects.py` adapts existing eligibility/red-green execution. `change_conformance.py` recomputes request requirements and composes I04 checks. See ADR 0007 and `docs/CHANGE_CONFORMANCE.md`. Keep accepted policy outside the inspected tree, commands explicitly opted in, missing semantic/platform evidence unknown, and synthetic eight-pilot wheel coverage aligned. `artifact:experiment-record` maps assessor errors to FAIL and outstanding/unknown findings to UNKNOWN; `artifact:architecture-preflight` honors a declared outcome block. `migration.py` preserves legacy ownership and obligations; `maintenance.py` separately assesses release, resource, fit and CI facts.

`artifact_references.py` lets an artifact reference of the accepted configuration stand for the judged feature (ADR 0045).

- **One placeholder, `{feature}`,** as one whole path segment, once, in an artifact reference only. Impact rules, constraints, `protected` and contract scopes stay literal (ADR 0007).
- **The names are the run's own:** `--feature`, or the features the captured change touches. Never read one from the configuration, the request or the inspected tree.
- **Unresolved is unknown.** With no judged feature the artifact is `UNKNOWN` (`feature-not-selected`), never absent and never a pass on its other references.
- **No placeholder, no change.** Keep every report for a literal configuration byte-identical.
- The module is pure. `tests/test_artifact_references.py` covers the rule and the engine.

`definition_change.py` backs `change:definition` (ADR 0026): a change may add scenarios and criteria, and a removed or altered one, or a changed `Background` above an existing scenario, fails.

- The check is added only when the change touches a feature definition file. Keep every other report byte-identical.
- It is pure and reads the captured snapshot. It never judges whether an edit weakens; any change to what existed is a finding for a person.
- `CODES` is a public contract: add, never rename. Messages hold no step text or values.
- It reuses `scenario_identity.py` for identifiers and digests. Do not change that module for it.

`protected_change.py` backs `change:protected` (ADR 0027): existing files under the declared `tests` may only gain lines, existing files under `files` may not change, and a declared escape marker's count may not rise.

- The declaration is the optional `protected` section of the accepted conformance configuration, read only from the trusted policy checkout. Never read it from the inspected tree.
- The check is added only when the section is declared. Nothing is protected by default.
- It is language-neutral on purpose. Do not add per-language test parsing here.
- Known limits, stated in the guide: an inserted line inside an existing test is not seen, and imports are not traced. Do not describe the check as proof that tests were not weakened.
- `CODES` is a public contract: add, never rename. Messages hold no file content.

`feature_verdict.py` backs `govkit conform --feature` (ADR 0028): one state for a feature, done, continue or escalate, from its evidence report and the change checks.

- **No feature option, no change.** Without `--feature` the report, the output and the exit status are byte-identical. `change-results` itself gains only the `evidence:feature` check; the answer is a separate `govkit.feature-verdict` document that holds both reports.
- **Order.** A weakened definition or protected file, or evidence in error, escalates first. Then anything the agent can do is `continue`. Then anything else not passing is `escalate`. Unknown is never done.
- **The baseline tag (ADR 0039).** With a judged feature, `baseline:definition` compares its definition with the nearest `baseline/*` tag, or the tag `--baseline` names, through `baseline_tree` and `baseline_drift`. Any difference is `definition-not-baselined`, in the group that escalates first; that placement is a maintainer decision. No tag and no stated tag adds no check and changes no output. A tag that cannot be chosen, or a side that cannot be read, is unknown and never a pass. `--baseline` without a feature is refused. Without `--base`, the baseline's commit is the base. A shallow clone that holds a `baseline/*` tag off its history is unknown, also when another tag is reachable (`baseline_tag.hidden_by_shallow`); a stated tag is exempt; one that holds none is read as no baseline, a maintainer decision to confirm. The identifier is reserved only when the check is added.
- **Who can act.** Failed, missing free, stale and unrecorded results are the agent's. Skipped, owed and not-compared results, and required checks without a pass, are a person's. Do not move a reason between the groups without a maintainer decision.
- **The evidence is read before any check runs.** A command `conform` executes must not supply the results it is judged by.
- **Not a gate.** `evidence:feature` passes on result files as a local check. Do not describe a local done as proof that tests ran, or as approval.
- **Public contract.** `CODES`, the states and the exit codes (0, 1, 3; 2 for a run that could not start): add, never rename.
- **Keep aligned.** The schema, the bundled example (it must replay through `parse_feature_verdict`), `tests/test_feature_verdict.py`, `tests/test_change_verdict.py`, `tests/test_change_baseline.py` and the `feature_answer` pilot in `tests/wheel_change_smoke.py`.

`inspect_change(changed_features=True)` judges every feature the captured change touches in one run (ADR 0030). The generated pipeline turns it on with the setting `"features": "changed"`.

- **Off by default.** Without the setting, the rendered file, its inputs, the binding and the results are byte-identical; the paired goldens must not change.
- **Named checks.** Each judged feature gets `evidence:feature[<name>]` and `feature:<identifier>[<name>]`, and `baseline:definition[<name>]` when a baseline tag resolves. A single `--feature NAME` run keeps the unnamed forms. `_SCOPED` is the one place that reads the form.
- **Selection is the engine's.** It comes from `change.paths`, and only paths under `features/` select a feature. Do not add a caller input that lists or narrows features.
- **The record stays.** Standard output is the change-results record and the exit status is 0 or 1. Answers go to the optional `feature_output` file as one `govkit.feature-verdicts` document and to standard error. There is no overall state across features.
- **Keep aligned.** `feature-verdicts.schema.json` reuses the reason, state and exit definitions of `feature-verdict.schema.json`; the bundled `feature-verdicts.json` must replay through `parse_feature_verdicts`; `tests/test_change_verdicts.py`, `tests/test_pipeline_features.py` and `feature_pilot` in `tests/wheel_pipeline_smoke.py` (both providers).

`feature_artifacts.py` adds the feature artifact checks of `govkit validate` to a `--feature` run, chosen by the accepted profile and not a level (ADR 0029).

- **Selection.** `gherkin-delivery` selects the level 4 checks and `llm-evaluation` adds the level 5 checks, each as `feature:<identifier>` for the selected feature only. Without `gherkin-delivery` nothing is added.
- **Reuse, do not copy.** The check functions and identifiers come from `validate._named_checks`. Do not change `govkit validate` output for this path; `check_eval_criteria`'s `schema` argument is optional for that reason.
- **Untrusted files.** `unsafe()` refuses a link, a non-regular file or a file over 1 MiB in the feature directory before any `validate` check reads it. Keep that guard ahead of every check.
- **The forecast.** `feature:eval-prediction` is advisory and always unknown. Do not make it required: no feature could then be done.
- **The schema.** Chosen by the profile's `repository.project_type` and read from the bundled schemas, never from the inspected tree. Unset or unknown is unknown; do not add a default or detect it from the file.
- **Not yet.** A whole-repository run with the known-failures record (L08), and the other items of #220.

### Safe legacy migration

`migration.py` composes existing legacy/profile/pack/discovery/check boundaries in an isolated preview; `migration_store.py` owns bounded snapshots and reversible writes. See ADR 0008 and `docs/LEGACY_MIGRATION.md`. Default preview is read-only. Apply requires an explicitly accepted profile and exact preview digest; preserve configured obligations, user bytes/modes/mtimes, flat-marker content and opt-in authority. Rollback derives ownership from the verified lock and refuses edited resources; a project file the migration wrote is not owned, is listed in the receipt's `project_files` and is left in place. Metadata installation never establishes enforcement parity. Keep real legacy-install and runtime-only wheel pilots aligned. Canonical maintenance now feeds preview and post-operation verification; actual legacy removal remains a later release after an explicitly announced compatibility boundary and migration evidence.

### Maintenance version facts

`release_metadata.py` owns approved metadata, freshness and policy/runtime candidate selection; `maintenance_inventory.py` observes actual resource digests and composes protected previews through the existing pack store. `cmd_maintain.py` alone owns explicit cache output outside the target. See ADR 0009 and `docs/MAINTENANCE_INVENTORY.md`. Keep inventory/preview offline, source refresh data-only and anonymous, customizations protected, unknown freshness explicit and source/lookup timestamps separate. Do not infer enforcement or newest-version certification from inventory.

### Canonical maintenance assessment

`maintenance_facts.py` composes inventory, discovery and canonical CI check outcomes into four independent dimensions; `maintenance.py` captures/replays their inputs and compares post-operation findings. `maintenance_operations.py` revalidates inputs and freshness before routing protected previews. See ADR 0010 and `docs/MAINTENANCE_ASSESSMENT.md`. Required status must trace to accepted policy, including on passing CI checks; unverified lock claims cannot invent mandatory resources or version failures. CI evidence must match complete Git/profile/lock identity, scope and accepted age. Missing providers remain unknown; provider adapters consume explicit exports and preview integration changes, while live collection/authentication and protected-caller enforcement remain external. Saved release inputs must replay the effective metadata and candidates. Migration rechecks release/CI freshness at the current clock while keeping still-valid approval digests stable, then reruns assessment after application at the current time; disappearance without a passing dimension under unchanged policy is unverified. Preserve existing write authorization, customization protection and rollback. Keep runtime-only three-agent assessment and migration pilots aligned.

### Maintenance posture projection

`posture.py` projects replayed canonical maintenance assessments through a strict export allowlist; `cmd_posture.py` renders or explicitly publishes the result through the existing artifact writer. See ADR 0014 and `docs/POSTURE_REPORTING.md`. Preserve canonical findings/actions and reuse check aggregation; do not inspect a target or derive new upgrade decisions during export. Free text, paths, URLs and custom identifiers become pseudonymous references, not authenticated evidence. Public version displays omit local labels; exact values remain referenced. Maintenance execution is not project-control execution, and export success is not a conformance pass. Keep strict schemas, the bundled example and runtime-only three-agent/both-provider pilot aligned. `posture_aggregate.py` supplies offline fleet aggregation; `docs/ADOPTION_PILOT.md` defines the separate voluntary protocol. I12's source self-hosting selects no consumer payload.

### Change posture projection

`posture_change.py` separately projects replayed I07 change results. See ADR 0015 and `docs/CHANGE_POSTURE.md`. Preserve workflow obligations, independent evaluations, configured versus executed controls, canonical states/findings/actions and error-as-unknown behavior. Use the shared privacy descriptors and check aggregator; never combine maintenance/change identities or infer provider authentication. Reject contradictory repository identity and missing/weakened planned controls. Explicit change publication needs the caller-selected protected target because the source omits its filesystem root. Keep descriptor schema parity, the bundled example and eight real change wheel pilots aligned.

### Offline posture aggregation

`posture_aggregate.py` counts explicitly selected privacy-filtered exports for a caller-defined cohort and reporting clock; `cmd_posture.py` owns input I/O and stdout. See ADR 0016 and `docs/POSTURE_AGGREGATION.md`. Keep maintenance/change identities and denominators separate, identical duplicates idempotent, conflicting snapshots rejected, and missing/stale/unknown evidence out of fresh-pass numerators. Reuse canonical actions/states without another assessment engine or health score. Embedded export schemas must match their source contracts, and replay recomputes counts from validated exports. Keep all ten synthetic scenarios and the three-agent/both-provider wheel pilot aligned. The voluntary team protocol is documentation, not collected adoption evidence or telemetry.

### Shared gate catalog

`gate_catalog.py` composes typed logical GateSpec declarations from explicit profiles and local pack snapshots; `cmd_pipeline.py` exposes read-only `pipeline catalog`. See ADR 0011 and `docs/GATE_CATALOG.md`. All declarations share one common conformance invocation with trusted request/base/policy inputs. Preserve additive requirements and literal scopes; do not use the catalog as a runtime allowlist or introduce path filters that bypass conformance. Version pins and catalog readiness are composition facts, not execution/enforcement or publisher authentication. `gate_legacy.py` expands only the named bounded bundled legacy table at the loading boundary; the legacy adapter stays pure and all 258 frozen selections remain unchanged. Keep all three manifest references, runtime schema, examples and installed-wheel pilot aligned. `pipeline_render.py` and `pipeline_store.py` provide pinned entry points and protected generation; provider admission/evidence adapters retain external authority limits.

### Protected provider generation

`pipeline_render.py` emits paired reusable entry points; `pipeline_store.py` binds exact preview authorization and protects existing files; `pipeline_runtime.py` verifies runtime/profile/pack pins, including the lock-recorded resolver version, before the common engine. See ADR 0012 and `docs/PIPELINE_GENERATION.md`. Templates require caller-prepared isolated runtime, trusted policy checkout, request and full base SHA. Keep provider inputs in environment values, absolute interpreter validation and Python isolation. `pipeline_files.py` binds all generation writes, rollback and cleanup to no-follow directory handles; unsupported platforms fail before writes. Preserve edit protection, stale-input guards and explicit execution opt-ins. The common engine validates pipeline-wide opt-ins before filtering by actual request requirements; mandatory controls remain intact and local explicit selections stay strict. Configuration currency cannot imply activation/execution/enforcement. Provider admission, maintenance evidence and explicit publication are separate adapters; generation must not fetch/install packages or rewrite existing workflows. Keep paired goldens, schemas and three-agent installed-wheel execution pilots aligned.


### Provider admission and evidence

`provider_admission.py` validates caller-supplied native PR context and clean pinned checkouts before runtime execution. `pipeline_evidence.py` compares explicit provider/change exports and generated configuration, producing canonical CI checks for the existing maintenance engine. `pipeline_assessment.py` composes protected candidate integration previews; `artifact_publication.py` creates only explicitly requested new artifacts outside inspected checkouts. See ADR 0013 and `docs/PROVIDER_EVIDENCE.md`. Preserve unknown facts, original evidence age, ignored generated-file identity and accepted request byte snapshots. Provider exports retain unverified-artifact provenance; imported success claims remain unknown and explicit failures survive unrelated report mismatches. They are not authenticated live collection; credentials, branch/reviewer policy and activation stay with protected callers. Keep both providers' schemas/examples, optional publication snippets and runtime-only wheel pilots aligned.
