# Changelog

All notable changes to this project will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Removed

- **The Development Token record.** The `govkit-feature-readiness` skill no
  longer writes `.govkit/tokens/<feature-key>.json`, so GovKit no longer ships
  its schema, examples and guide, and `govkit doctor` no longer reports D022.
  A saved go-ahead could outlive the approval behind it. For the current
  answer, run `govkit verify-authority`. No command or pipeline template ever
  passed or failed because of a token. GovKit leaves any existing
  `.govkit/tokens/` folder alone, and you can delete it.

### Changed

- `govkit validate-contract` names `readiness_verdict` instead of
  `development_token` among what a semantic change voids. A script that looks
  for the old word in the output needs the new one.

## [0.29.0] — 2026-12-30

### Added

- **`govkit seal-contract`** completes a behavior contract and prints the digest
  an approval binds
  ([#382](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/382)).
  It fills each missing `content_digest` of the selected Rules and scenarios
  from Git at the contract's bound revision, never from the working tree. A
  digest already there is checked and never replaced. Any refusal leaves the
  file unchanged and prints no digest. It approves nothing.

### Changed

- The baseline guidance now covers a project that reports verification results
  but has no `baseline/*` tag. After planning adds or changes a definition, the
  agent tells the person that a first baseline is needed once the definitions
  are merged. It applies only when `.govkit/profile.yaml` holds
  `publishing: true`. Agents still never create a tag. The `gherkin-delivery`
  pack is version 1.1.2.

### Compatibility

- All 18 GitHub Actions and Azure Pipelines templates that install GovKit now
  use `govkit~=0.29.0`. Existing pack minimum versions are unchanged.
- `govkit seal-contract` needs the `baseline` extra:
  `pip install "govkit[baseline]"`.

## [0.28.2] — 2026-12-27

### Changed

- The packaged `govkit-setup` skill and delivery guides now point to the
  [public specification plugin for Claude Code](https://github.com/Accelerated-Innovation/govkit-spec-plugins#install).
  Draft from a brief or refine local files. Existing project copies stay in place.
  [Preview and refresh a project copy](docs/GUIDED_SETUP.md#refresh-or-remove-the-setup-skill).
- The 18 CI templates that install GovKit use `govkit~=0.28.2`. Pack
  minimums, token fields, evaluation formats and enforcement are unchanged.

## [0.28.1] — 2026-12-22

### Fixed

- `govkit request plan` and `govkit conform --request` work on a project
  installed with `govkit apply --preset`. The preset's own `govkit:preset/...`
  and `govkit:policy/...` sources are now read from the installed release. They
  were treated as missing project files, so a feature could never reach `done`.
  [#376](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/376)

### Documentation

- State the architecture contract and conformance configuration a preset project
  adds before it runs `govkit conform --request` or the `loop-engineering` pack.

### Compatibility

- All 18 GitHub Actions and Azure Pipelines templates that install GovKit now
  use `govkit~=0.28.1`. Existing pack minimum versions are unchanged.
- A request plan saved from a preset project before this release is reported as
  needing reassessment, because its sources now resolve.

## [0.28.0] — 2026-12-22

### Safe repository removal

Run `govkit unapply` in a project or component to preview removal, then
`govkit unapply --execute` to review and confirm. The default restores
verified coding agent edits and keeps project templates.
[Removal guide](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/v0.28.0/docs/UNAPPLY.md) · [Implementation #374](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/374)

### Added

- Use `--include-templates` to remove eligible untouched copies immediately
  or later. Use `--forget-templates` to keep the copies and give up future
  cleanup. Resolve retained templates before reinstalling.
- Installation receipts record first writes for both presets, manual profiles
  and packs, and standalone setup. GovKit preserves pre-existing templates,
  team edits and feature work.
- JSON previews and approved execution support automation. GovKit checks for
  changed files and CI dependencies, rolls back caught failures and leaves
  recovery information if a run is interrupted.

### Compatibility

- Older installations can lack the evidence needed for automatic removal.
  Upgrading cannot recreate missing history. Legacy and migrated installations
  keep their existing commands.
- All 18 GitHub Actions and Azure Pipelines templates that install GovKit now
  use `govkit~=0.28.0`. Existing pack minimum versions are unchanged.
- Keep the Python CLI installed until repository cleanup is complete.

## [0.27.0] — 2026-12-21

### Pack-based presets and the AIPOS feature handoff

Choose `govkit apply --agent codex --preset spec-driven` or `--preset genai`.
Both presets install a complete specification workflow. Review existing
marker installations with `govkit migrate preview` before adopting packs.
[Evaluation contract #370](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/370) · [Preset implementation #371](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/371)

### Changed

- New `govkit apply --preset spec-driven` installations use a verified profile,
  pinned packs and editable project files. The full CLI and guided setup share
  previews and verification. Marker installations retain their upgrade path.
- The quickstart separates Product's AIPOS feature handoff from Engineering's
  repository setup, preflight and verification.
- All 18 GitHub Actions and Azure Pipelines templates that install GovKit use
  `govkit~=0.27.0`. Teams connect the selected jobs separately.

### Added

- `--preset genai` includes spec-driven delivery, model evaluation and guardrails,
  plus `llm-application` for APIs and CLIs. Select governed agent contracts with
  `--agent-architecture`. Both presets support independent `--pdg` reporting
  and `--pdg-authority` enforcement templates.
- `apply --expected-digest` accepts an exact reviewed preview. `migrate preview`
  and `migrate apply` accept a matching `--preset` for reviewed Level 4 and 5
  installations. Legacy checks and protected rollback remain available.
- [Version 2 evaluation handoff](docs/SHARED_EVALUATION.md) for API and CLI features.
  Deterministic checks and probabilistic evaluations share one list. Readiness,
  graph bindings and CI preserve exact targets. Evidence reports show advisory
  results separately from blocking failures.
- The `architecture-contracts` pack 1.1.0 includes the shared schema and
  examples. The `gherkin-delivery` pack 1.1.1 preserves reviewed criteria
  during planning. Existing version 1 files remain supported.

## [0.26.0] — 2026-12-20

### Spec-Driven Installation Presets

Run `govkit apply --agent codex --preset spec-driven` to install the full
spec-driven workflow directly. The optional setup skill can help you choose
and review the same configuration. [PR #366](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/366)

### Added

- The preset installs the existing Level 4 bundle. In a new project, the CLI
  asks for the project type, applicable stack and CI provider. In an existing
  codebase, it proposes detected settings and asks about unresolved choices.
- Use `--detect` for a read-only configuration preview. Fully specified flags
  install immediately. Non-interactive runs with missing choices stop before
  writing files.

### Changed

- The setup skill can delegate an approved preset installation to `govkit apply`.
  [Refresh an existing skill](docs/GUIDED_SETUP.md#refresh-or-remove-the-setup-skill)
  to get this guidance. The profile and pack workflow remains available.
- All 16 GitHub Actions and Azure Pipelines templates that install govkit
  now use `govkit~=0.26.0`.

### Scope of this release

This interim release keeps the existing deprecation schedule. Verification of
protected enforcement (#147) and observations from consenting pilot teams
(#142) remain open.

## [0.25.0] — 2026-12-19

A project can now be set up with an agent's help, and a project set up with a
profile and packs can hold the same contracts and planning skills as a level
install.
- **Guided setup.** `govkit setup --agent` installs the project-local
  `govkit-setup` skill, which guides policy review for a new or an existing
  project and leaves installation to the profile and pack commands.
- **Contracts through packs.** The `architecture-contracts` pack (1.0.0)
  writes the architecture and evaluation contracts, the planning templates and
  their schemas as project files, chosen by the profile's project type and
  stack.
- **Planning skills through packs.** The `gherkin-delivery` pack (1.1.0)
  carries the six planning skills, and `govkit calibrate` writes the skill
  context from an accepted profile.
- **Baseline tags.** `govkit baseline check`, `publish` and `indexed` work
  from the `baseline/*` Git tag. `govkit conform --feature` and
  `govkit verification-run build` compare a feature's definition with it.
- **Commitments.** The commitment side is renamed from "baseline" to
  "contract", and the authority check reads a commitment that binds baselines.

### Scope of this release

This is another interim release before 1.0.0. The exclusions recorded for
0.22.0 still apply:

- **Protected enforcement is not verified** (#147).
- **No consenting-team pilot observations have been collected** (#142).

Also note:

- **No test reaches a real Product Definition Graph or identity provider,**
  and no graph pipeline template has run on its provider.
- **No test shows that an agent follows a skill.** That includes the guided
  setup skill and the baseline guidance.
- **The `loop-engineering` pack (2.0.0) supports Claude Code only.**
- **Pin updates.** The `gherkin-delivery` and `architecture-contracts` packs
  require GovKit 0.25.0.
- **CI templates.** The sixteen shipped CI templates that install GovKit pin
  `govkit~=0.25.0`.

### Added

- **Guided setup for new and existing projects.** Run `govkit setup --agent`
  with `claude-code`, `codex` or `copilot` to install the project-local
  `govkit-setup` skill. Use `--preview` to inspect the destination or
  `--target` to select a component. The skill guides policy review and
  delegates installation and verification to the profile and pack commands.
  Existing installations and customized skills stay protected.
- **Shorter onboarding and task guides.** The README now leads with setup
  and a first request. The [documentation index](docs/README.md) links
  manual setup, legacy installation, workflows and detailed references.

- **The `architecture-contracts` pack** (#352, increment C2, ADR 0048). A
  project set up with `govkit profile` and `govkit pack` can now hold the
  architecture and evaluation contracts, the planning templates and their
  schemas, at the paths `govkit apply --level 4` uses.
  - Select the `architecture-contracts` capability. The files are chosen by
    the profile's project type and are project files: written when absent,
    replaced only while unedited, never deleted.
  - The documents that vary by stack and the boundary-check references are
    chosen by the profile's `repository.stack` (increment C3, ADR 0049). For
    each project type and bundled stack the pack writes what
    `govkit apply --level 4 --stack <id>` writes under `docs/` and
    `governance/`, less `governance/approval_policy.yaml`. A profile with no
    stack, or an unknown one, gets none of them and the preview says so.
  - The pack needs GovKit 0.25.0.
- **A migrated project may select `architecture-contracts`** (#352,
  increment C5). Every contract a level install wrote is reported as `left`
  or `current` and is not changed. `docs/LEGACY_MIGRATION.md` and
  `docs/CAPABILITY_ONBOARDING.md` describe the pack and the skill context.
- **`govkit calibrate` works without a marker** (#352, increment C4,
  ADR 0050). In a project that has an accepted `.govkit/profile.yaml` and no
  level install it writes `.govkit/skill_context.yaml` from the profile:
  project type, CI provider, stack and whether `llm-evaluation` is selected.
  - Only that file is written: no checklist, no recorded decision and no
    marker.
  - With a marker the command is unchanged and writes the same bytes.
- **A pack resource may state `stacks`** (#352, increment C3, ADR 0049),
  only with `install_to`. The file is written when the profile's stack is
  one of them. One pack may state a destination again for stacks that do
  not overlap. A pack that does not state the key is unchanged.
- **A pack resource may be a project file** (#352, increment C1, ADR 0047).
  A resource entry may state `install_to`, a destination in the project, and
  `project_types`.
  - `govkit pack` writes the file when it is absent and replaces it only
    while it is unedited. An edited or pre-existing file is `left`, which
    never stops an apply.
  - The lock records the destination and digest under `project_files` and
    does not own the file. `govkit pack verify` reports a state for each and
    never drift.
  - No bundled pack uses the keys yet, and a pack that states neither
    installs, locks and previews exactly as before.

- **The planning skills install through the `gherkin-delivery` pack** (#320).
  A project set up with `govkit profile` and `govkit pack` now receives the
  architecture-preflight, spec-planning and implementation-plan skills, for
  all three agents, without `govkit apply --level 4`.
  - The backend or the UI set is chosen by the profile's
    `repository.project_type`. A profile with no project type gets neither,
    and the preview says so.
  - A pack skill may state `project_types`; it is then installed only for
    those types and written for the project's docs area.
  - A pack skill may state `level_install: true`. A copy `govkit apply`
    already installed is left in place and reported, and the lock records
    it in `skills_left`. Before, such a file stopped the apply.
  - `govkit extension add` skips a skill that states either key.
  - Each planning skill gains a section on what to do when a contract file
    it reads is not installed.
  - At that increment the architecture contracts and
    `.govkit/skill_context.yaml` were installed only by `govkit apply`; the
    `architecture-contracts` pack and `govkit calibrate` entries above
    change that. ADR 0046.

- **An artifact reference may stand for the feature being judged** (#319).
  In the accepted conformance configuration, a path segment that is exactly
  `{feature}` in an artifact reference is replaced by the feature
  `govkit conform --feature` names, or by each feature the change touches
  when the run judges those. One accepted policy then serves every feature.
  Each judged feature must hold the file. A run that judges no feature
  reports the artifact as unknown (`feature-not-selected`). A configuration
  with no placeholder is unchanged. ADR 0045.

- **The pipeline templates need no person to name the baseline** (#312).
  - `govkit verification-run build` no longer needs `--baseline`: without it
    the baseline is the nearest `baseline/*` tag the commit descends from.
  - New command `govkit baseline indexed --repository OWNER/NAME` asks the
    graph whether it holds that tag at the same commit, complete, and under
    the same revision digest contract version. Exit 0 it does, 1 it does not
    (`not-indexed`, `commit-differs`, `digest-contract-differs`, `partial`)
    or was refused, 2 could not start, 3 no usable answer.
  - New templates `ci/github/baseline.yml` and `ci/azure/baseline.yml`
    publish a baseline when a person pushes a `baseline/*` tag. They create
    no tag, are not gates and are in no install set.
  - `verification-run.yml` runs `baseline indexed` before it posts a run.
  - On GitHub both templates can send the job's own identity token: set the
    variable `GOVKIT_PDG_AUDIENCE` and store no secret. Azure signs in with
    a client identifier and secret as before.
  - `baseline publish` prints the revision digest contract version the graph
    indexed under, and explains `BASELINE_NOT_DESCENDANT` with the latest
    baseline the graph holds.
  - No test reaches a real graph or GitHub's token endpoint, and no template
    has run on its provider. ADR 0044.

### Changed

- **The contract documents and planning templates moved into the
  `architecture-contracts` pack folder** (#352, ADR 0048). `docs/backend/`,
  `docs/data/`, `docs/ui/`, the two `governance/*/templates/` folders and the
  five boundary-check references under `governance/backend/` are now under
  `extensions/architecture-contracts/` in this repository.
  - Installed paths and bytes did not change: `govkit apply`, `upgrade` and
    `init` write what they wrote before.
  - `govkit apply`, `govkit upgrade` and `govkit stack apply` no longer write
    a file that the project's pack lock lists as a project file, also with
    `--force`. They print `left` for it. A pack lock that cannot be read
    stops them with status 1 before anything is written. A project with no
    pack lock is unchanged.
- **The version is 0.25.0.**
  - The gate templates in `ci/github/` and `ci/azure/` install
    `govkit~=0.25.0`.
  - The `gherkin-delivery` pack needs GovKit 0.25.0 or later. An earlier
    GovKit does not read `project_types` or `level_install` and would
    install all six planning skills, unrendered, for any project type; it
    now refuses the pack at resolution.
- **`verification-run.yml` no longer reads `GOVKIT_BASELINE_TAG` or
  `GOVKIT_BASELINE_DIGEST_CONTRACT`** (#312). Remove both settings. The job
  is skipped until `GOVKIT_GRAPH_REPOSITORY` is set, which GitHub projects
  must now set too, and the repository needs a `baseline/*` tag. A baseline
  indexed under digest contract version 1 needs a new baseline. When the
  graph gives no usable answer the job now passes with a warning; a refusal or a wrong setting still fails it.

- **A verification run can carry the agent's self-reported run record** (#305).
  `govkit verification-run build --run-record FILE` reads a run record an
  agent wrote about its rounds of work and, for each feature the record names
  that the run sends a result for, adds one entry to `request.agent_runs`:
  the kind, the agent's name, each round's state and reason codes, the stop
  code and the times. Codes and counts only. The option may be given more
  than once. An agent run the graph would refuse is listed in
  `agent_runs_left_out` with a reason, and the results are still sent; an
  unusable record stops the build with status 2. `push` sends the agent runs
  to a graph on verification run contract version 3, removes them for an
  older one, and prints the key or the bound a refusal names. A record is
  self-reported and is never evidence: no result or exit status depends on
  one. Without the option the document is unchanged. This is the one place
  GovKit reads a run record (maintainer decision of 2026-12-09). ADR 0042.

- **`verify-contract` and `verify-authority` read a commitment that binds
  baselines** (#314). `--repository OWNER/NAME` names this repository as the
  graph registers it, and the answer read is then this repository's own: a
  commitment that binds several repositories authorizes each one separately.
  Without the option every repository it binds must authorize. With it,
  `verify-contract` also compares the features each authorized contract
  selects with the `baseline/*` tag its commitment binds here, through the
  comparer `govkit baseline check` uses; a tag that is not in the checkout,
  a tag at another commit, any difference from the baseline, or selected
  behavior outside `features/<name>/acceptance.feature` fails an enforced
  gate. Both `pdg-authority-gate.yml` templates pass the option and fetch
  tags; the Azure template needs the pipeline variable
  `GOVKIT_GRAPH_REPOSITORY`. The behavior-contract rule of all three agents
  names the option. ADR 0043.

### Fixed

- **A migration that wrote a project file could not be rolled back.** The
  receipt counted the file as migration-owned, and the lock does not own it.
  The receipt now lists it under `project_files`, rollback leaves it in
  place and names it under `project_files_kept`. A receipt with no project
  file is unchanged.
- **A discovery or migration preview with a project file was refused by its
  own schema.** `discovery.schema.json` and `migration-preview.schema.json`
  now accept the operation names `write`, `current` and `left`.
- **Three gaps in the planning skills,** found in the review of #320 and
  fixed for all three agents and the `gherkin-delivery` pack copy.
  - The implementation-plan skill reads the `preflight_outcome` block and
    writes no plan when it is `adr-required` or `blocked`. Spec planning
    already stopped there.
  - The UI implementation checklist keeps query hooks and client stores to
    Client Components for `ui-nextjs`; a Server Component gets its data
    through the backend API adapter.
  - The same checklist says its `src/` paths follow the project's own UI
    source root.
  - Not changed: the UI spec-planning skill still reads no preflight
    outcome. That belongs to the experiment loop for UI payload.

- **Copilot's spec-planning skill matches the other two agents.** Its
  wording had drifted in lists and headings; the instructions were the same.

- **The authority check no longer reads two fields the graph removed.** The
  graph stopped answering `source_scope` and `source_revision` for a
  commitment (its package 41), and `verify-authority` and `verify-contract`
  reported every commitment whose contract declares a source as bound to
  another scope. The opportunity and the contract digest are still compared.
  An answer that does not state the repositories a commitment binds is
  reported as unknown.
- **The repository name is sent to the graph in lower case.** The graph now
  registers a repository in lower case and matches the name exactly, so a
  name with a capital letter, such as the default `github.repository` of an
  organization named `Acme`, was refused as unknown. `govkit verification-run
  build` writes `--repository` in lower case and `govkit baseline publish`
  sends it in lower case. A refusal `404 REQUIREMENTS_REPOSITORY_UNKNOWN` now
  says the repository is not registered. A document built by an earlier
  version keeps the name it holds: build it again.
- **Changing an accepted profile.** When `govkit profile apply --profile` is
  refused because `.govkit/profile.yaml` differs from the profile given, the
  message
  now names the protected file and the supported step: edit that file, then
  preview and apply without `--profile`. The protection itself is unchanged
  (ADR 0002). (#318)
- **A relative output path with `..` is accepted** (#317). `govkit
  verification-run build --output ../run.json`, the form the guide shows, was
  refused as if the file were inside the target. The same holds for every
  command that writes a new artifact outside the target (`telemetry build`,
  `posture`, `pipeline`). A `..` is accepted only where it names the same
  directory read as text and followed on disk, so a path through a link is
  still refused, and an existing file is still never replaced.
- **The behavior-contract opt-in is read from one file** (#296). The
  behavior-contract rule, the six planning skills and the Codex `AGENTS.md`
  files, for all three agents, now read `authority.source` from
  `.govkit/marker.json`, the file `verify-authority`, `verify-contract` and
  the merge gate read. They read a copy in `.govkit/skill_context.yaml`
  before. That copy is written at install time, so a project that opted in by
  editing the marker kept a copy that said `none`, and an agent skipped the
  start-of-work checks while the gate enforced. Run `govkit upgrade` to
  receive the corrected guidance.

### Added

- **`govkit baseline publish` asks the Product Definition Graph to index the
  baseline tag** (#311, ADR 0040). It sends the repository (`--repository
  OWNER/NAME`) and the resolved `baseline/*` tag and nothing else; the graph
  reads the tag from the Git host, so push it first. GovKit creates no tag.
  The address and the credential are the environment settings
  `verification-run push` uses. Exit 0: indexed at the local tag's commit.
  Exit 1: the sign-in or the graph refused, or the graph indexed another
  commit (`commit-differs`) or left a package out (`package-failed`). Exit 2: nothing was sent. Exit 3: no usable
  answer; running it again is safe. This is the second write GovKit makes to
  the graph. No test reaches a real graph. The baseline tag guidance of all
  three agents now says never to run it unless the person says so; run
  `govkit upgrade` to receive it. See `docs/BASELINE_PUBLISH.md`.
- **`govkit doctor` D021** warns when `authority.source` in
  `.govkit/skill_context.yaml` differs from the marker. The marker decides.
  The next `govkit upgrade` to a newer version rewrites the copy;
  `govkit upgrade --force` rewrites it now, and also replaces edited governed
  documents.
- **`govkit verification-run push` signs in** (#308). Set
  `GOVKIT_PDG_SERVICE_CLIENT_ID` and `GOVKIT_PDG_SERVICE_CLIENT_SECRET`, and
  each run exchanges them for a fresh token by the OAuth 2.0 client
  credentials grant. The token address is found from what the graph and its
  issuer publish; `GOVKIT_PDG_TOKEN_URL` states it instead, and
  `GOVKIT_PDG_SCOPE` asks for a scope. `GOVKIT_PDG_SERVICE_TOKEN` still
  works. Setting both a token and a client is refused. A refused sign-in
  exits 1, and no answer from the identity provider exits 3. See ADR 0036
  and `docs/VERIFICATION_RUN.md`. No identity provider was tried.
- **`govkit baseline check`.** Compares each feature's `acceptance.feature`
  and `eval_criteria.yaml` in the working tree with the same files at the
  baseline, and lists the scenarios and criteria added, revised or removed,
  by identifier. The baseline is the nearest `baseline/*` Git tag behind the
  current commit; `--baseline TAG` states another. Offline and read-only. It
  needs no Product Definition Graph and creates no tag. Exits 0 when equal, 1
  when any feature differs and 2 when it could not start. See
  `docs/BASELINE_CHECK.md` and ADR 0037 (#309).
- **Baseline guidance for all three agents.** The behavior-contract rule, the
  spec-planning and implementation-plan skills (backend and UI) and the level
  4 and 5 entry instructions carry one section, identical for Claude Code,
  Codex and Copilot: show what planning changed in the definition files, a
  definition change after the baseline needs a new baseline from a person,
  and run `govkit baseline check` before building. It applies only to a
  project that has a `baseline/*` tag.
- **The Development Token record schema** (#316). GovKit ships
  `governance/schemas/development-token.schema.json` and two examples for the
  record the `aipos-feature-readiness` skill writes to
  `.govkit/tokens/<feature-key>.json`. `govkit doctor` warns (D022) about a
  record it cannot read or that does not match, naming the file and the
  fields and nothing the record holds. GovKit does not issue, change or gate
  on a token. See `docs/DEVELOPMENT_TOKEN.md`.

### Changed

- **A verification run states the definition it was built against** (#313,
  ADR 0041). `govkit verification-run build` adds to the request, for each
  feature with a result, every scenario and criterion the feature holds by
  identifier, kind and revision digest, and the revision digest contract
  version. A graph on verification run contract version 3 requires both and
  refuses a run whose statement is not its baseline's. `contract_version` is
  now 3 for every document with a request. More than 5 000 stated
  requirements stops the build. `govkit verification-run push` now reads
  `/health` for every such request: a graph before version 3 gets the request
  without the statement, and one on version 1 also without scores. New
  refusals `VERIFICATION_DEFINITION_DRIFT` and
  `VERIFICATION_DIGEST_CONTRACT_MISMATCH` are explained. A run built by an
  earlier version is refused by a graph on version 3: build it again. Written
  against the graph's unmerged branch for its package 37; no test reaches a
  real graph.
- **`govkit verification-run build` stops when a feature's definition changed
  since the baseline** (#306, ADR 0038). Every feature's scenarios and
  criteria are compared with the baseline tag, whether or not they have
  results. A feature that differs is left out whole with the new reason
  `definition-changed`, the document lists each requirement as `added`,
  `revised` or `removed` under `drift`, and the command exits with the new
  status 3. Before, a changed result was left out, the rest of the feature was
  sent and the command exited 0. Both `verification-run.yml` templates fail
  the build step on status 3 and post nothing.
- **`govkit conform --feature` compares the definition with the baseline tag**
  (#307, ADR 0039). When the repository has a `baseline/*` tag behind the
  current commit, the feature's scenarios and criteria are compared with the
  same files at that tag as the required check `baseline:definition`. Any
  difference answers `escalate` with the new reason
  `definition-not-baselined`. `--baseline TAG` names another tag, and without
  `--base` the baseline's commit is the base. A repository with no such tag is
  judged as before, with unchanged output. The `loop-engineering` feature and
  goal skills name the new reason.
- **The commitment side is renamed from "baseline" to "contract"** (#310).
  "Baseline" now means only the `baseline/*` Git tag. There is no
  compatibility layer: the old names are gone, so change each one you use.
  - Command: `govkit validate-baseline` is `govkit validate-contract`.
  - Option: `--baseline <path>` is `--contract <path>` on
    `govkit validate-contract` and `govkit verify-authority`. The `--baseline`
    option of `govkit baseline check`, `govkit verification-run build`,
    `govkit discover` and `govkit maintain` is a different option and is
    unchanged.
  - File: `commitments/<key>/baseline.json` is
    `commitments/<key>/contract.json`. Rename the file in each package.
    `govkit verify-contract` fails with a message that names a package still
    holding only the old file. The file's content and digest do not change.
  - Schema: `governance/schemas/behavioral_baseline.schema.json` is
    `behavior_contract.schema.json`, its guide
    `BEHAVIORAL_BASELINE_CONTRACT.md` is `BEHAVIOR_CONTRACT.md`, and the
    fixtures folder `governance/fixtures/behavioral-baseline/` is
    `behavior-contract/`.
  - Modules: `cli/baseline.py` is `cli/behavior_contract.py`,
    `cli/baseline_check.py` is `cli/contract_check.py` and
    `cli/cmd_validate_baseline.py` is `cli/cmd_validate_contract.py`.
  - Guidance: the behavior-contract rule and the six planning and preflight
    skills of all three agents name the new command, option and file. Run
    `govkit upgrade` to receive them.
  - Unchanged: the `baseline_digest` field the graph answers with, and every
    setting name.
  - The `aipos-feature-create` skill, outside this repository, still names
    `baseline.json` at its commit 439b68e and must change in step.
- **`ci/{github,azure}/verification-run.yml` take a client identifier and
  secret, and no stored token** (#308). Replace the
  `GOVKIT_PDG_SERVICE_TOKEN` secret with `GOVKIT_PDG_SERVICE_CLIENT_ID` and
  `GOVKIT_PDG_SERVICE_CLIENT_SECRET` when you copy the new template.
- **`verify-authority` and `verify-contract` no longer follow a redirect**
  (#308). They report the graph as unreachable. Following one sent the
  read-only token to the address it named. An address in `GOVKIT_PDG_URL`
  that holds a credential, a query or a fragment is refused.
- **One transport for every call to the graph** (#308). No message or exit
  status of `verification-run push` changed.
- **The `loop-engineering` pack supports Claude Code only** (pack 2.0.0,
  #322). Its guidance was written for Claude Code and tried only there. A
  profile whose agent is Codex or Copilot can no longer select it: resolution
  refuses with `agent-integration` and installs nothing. A Codex or Copilot
  project that installed an earlier version keeps its files; `pack verify`
  still passes, and a later `pack apply` is refused and removes nothing until
  the pack is taken out of the profile. A profile that pins the earlier
  version is refused with `unavailable-pin`, whatever its agent.
- **A refused pack names its reason.** The `agent-integration` reason now
  names the pack, the agents it supports and the profile's agent, and
  `govkit pack apply` prints the reasons for an unresolved profile.
- **`govkit pack list` shows the agents each pack supports,** as `agents` in
  the JSON form and at the end of each line.

## [0.24.0] — 2026-12-06

A feature now gets one measured answer: which of its scenarios have a passing
test, and which of its criteria have a measured score that meets the target.
- **Feature evidence.** `govkit evidence --feature` reports each scenario and
  criterion of one feature, and `--changed-since` reports every feature a change
  touches. `--record` ties the result files to the commit and working tree, so
  stale results do not count.
- **Change conformance.** `govkit conform --feature` gives one answer per
  feature, and checks protected tests and files and the feature's definition.
- **Loop engineering.** The opt-in `loop-engineering` pack (1.4.2) adds skills
  for a goal prompt, a pull request loop, run records and a maintenance pass.
- **Verification runs.** A verification run for the Product Definition Graph
  is built offline, carries measured scores and can be posted from CI.
  `govkit telemetry build` exports saved results.

### Scope of this release

This is another interim release before 1.0.0. The exclusions recorded for
0.22.0 still apply:

- **Protected enforcement is not verified** (#147).
- **No consenting-team pilot observations have been collected** (#142).

Also note:

- **A local evidence record is not proof.** It is written by whoever ran the
  tests and can be rewritten without running them again. The run that counts is
  CI on a clean checkout.
- **Scenario binding is verified with pytest-bdd only.**
- **Pin updates.** The `loop-engineering` pack requires GovKit 0.24.0.
- **CI templates.** The fourteen shipped CI gates that install GovKit pin
  `govkit~=0.24.0`.

### Added

- **Feature-scoped `govkit validate` (#248).** `--feature <name>` (repeatable)
  checks only the named feature directories. A name that matches no feature
  directory is an error.
- **Known-failures record (#248).** `--known-failures <path>` names a
  caller-reviewed record of failures accepted as existing.
  - Listed failures are reported as known and do not fail the run. Unlisted
    failures fail it. A listed failure that now passes is reported as resolved
    and fails the run only with `--strict`.
  - The output states whether the record is inside the inspected tree and
    prints its SHA-256 digest. `--known-failures-digest` pins the reviewed
    record.
  - `--print-known-failures` prints the current failures in the record format.
    GovKit never writes or accepts a record.
  - Runs that use these options print a stable identifier with every result.
  - With none of the options, output and exit status are unchanged.
  - See [docs/KNOWN_FAILURES.md](docs/KNOWN_FAILURES.md) and ADR 0021.

- **Feature evidence report (#259).** `govkit evidence --feature <name>` lists
  every scenario in `features/<name>/acceptance.feature` with the test result
  bound to it.
  - A scenario is passed, failed, error, skipped or missing. The command exits
    0 only when every scenario passed, and 2 for a bad invocation.
  - A test is matched by a `govkit.scenario` JUnit property, or otherwise by
    the scenario title against the test name. The report says which.
  - Scenarios carry the identifier and revision digest that the Product
    Definition Graph computes.
  - `--json` prints the report in a versioned format, with a bundled schema
    and example.
- **Criteria in the feature evidence report (#261).** The report also lists
  each criterion in the feature's `eval_criteria.yaml`.
  - Measured scores are read from an evaluation results file,
    `govkit-eval-results*.json`, that the project's evaluation run writes.
    GovKit never starts an evaluation.
  - A backend criterion may declare a `target` (metric, comparator, value,
    unit), which is compared instead of `threshold`.
  - A backend criterion may declare an `execution_class` of `free` (default),
    `paid` or `human`. With no result, a free criterion is missing and a paid
    or human one is owed.
  - The command exits 0 only when every scenario and every criterion passed.
  - Data-form criteria are not compared, and a feature that has them is
    reported as `INCONCLUSIVE`.
  - See ADR 0023.
- **Evidence record (#263).** `govkit evidence --record`, run straight after
  the tests, writes `govkit-evidence-record.json` with the commit, a digest of
  the working tree and the SHA-256 of each result file.
  - `govkit evidence --feature` counts results only while the record still
    holds. Results with no record, or recorded before an edit, a new commit or
    a rewritten result file, make the feature `INCONCLUSIVE`.
  - The report gains a `provenance` block.
  - The target must be inside a Git repository.
  - See ADR 0024.
- **One answer per feature from `govkit conform` (#271).** `govkit conform
  --request ... --feature <name>` answers done, continue or escalate.
  - The feature's evidence report joins the change report as a required check,
    `evidence:feature`.
  - Every reason is listed with a stable code and says whether the agent or a
    person can act on it.
  - Exit status is 0 for done, 1 for continue and 3 for escalate. With
    `--feature`, a run that could not start exits 2.
  - `--json` prints a `govkit.feature-verdict` document that holds the evidence
    report and the change results.
  - Without `--feature`, output and exit status are unchanged.
  - See ADR 0028 and [docs/CHANGE_CONFORMANCE.md](docs/CHANGE_CONFORMANCE.md).
- **The `loop-engineering` pack (#283).** An opt-in pack with one skill,
  `govkit-loop-engineering-feature`, for an agent that works on one feature in
  rounds against `govkit conform --feature`.
  - The skill tells the agent to stop on done, on escalate, when two rounds
    give the same reason codes, or after a round limit (10 by default).
  - It holds a reference for driving the loop in Claude Code with `/goal`.
  - GovKit does not run the loop, and the pack adds no check or command.
  - See [docs/CAPABILITY_PACKS.md](docs/CAPABILITY_PACKS.md#the-loop-engineering-pack).
- **A goal prompt skill in the `loop-engineering` pack (#285).** Pack version
  1.1.0 adds `govkit-loop-engineering-goal`, which writes the prompt that
  starts a feature loop.
  - It reads the feature, proposes the inputs for the person to confirm, and
    shows the prompt in the conversation. It writes no file and starts no loop.
  - The feature loop skill now reads the state from the line GovKit prints,
    `Feature <name>: DONE`, `CONTINUE` or `ESCALATE`, because an agent cannot
    always show an exit status.
  - The agent stops at once when it has no change to make. It does not repeat
    a round with nothing changed.
  - The Claude Code reference states that `--max-turns` is not listed in
    `claude --help` on version 2.1.302.
- **A pull request loop skill in the `loop-engineering` pack (#287).** Pack
  version 1.2.0 adds `govkit-loop-engineering-pull-request`, for an agent that
  works on an open pull request until the project's GovKit check passes.
  - The agent acts only on that check. It reports other failing checks and
    does not act on review comments.
  - It reproduces a failure with the feature loop, commits, runs the commands
    again and pushes only what that run answered done.
  - It pushes only when the person said it may, to the pull request's branch
    only. It never force-pushes or merges.
  - It stops when the check passes, when a feature needs a person, on no
    progress, when the local run and CI disagree, or after a push limit (5 by
    default). Each stop is a line the agent writes.
- **Run records in the `loop-engineering` pack (#289).** Pack version 1.3.0
  adds a self-reported record of a loop run.
  - The agent writes it only when the person gives a path, and the path must
    be outside the working tree.
  - It holds codes and counts only: the loop, the features, each round's
    states and reason codes, the stop rule and the push count.
  - The agent writes it again after every round, so a run that is cut off
    leaves a record marked as not stopped.
  - The pack ships the schema and two examples. GovKit reads no run record,
    and a record is not evidence.
- **Revision digests under the graph's contract version 2 (#295).** The
  Product Definition Graph indexes every new baseline under version 2 of its
  revision digest contract, and GovKit now computes it.
  - A scenario's digest also covers the `Background` of its feature and of
    its `Rule`. Digests change once for scenarios under a `Background`.
  - A feature file with a second `Background` at one level, or one after
    that level's first scenario, is reported as `parse_error`, as the graph
    refuses it. `govkit evidence --feature` and `govkit conform --feature`
    report such a feature as an error where they read it before.
  - The evidence report and the verification-run document state
    `revision_digest_contract_version`.
  - `govkit verification-run build --digest-contract {1,2}` states the
    version the baseline was indexed under. The default is 2. Both
    `verification-run.yml` templates read the optional
    `GOVKIT_BASELINE_DIGEST_CONTRACT` setting.
  - When the graph refuses a run for a revision mismatch, `push` names the
    version the run was built under.
  - `change:definition` is unchanged.
  - GovKit's tests require every expectation of the engine's published
    fixture set, under both versions.
  - See [docs/VERIFICATION_RUN.md](docs/VERIFICATION_RUN.md) and ADR 0034.
- **Scores in the verification run (#299).** An evaluation result now carries
  its measured score to the Product Definition Graph.
  - `govkit verification-run build` adds the metric, the value, the unit and
    the sample size to an evaluation result that passed or failed and has
    exactly one measurement the graph accepts.
  - Any other score travels as an outcome only. The document lists it in
    `scores_left_out` with a reason code.
  - The document's `contract_version` is 2 when a result carries a score,
    otherwise 1.
  - `govkit verification-run push` reads the graph's `/health`, without the
    token, before it posts a request that carries a score. A graph on
    verification run contract version 1 gets the request without its scores.
    No usable answer from `/health` posts nothing and exits 3.
  - The metric name and the value leave the repository when the run is
    posted. A score in the `currency` unit is not sent.
  - See [docs/VERIFICATION_RUN.md](docs/VERIFICATION_RUN.md) and ADR 0035.
- **Telemetry export (#293).** `govkit telemetry build` writes saved
  `govkit evidence --feature NAME --json` reports as two OpenTelemetry files
  in the OTLP JSON Lines format.
  - The logs file holds one event for each feature and one for each scenario
    or criterion, with its outcome, title and measured score.
  - The metrics file holds two gauges at feature level. A scenario is never a
    metric attribute.
  - GovKit sends nothing and needs no OpenTelemetry package. A Collector you
    run reads the files; an example configuration is bundled.
  - A report with no evidence record is left out. Stale results are exported
    and marked.
  - See [docs/TELEMETRY_EXPORT.md](docs/TELEMETRY_EXPORT.md) and ADR 0033.
- **A maintenance pass in the `loop-engineering` pack (#291).** Pack version
  1.4.0 adds the skill `govkit-loop-engineering-maintenance`.
  - One pass runs `govkit maintain assess` and `govkit evidence --feature` for
    each feature, and reports what GovKit printed.
  - It reads only: it changes no file, runs no test and pushes nothing.
  - It ends with one line, `Maintenance pass finished: nothing to report`,
    `findings for a person` or `could not finish`.
  - The skill also writes the prompt for a pass. The person gives it to a
    trigger of their own; the pack creates no trigger and no schedule.
- **Posting a verification run from CI (#281).** `govkit verification-run push
  --run <file>` posts the request of a built run to the Product Definition
  Graph.
  - The address (`GOVKIT_PDG_URL`) and a service token
    (`GOVKIT_PDG_SERVICE_TOKEN`) come from the environment. The token is
    separate from the read-only `GOVKIT_PDG_TOKEN`.
  - Exit status 0 when the run is recorded, already recorded or there is
    nothing to send, 1 when the graph refused it, 3 when it gave no usable
    answer, 2 when the push could not start.
  - New `verification-run.yml` templates for GitHub and Azure run the tests,
    record, build and post. They run on the default branch only and are
    skipped until `GOVKIT_BASELINE_TAG` is set. They are not gates and are in
    no install set; copy one only if you have a graph.
  - See ADR 0032 and [docs/VERIFICATION_RUN.md](docs/VERIFICATION_RUN.md).
- **A verification run for the Product Definition Graph, built offline (#279).**
  `govkit verification-run build` projects the recorded results of every
  feature into the request the graph accepts, and sends nothing.
  - The request holds identifiers, revision digests, kinds and outcomes. It
    holds no title, path, message or score.
  - Each result is compared with the baseline tag in the checkout. A scenario
    or criterion that is new or edited since the baseline is left out and
    listed with a reason; the others are still sent.
  - Results are sent only when the evidence record is current and was written
    from a tree that matched its commit.
  - Exit status 0 when a request was built, 1 when nothing can be sent, 2 when
    the run could not start.
  - Posting the run is a later step. See ADR 0031 and
    [docs/VERIFICATION_RUN.md](docs/VERIFICATION_RUN.md).
- **A generated pipeline can judge the features a change touches (#277).**
  `"features": "changed"` in the pipeline settings makes the generated entry
  point judge every touched feature in its one engine run.
  - Each feature gets its own checks, named `evidence:feature[<name>]` and
    `feature:<identifier>[<name>]`, and its own done, continue or escalate
    answer.
  - Standard output is still the change-results record and the exit status is
    still 0 or 1. A new optional `feature_output` input names a file for the
    answers (`govkit.feature-verdicts`).
  - Without the setting, generated files and results are unchanged.
  - See ADR 0030 and [docs/PIPELINE_GENERATION.md](docs/PIPELINE_GENERATION.md).
- **Evidence for the features a change touches (#275).** `govkit evidence
  --changed-since <base>` reports every feature with a changed file between the
  base commit and the working tree, and exits 0 only when each passed.
  - The evidence gate templates for GitHub and Azure now record the results
    after the tests and run this report. Anything but a pass fails the job.
  - A change that touches no feature directory judges none.
  - The existing whole-repository step and the command without the option are
    unchanged.
- **Feature artifact checks without a level (#273).** With `--feature`,
  `govkit conform` runs the feature artifact checks of `govkit validate` when
  the accepted profile selects them.
  - `gherkin-delivery` selects the seven level 4 checks; `llm-evaluation` adds
    the five level 5 checks. Each is a check named `feature:<identifier>`.
  - `feature:eval-prediction` is advisory and never a pass.
  - `repository.project_type` in the accepted profile picks the
    `eval_criteria` schema. Without it, schema validation is unknown.
  - A profile without `gherkin-delivery`, and `govkit validate`, are unchanged.
  - See ADR 0029 and [docs/CHANGE_CONFORMANCE.md](docs/CHANGE_CONFORMANCE.md).
- **Protected tests and files in change conformance (#269).** The conformance
  configuration accepts an optional `protected` section, and `govkit conform
  --request` then adds `change:protected`.
  - Existing files under `tests` may only gain lines; new test files pass.
  - Existing files under `files` may not change.
  - The count of each declared escape marker may not rise.
  - Without the section, reports are unchanged.
  - See ADR 0027 and [docs/CHANGE_CONFORMANCE.md](docs/CHANGE_CONFORMANCE.md).
- **Definition check in change conformance (#267).** When a change touches a
  feature's `acceptance.feature` or `eval_criteria.yaml`, `govkit conform
  --request` adds `change:definition`.
  - Adding scenarios and criteria passes.
  - Removing or altering an existing scenario, a `Background` above one, or an
    existing criterion fails, with one finding each.
  - A change that touches no definition file has the same report as before.
  - See ADR 0026 and [docs/CHANGE_CONFORMANCE.md](docs/CHANGE_CONFORMANCE.md).
- **Stated test result location (#265).** `govkit evidence --record --junit
  PATTERN` says where a project's JUnit XML is, for runners that do not use
  the default file names (Maven and Gradle write `TEST-*.xml`).
  - The record keeps the patterns and `--feature` reads them from it.
  - A pattern must stay inside the target and match JUnit XML only.
  - A recorded result file that was deleted now makes the results stale.
    Before, the remaining results still counted.
  - See ADR 0025.
  - Without `--feature`, output and exit status are unchanged.
  - See [docs/EVIDENCE_REPORT.md](docs/EVIDENCE_REPORT.md) and ADR 0022.

### Changed

- **The version is 0.24.0.**
  - The gate templates in `ci/github/` and `ci/azure/` install
    `govkit~=0.24.0`.
  - The `loop-engineering` pack is version 1.4.2 and needs GovKit 0.24.0 or
    later. Its skills use `govkit conform --feature`, which 0.23.0 does not
    have.

### Fixed

- **The headless command in the `loop-engineering` pack is single-quoted.**
  Pack version 1.4.1. Three Claude Code reference files showed
  `claude -p "/goal <condition>"`. Every condition holds backticks, and inside
  double quotes a shell runs the text between them as a command. The files now
  show single quotes, say why, and say how to write an apostrophe inside the
  prompt. The single-quoted command has not been run by an agent.
- **`govkit evidence` no longer counts skipped tests as passed (#256).**
  - "Working" is `PASS` only when at least one test ran and none failed,
    errored or was skipped. A run with skipped tests and no failure or error
    is `INCONCLUSIVE`, and the detail gives the counts and names the first
    skipped tests. A failure or an error still reports `FAIL`.
  - Skipped tests are read from the suite's `skipped` count and from
    `<skipped>` elements in JUnit XML. An expected failure written as skipped
    is treated as skipped.
  - A skipped test no longer counts as a measured duration for "Fast". Where
    a report counts skipped tests without marking them, "Fast" is
    `INCONCLUSIVE` unless a test exceeds the threshold.
  - A test count that is not a whole number reports `ERROR` instead of
    stopping the command.
  - **Behaviour change.** A project with skipped tests now exits 1 where it
    exited 0, even when another dimension is measured and passing. The copied
    `evidence-gate` template fails for such a project until the skips are
    removed. A dimension with no report at all still does not block.

## [0.23.0] — 2026-11-02

Architecture decisions that rest on untested assumptions get bounded
experiments instead of an approval label or an indefinite block.
- **Recording.** A feature records each experiment's criteria, permitted effects
  and evidence. `govkit validate`, request planning and change conformance check
  those records without ever treating missing, stale or outstanding evidence as
  a pass.
- **SOAA.** The `skill-oriented-agent-architecture` extension 0.2.0 applies
  proportionally, starting with a single agent and fixed skills. An optional
  applicability check reports which local cases passed experiments cover.
- **Independent routing.** LLM, SOAA and multi-agent guidance now route
  independently.

### Scope of this release

This is another interim release before 1.0.0. The exclusions recorded for
0.22.0 still apply:

- **Protected enforcement is not verified** (#147).
- **No consenting-team pilot observations have been collected** (#142).

Also note:

- **Evidence is synthetic.** The experiment loop's acceptance evidence is
  bundled synthetic fixtures run from a clean wheel. It shows GovKit's record
  handling, not observed execution, application behavior or SOAA conformance.
- **UI preflight is unchanged.** UI features don't yet carry the experiment
  outcome.
- **Pin updates.** Profiles that pin `application-governance` 1.1.2 or
  `skill-oriented-agent-architecture` 0.1.0 need a pin update. The SOAA pack now
  requires GovKit 0.23.0.
- **CI templates.** The twelve shipped CI gates pin `govkit~=0.23.0`.

### Added

- **Architecture experiment records** (ADR 0020). Two versioned contracts let
  a feature record contained experiments that resolve material architectural
  uncertainty:
  - `experiment-set`, for an optional `features/<feature>/experiments.yaml`;
  - `preflight-outcome`, for a single machine-readable block in
    `architecture_preflight.md`, with the statuses `approved-for-planning`,
    `experiment-required`, `adr-required` and `blocked`.

  A pure assessor (`cli/experiments.py`) and a bounded, read-only store
  (`cli/experiment_store.py`) report errors, outstanding work and unverifiable
  evidence. Evidence becomes stale when a requirement, dependency or evidence
  file changes, when criteria are edited, when inputs are re-pinned or when the
  result expires. Stale reliance is an error. Synthetic results never satisfy an
  application-evidence requirement. Six example scenarios live in
  `governance/examples/experiments/`. A clean assessment means the records are
  consistent and current; it does not show execution or SOAA conformance.
  See `docs/ARCHITECTURE_EXPERIMENTS.md`.
- **`govkit validate` checks architecture experiments.** It adds one result
  line per finding to each feature that declares `experiments.yaml` or a
  `preflight_outcome` block. Features declaring neither see unchanged output.
  - Errors fail. Outstanding or unverifiable evidence warns, and fails with
    `--strict`, which also now covers this case.
  - The new `--only experiments` flag runs just these checks at any level.
  - Every feature install now ships the `experiment-set` and
    `preflight-outcome` schemas.
  - The GitHub and Azure `quality-gate.yml` templates gain an
    `architecture-experiments` job. It runs the non-strict check only when a
    non-starter feature declares either record.
  - Request planning and change conformance consume the records through
    `experiment` references; see *Experiment references in request planning
    and change conformance* below.
- **Agent guidance for the experiment workflow** (backend, CLI and data, all
  three agents).
  - Architecture preflight gains §6.5, *Uncertainty Classification and
    Outcome*:
    - Established boundaries need no experiment.
    - Known violations still need an ADR.
    - A material, untested assumption gets an `experiments.yaml` entry and the
      `experiment-required` outcome.
  - Spec planning plans only the experiments while one is required.
  - Implementation planning adds experiment increments, reassessment and a
    `govkit validate --target . --strict` completion check.
  - GenAI preflight, the generic spec-compliance rule and the L4/L5 entry
    instructions follow the same path.
  - The preflight templates gain §8.5 and the outcome block, and the plan
    templates gain *Reassessment and Completion*.
  - The backend, CLI and data starters ship an honest unfinished outcome
    (`blocked`, "Preflight not yet completed."). Non-strict CI passes on it,
    and `--strict` blocks completion until the preflight is done.
  - Mismatched experiment digests now report their current values.
- **`govkit extension list --installed --target <path> [--json]`** lists the
  extensions a project actually has: legacy copies under `extensions/` and
  declarative packs under `.govkit/packs/`.
  - Each listing gives contract sets, capability tokens, `applies_to` globs and
    repository-relative resources, including the README.
  - Declarative packs are usable only when the pack lock verifies.
  - It reports legacy and declarative copies of the same extension, and pack
    folders the lock doesn't record. It exits 1 unless everything is usable.
  - It is read-only, and the JSON follows the new `extension-inventory` schema.
  - `.govkit/skill_context.yaml` entries gain `source`, `root`, `status` and
    `conflicts`, and now include verified declarative packs. The
    `legacy:extensions` check warns about conflicting copies.

- **SOAA applicability coverage check.** The `skill-oriented-agent-architecture`
  pack adds an optional check, `soaa-applicability` (`required: false`). Run it
  with `govkit pack check` or `govkit conform --execute-pack-check`.
  - It validates a feature's `soaa_applicability` block. Unknown conditions
    and incomplete omissions are not satisfied.
  - It reports whether the claimed GK-SOAA cases are cited by passed experiment
    criteria with sufficient evidence.
  - Exit 0 means satisfied, 1 not satisfied, 2 invalid input. The JSON output
    includes the SHA-256 of each input file.

  It needs GovKit 0.23.0 or later and becomes required only when accepted
  policy lists it. It executes no application tests and makes no SOAA
  conformance claim.

- **Experiment references in request planning and change conformance.**
  Requests can reference `features/<feature>/experiments.yaml` records with the
  new reference kind `experiment`.
  - A defect or bounded request that references an experiment routes to
    `full-feature` and records the non-blocking decision
    `experiment-escalated`. Architecture work keeps its workflow.
  - The plan adds the `experiment-record` artifact. Change conformance assesses
    each referenced record at `--observed-at`. Errors such as stale reliance
    FAIL; outstanding experiments or unverifiable evidence are UNKNOWN, which
    never passes.
  - `artifact:architecture-preflight` honors a declared outcome block:
    `blocked` or an invalid block FAILs, and `experiment-required` and
    `adr-required` are UNKNOWN.

  Requests without experiment references plan, replay and conform exactly as
  before. Experiments are never executed. An eighth workflow example and an
  eighth change pilot cover the path.

- **Installed-wheel acceptance of the architecture experiment loop.**
  `tests/wheel_experiment_smoke.py` runs acceptance scenarios S1–S6 from a
  clean runtime-only wheel for Claude Code, Codex and Copilot. CI runs it in
  the `wheel-smoke` job.
  - Legacy route: L5 api apply, both extensions, `init`, then `validate` on the
    bundled scenarios, with and without `--strict`.
  - Declarative route: profile and pack apply, `extension list --installed`,
    `request plan` and `conform` on a real Git repository.
  - It also runs the `soaa-applicability` check.

  `docs/ARCHITECTURE_EXPERIMENTS.md` gains a step-by-step development loop and
  *Starting a consuming-project pilot*. All records are synthetic fixtures.

### Changed

- **Application Governance 1.2.0.** The request-planning skill explains
  experiment references: reference each record without a digest, and never
  record an experiment as passed or adopted for the owner. Profiles that pin
  1.1.2 need a pin update. The bundled maintenance example now offers 1.3.0
  as its synthetic newer release.
- **LLM, SOAA and multi-agent guidance route independently** in the Claude
  Code, Codex and Copilot payloads.
  - L5 backend instructions load SOAA contracts when a feature uses governed
    runtime skills or an adaptive agent loop, including a single agent with
    fixed skills. `multi_agent: true` no longer gates them; it still gates
    multi-agent topology (`agent_topology.md`).
  - LLM contracts load when the feature calls language models (`mode: llm`).
  - Instructions, rules and skills find extension resources in either install
    root, legacy `extensions/<id>/` or declarative
    `.govkit/packs/<id>/<digest>/`, preferring
    `govkit extension list --installed`.
  - Preflight §2.6 scans both roots, reads `contract_sets[].capabilities` and
    `contract_sets[].applies_to`, and halts on reported conflicts.
  - The L5 preflight template and starters retitle §15 *Agent Architecture*:
    15a covers SOAA applicability and 15b covers topology. Final Status gains
    a SOAA line.
  - Validation and both `multi-agent-gate.yml` templates are unchanged:
    topology is still checked only with `multi_agent: true`.
- **`skill-oriented-agent-architecture` 0.2.0.** SOAA can now be applied
  proportionally, starting from one agent with fixed skills. Contract-set IDs,
  the 32 capability tokens and contract paths are unchanged. The pack digest
  changes, so profiles pinning 0.1.0 need a pin update.
  - An explicit `capability_pack` block declares the README, the new advisory
    files, the catalog and the template, so declarative installs now include
    them. Legacy `extension add` copies them too.
  - New advisory `SOAA_APPLICABILITY.md` (applicability matrix with 12
    condition IDs, the omission rule and a system-level role and writer map)
    and `SOAA_EXPERIMENTS.md` (patterns E1–E5, stopping conditions and their
    mapping to `experiments.yaml`).
  - New `catalog/gk-soaa-cases.yaml`: GovKit local cases GK-SOAA-01 to 16 plus
    nine conditional cases, each tied to conditions. They are not SOAA
    assertions.
  - New `templates/preflight-soaa.md`: the Section 15a applicability block.
  - The README opens with the single-agent path, the three layers and the
    claim boundary, and shows legacy and declarative installs.
  - Contract edits: roles are mapped once at system level, with changed rows
    per feature; verification follows applicability, and omissions need
    evidence. Binding modes separate fixed binding from a model choosing from
    a fixed menu, which keeps null selection.
  - The authority formula now subtracts `ProhibitedAccess(skill)` explicitly.
    This is stricter and follows the SOAA v0.2 guide.
  - The metadata key spelling and instruction-precedence differences from the
    guide are recorded, not resolved. Keys are not renamed, and the
    package-profile compatibility claim is marked blocked pending source.
  - Every contract's *Source alignment* table lists open discrepancies.
- **Extension applicability no longer follows a file-name glob alone.**
  Preflight §2.6 (all six copies) treats an `applies_to` match as a prompt to
  confirm a declared capability, so a feature touching `tests/…` is no longer
  pulled into SOAA. The backend preflight skill, the L5 template and the L5
  starters add a §15a item for the applicability block.

### Fixed

- CLAUDE.md and `scripts/README.md` no longer say that `govkit init`
  starters omit `plan.md` and `architecture_preflight.md`. Starters ship both;
  only the PowerShell smoke script's own feature omits them.
- The backend `eval_criteria.yaml` schema now accepts the documented
  `multi_agent` topology flag and `multi_agent_evaluation` block. Previously,
  uncommenting the L5 starter's multi-agent block as instructed made the
  feature fail the quality gate's schema validation.
  `multi_agent_evaluation` requires `multi_agent: true`, and unknown keys
  remain rejected.
- `.govkit/skill_context.yaml` now reports each extension's capability tokens
  from `contract_sets[].capabilities`, where the manifest schema declares them.
  The list was previously always empty for real manifests. A top-level
  `capabilities` list is still honored.
- Legacy extension validation now applies the shared manifest schema before
  checking paths, preventing malformed fields from receiving a structural
  conformance pass. Manifest parsing rejects duplicate YAML keys and aliases,
  consistent with declarative pack loading, and malformed descriptions produce
  a warning instead of crashing extension reporting.
- `govkit init` next steps now name the skills the install actually ships,
  using the agent's invocation syntax (`$govkit-…` for Codex,
  `/govkit-…` for Claude Code and Copilot). UI features are pointed to the UI
  preflight and planning skills, not GenAI preflight. Without a recorded agent,
  skills are named without guessing a syntax.
- The L5 backend and CLI starter preflights now match the governed template:
  they include §15 Agent Topology and number Final Status §16 with its
  multi-agent line. Governed templates and the data starter name skills by
  their installed `govkit-` names.

## [0.22.0] — 2026-10-08

Governance becomes declarative and composable. A team selects the capabilities
it needs (application governance, Gherkin delivery, LLM evaluation and others)
in an explicit profile, installs only those packs, and checks each change against
what actually changed in Git. Level-based installation is unchanged and fully
supported: existing projects need no action, and `govkit migrate` previews an
optional conversion.

### Scope of this release

This is an interim release before 1.0.0. Two release-candidate criteria are
deliberately left out of it:

- **Protected enforcement is not verified** (#147). GovKit generates CI entry
  points and evaluates conformance, but it does not prove that a repository's
  branch protection requires them or that a label or path filter cannot skip
  them. Enforcement relies on each team following its pipeline deployment
  policy.
- **No consenting-team pilot observations have been collected** (#142).

Also note:

- Opted-in project and pack commands run as ordinary, unsandboxed subprocesses.
  The isolated command worker added here is a separate primitive that `conform`
  does not use yet.
- Generated pipeline writes need POSIX filesystem operations and are not
  certified on Windows.

### Added

- **Declarative profiles** (#181, #182). `govkit profile preview|apply` records
  the capabilities, controls and accepted sources a project selected, together
  with a replayable resolution. Only profile metadata is written; project-owned
  content and any legacy marker are preserved. See
  `docs/DECLARATIVE_PROFILES.md`.
- **Capability packs** (#183). `govkit pack list|preview|apply|verify|check`
  installs pinned resources and native skills for Claude Code, Codex and Copilot,
  recorded in a verifiable lock, without a legacy marker. See
  `docs/CAPABILITY_PACKS.md`.
- **Conformance checks** (#184). `govkit conform` reports typed check results
  and the evidence each requirement needs. Required evidence that is unknown,
  skipped or unconfigured cannot pass. Pack command execution is opt-in. See
  `docs/CONFORMANCE.md`.
- **Brownfield discovery** (#185). `govkit discover` inspects an existing
  repository without writing anything and asks focused questions instead of
  requiring a full calibration. Observed code is never treated as accepted
  policy. See `docs/BROWNFIELD_DISCOVERY.md`.
- **Request workflows** (#186). `govkit request template|plan` plans
  proportionate evidence for a defect, enhancement, refactor or full feature.
  See `docs/REQUEST_WORKFLOWS.md`.
- **Change conformance** (#187, #212, #213). Requests are evaluated against the
  actual Git changes, so a small security, data or public-contract change gets
  its additional controls whatever its label. Accepted policy can raise the
  per-file observation budget for repositories with larger tracked files. See
  `docs/CHANGE_CONFORMANCE.md`.
- **Legacy migration** (#189). `govkit migrate preview|apply|rollback` proposes a
  profile from an existing L3/L4/L5 install, preserving configured requirements
  and customizations. Apply requires the exact reviewed preview digest, and
  rollback refuses to touch edited files. See `docs/LEGACY_MIGRATION.md`.
- **Maintenance assessment** (#190, #191).
  `govkit maintain inventory|assess|preview|verify|refresh` reports installed
  resource versions and drift, compatible releases, governance fit and CI facts,
  and keeps unknown freshness explicit. See `docs/MAINTENANCE_INVENTORY.md` and
  `docs/MAINTENANCE_ASSESSMENT.md`.
- **Gate catalog and pipeline generation** (#192, #193, #194).
  `govkit pipeline catalog|preview|check|generate` produces paired, pinned
  GitHub Actions and Azure DevOps entry points that share one conformance
  invocation, without overwriting existing workflows.
  `pipeline evidence|assess|upgrade-preview` admits PR runs and compares
  provider evidence. See `docs/GATE_CATALOG.md`, `docs/PIPELINE_GENERATION.md`
  and `docs/PROVIDER_EVIDENCE.md`.
- **Posture reporting** (#195, #196, #197). `govkit posture export|change|aggregate`
  exports privacy-filtered maintenance and change reports and counts them
  offline across a chosen cohort. See `docs/POSTURE_REPORTING.md`,
  `docs/CHANGE_POSTURE.md` and `docs/POSTURE_AGGREGATION.md`.
- **Isolated command worker** (#219). An opt-in Docker primitive runs a command
  against validated file snapshots with no host mounts or environment, inside
  resource, output and deadline bounds. See `docs/COMMAND_WORKER.md`.
- **Capability-based onboarding** (#199). The README now leads with an executable
  onboarding guide, `docs/CAPABILITY_ONBOARDING.md`, that needs no level flags or
  mandatory calibration.

### Changed

- **Skill names** (#199, #200). GovKit-owned skills install under `govkit-`
  names for all three agents, and source folders match their installed names.
  Pack versions: Application Governance 1.1.2, Gherkin Delivery 1.0.2, LLM
  Evaluation 1.0.2. Existing pinned layouts stay verifiable; a reviewed update
  removes only unchanged owned files and never overwrites an edited skill.
- **Extension skills** (#203) installed under an `install_as` prefix now use that
  prefix consistently in their `name` and sibling references.
- **Shared skills** (#204) render only the guidance for the installed project
  type (backend, data or UI).
- **CI gate selection** (#192). Agent manifests now reference one shared CI
  selection table. All 258 existing legacy selections produce the same files.
- **`gherkin-official`** (#177): the optional baseline dependency now allows
  versions below 43.

### Fixed

- **The ADR approval gate could report success without evaluating any ADR**
  (#180). Both provider templates now pass changed paths correctly, stop when
  the base or diff is unavailable, and work from a monorepo service directory.
  Run `govkit upgrade` to receive the corrected gate; a copy your team edited is
  protected and needs a manual review.
- **Installed rule scopes and UI guidance** (#202). Rules no longer skip outbound
  ports or load L5 model rules on unrelated edits, and UI work is no longer sent
  to unavailable skills or a five-artifact gate.
- **Explicit-only skill invocation** (#205, #188 item 8). Otter's user-POV story
  skill keeps its explicit-only policy across Codex, Claude Code and Copilot,
  including protected refresh of historical pack locks.
- **Windows deep-path installs** (#201, #129). The wheel's private extension
  asset root moves from `cli/extension_packs/` to `cli/ext/`, leaving room for a
  124-character virtualenv path with long paths disabled. Public extension IDs,
  resource contents and consumer paths are unchanged.
- **Git scope diagnostics** (#210). When bounded Git capture exceeds a budget,
  conformance now reports which budget and path, instead of a generic scope or
  schema error.

### Deprecated

- **Level-based legacy installation is deprecated, starting with 1.0.0** (#149).
  This release announces the policy; nothing changes in 0.22.0, and the runtime
  notice switches on with 1.0.0. The policy covers `govkit apply`/`govkit upgrade`
  level-based installs, the `--level` flag, legacy variant/flat agent manifests
  and `.govkit/marker.json` as the configuration source for legacy commands.
  Every covered input stays supported and optional, with unchanged behavior,
  throughout 1.x. Removal comes no earlier than 2.0.0, which ships at least
  six months after 1.0.0 **and** after at least two minor releases (1.1.0, 1.2.0)
  carrying the warning, whichever is later. It also waits for profile
  equivalents of the marker-only features (#220): PDG authority checks, stack
  overlays, feature/fix scaffolding and extension/evidence project facts. From
  1.0.0, a command that consumes a covered input prints a one-time stderr notice;
  set `GOVKIT_NO_LEGACY_WARNING=1` to suppress it. `govkit migrate` previews a
  conversion. See the deprecation policy in `docs/LEGACY_MIGRATION.md`.

## [0.21.1] — 2026-09-19

### Fixed

- **The installed Gherkin reference now documents the identifiers a behavior
  contract requires.** `GHERKIN_TAGS.md` and `GHERKIN_CONVENTIONS.md` are copied
  into every target project, and for most projects they are the only Gherkin
  guidance that arrives — yet neither mentioned `@rule:` or `@scenario:`. A team
  following them exactly authored none, and `govkit validate-baseline` then
  refuses the package: a *derived* identifier, slugified from an element's name,
  changes when the name does and cannot bind an approval. **The behavior contract
  released in 0.21.0 was unreachable for anyone who followed the shipped
  conventions.**

  The rule was documented — in the govkit-plugins marketplace plugin, which a
  team may never install. Documented on one side of a distribution boundary and
  enforced on the other.

  **Existing projects need `govkit upgrade`** to receive the corrected file; it
  installs as a governed contract, so a project that edited it keeps its own
  version.

## [0.21.0] — 2026-09-19

Behavior becomes a versioned commitment rather than a description. A feature's
Gherkin can now be bound to an exact source revision, checked for drift
locally by anyone, and — for teams running a Product Definition Graph —
checked at merge for whether that commitment is *still* authorized.

**Nothing here is on by default.** A project with no PDG is unaffected: the
new `authority` block is absent, `verify-authority` reports *not applicable*,
and `validate-baseline` works entirely offline with no engine of any kind.

### Added

- **Behavioral baseline contract v1** — a portable JSON document binding the
  exact Rules and scenarios of a feature to an immutable source revision via a
  canonical digest, with qualified references of the form
  `<source-key>/<feature-key>#<kind>:<slug>`. A baseline may not assert its
  own approval; approval lives elsewhere, which is what makes a forged local
  file useless.
- **`govkit validate-baseline`** — check a working tree against the revision a
  baseline was approved at. Purely local, no network. Refuses an empty scope,
  package sources, a symlink escaping the target, and any digest mismatch,
  and reports which reference drifted rather than a single pass/fail.
- **Gherkin closure digest and change classification** — the digest covers the
  *effective* steps after Background inheritance, so a change to a Background
  is a change to every scenario under it. Edits are classified by the
  materiality test — whether a passing implementation could now fail — into
  cosmetic (no action), clarifying (readiness re-run) and semantic (refinement
  and a reissued Development Token). Reordering `Examples` rows, `And`/`But`
  continuations and keyword case are *not* material; a change of actor,
  condition, outcome or step sequence is.
- **`govkit verify-authority`** — ask a Product Definition Graph whether the
  commitment a baseline names still authorizes work. **Opt-in**, with four
  outcomes rather than two: no PDG configured, authorized, not authorized, and
  *could not determine* — because reporting a network failure as a rejection
  tells someone their approval is bad when their connection is bad. No
  caching: an invalidation is precisely what a cache would hide. The client is
  stdlib `urllib`, read-only by construction, and requires `https` before a
  credential is sent.
- **`.govkit/marker.json` `authority` block** — `source` is `none` or `pdg`,
  and **absent means `none`**, so every existing install keeps working
  untouched. It survives a marker rewrite, so an upgrade cannot silently
  disable a gate.
- **`pdg-authority-gate.yml`** (GitHub Actions and Azure DevOps) — the
  enforced check at merge, where branch protection makes it a real chokepoint
  and where it can still see an authorization withdrawn *after* the work
  began. On GitHub it runs as `pull_request_target` so its own definition
  comes from the protected base branch rather than from the branch it is
  gating; it reads the checked-out tree and executes nothing from it. Azure
  has no equivalent, and the template says so rather than implying parity.
  **Install only if you have a PDG.**
- **`govkit doctor` reports the authority mode** as context, not a finding.
- **`govkit verify-contract`** — the command a CI gate runs. Checks **every**
  commitment in the repository (`commitments/<key>/baseline.json`) for both
  local drift and current authority, rather than one path a variable points
  at, so a code change whose contract files were untouched is still gated. Both
  provider templates call it with identical flags, which is what makes their
  outcomes equivalent rather than merely similar. `--base-ref` lets it refuse a
  commitment deleted from the tree while the decision service still says it
  authorizes work — retirement is invalidation, not `rm`.
- **`commitments/<key>/commitment.json`** — the id the decision service
  assigned, recorded beside the baseline and deliberately outside it. The
  baseline is digested, so writing the returned id into it would break the
  binding to the very baseline that id was issued for.
- **`govkit inspect-package`** — draft a baseline from an existing feature
  package. It is **incapable of producing an approval**: the draft omits
  `opportunity`, which the schema requires and which is a decision rather than
  a fact about the repository, so it does not validate and cannot be
  authorized even if pointed at a live commitment. Elements with no authored
  `@rule:`/`@scenario:` tag are flagged rather than converted, because a
  derived identifier changes when a name does and a baseline refuses it.
- **A behavior-contract rule for all three agents**, installed at L4 and L5 and
  **inert unless `authority.source` is `pdg`** — so existing adoption at any
  level is not retroactively reinterpreted. It refuses inferred exclusions,
  behavior nobody asked for, relaxed thresholds and self-widened tool
  authority; keeps refactoring explicitly legal; separates execution
  permission from product approval; and routes a conflict to a person. The six
  planning skills carry the same precondition where it is acted on.
  The risk is not having no PDG — that is the default and it is fine — it is
  a project whose owners believe it verifies and silently does not.

### Fixed

- `govkit doctor` no longer aborts on a `.govkit/marker.json` that parses but
  is not shaped like a marker (for example `"authority": "pdg"` written as a
  string). That line prints before the findings, so the crash cost the entire
  report.

### Known limits

Stated because the release is the first thing an adopter reads, and each of
these is a thing the gate does **not** do:

- **An earlier green check cannot authorize indefinitely, and nothing here
  closes that window.** The check proves authority when it runs; merge happens
  later. GitHub's "require branches to be up to date" and Azure's
  build-validation expiration narrow it, and both are off by default. An
  invalidation inside the window lands the change and the *next* pull request
  fails — detected, not prevented.
- **A check cannot protect the file that defines it.** Use CODEOWNERS (including
  an entry for CODEOWNERS itself) or Azure required reviewers on the gate and
  the marker.
- **Azure cannot be given the guarantee GitHub has**: it builds pull-request
  validation from the source branch, so an edited pipeline runs with the
  credential during validation.
- **A PDG must be served over TLS.** The client refuses to send a credential to
  a non-https endpoint, and no localhost exception exists.

## [0.20.0] — 2026-09-02

Third-party content enters the kit, on govkit's terms: pinned, attributed,
opt-in, and never clobbering what a team wrote. Extension packs can now carry
agent skills, the first such pack vendors Tim Ottinger's otter-skills, a new
`govkit-pr-author` skill authors governed pull requests for all three agents,
and `--from-git` lets a project pull a pack straight from its source
repository with the commit pinned into the project's own copy.

### Added

- **`govkit-pr-author` skill** (all three agents, every level) — author and
  open a governed pull request: determine the lane (feature / fix /
  architecture-governed L3 / ungoverned), link the governing artifacts,
  report only evidence that actually ran, keep ADR status derived, route by
  the recorded CI platform, refuse the default branch, and never merge.
- **Extension packs can carry agent skills.** A pack manifest may declare
  `skills` (`{path, install_as}` entries) and an `origin` provenance block;
  `govkit extension add` installs each declared skill into the applied
  agent's skills directory, skipping any directory that already exists
  (`--force` refreshes). Third-party content never clobbers team edits.
- **`extension add --from-git <url> [--ref <sha>]`** — fetch an extension
  pack from any git repository whose root carries a govkit `manifest.yaml`.
  govkit's only network touch, on this explicit opt-in; the resolved commit
  is pinned into the installed manifest's `origin.upstream_ref`, so the
  committed project copy is the record and upstream updates arrive as
  reviewable diffs on re-add.
- **`otter-skills` extension pack** — seven software-craft skills (unit
  testing, atomic commits, story splitting, naming, legacy-code safety,
  refactoring review) vendored from
  [tottinge/otter-skills](https://github.com/tottinge/otter-skills) at a
  pinned commit, Apache-2.0 with upstream LICENSE/NOTICE shipped in the
  pack. Installs as `otter-<skill>`; refresh via
  `scripts/sync_otter_skills.py` (dev-time only — installs stay offline).

## [0.19.0] — 2026-08-15

Three things a governed repo could previously only assert about itself, it can
now show: that a defect fix restores established behavior, that a quality score
was measured rather than predicted, and that an ADR was approved by someone
entitled to approve it. Plus `govkit verdict`, which asks the same question of
an autonomous agent's own run.

### Fixed

- **`govkit upgrade` no longer reverts your stack to the bundled baseline**
  (#132). The six architecture docs that vary by stack are installed from
  `cli/stacks/<id>/` but live under `docs/<area>/architecture/`, a path every
  manifest declares as `governed` — and upgrade re-installs governed contracts
  with `skip_existing=False`. It overwrote each with the stack-agnostic copy
  and re-stamped the header `baseline: govkit@<version>`. A Go, .NET, JVM or
  Node team's architecture contracts silently became Python/FastAPI ones.
  Upgrade now re-applies the marker's stack overlay after the governed refresh,
  through the same edit-protection path, so a user-edited doc is still refused
  and `--force` reinstates the stack's doc rather than the baseline.

  The falsified baseline key mattered on its own: `doctor`'s D006 skips
  `govkit@` baselines, so once every stack doc carried one, stale-overlay
  detection reported nothing for the life of the repo.

  The issue reported this as the `govkit:editable` guard missing local edits
  after a "baseline key rename". There is no rename and the guard is sound — a
  hashed, user-edited doc is correctly refused. `python-fastapi` ships the same
  content as the baseline, so clobbering it changed the baseline key while
  leaving the body hash identical, which is what the report observed.

### Added

- **`govkit verdict`** — for a harness driving an autonomous agent: may this run
  open a PR? The agent cannot answer that about itself, and neither can its exit
  code. Across five real headless runs — a clean fix, a correct refusal, a stop
  at the ADR gate, and two bad outcomes — `claude -p` returned
  `subtype: success` and exit 0 every time, so the verdict is derived from the
  working tree, the diff and the gates instead.

  Four outcomes, kept distinct on purpose: `0` FIXED, `1` REJECTED, `2` REFUSED,
  `3` BLOCKED. **A refusal is a success.** Coding it as failure invites a retry
  loop, and a retry loop against a gate the agent cannot honestly clear is the
  pressure that produces self-certification.

  Two gates exist because real runs failed them. `red-before-green` reverts the
  source, keeps the new tests and requires a failure — every run asserted a
  red-green cycle in its own summary. `citation-predates-fix` rejects a run that
  modified the source it cites as `expectation.source`; one agent recovered a
  contract from git history, restored it, cited it, and passed every govkit gate,
  because `validate` checks the cited path resolves rather than that it predates
  the fix.

  govkit's own ADRs are carved out of the `Accepted` check, on the same
  `govkit:editable` body hash `govkit validate` and the CI gate use: govkit
  ships one that says `Accepted` because it is govkit's decision, and without
  the carve-out the first run after adoption was rejected for an ADR the team
  never wrote.

  govkit supplies the measurement; the harness still makes the decision, per
  `AUTONOMOUS_BUGFIX_AGENT_ANALYSIS.md` §5.3.


- **ADR approval attestation.** An ADR's `Accepted` status is now a derived
  state rather than typed text. The governance rules gate implementation on it
  — *"ADRs … must be Accepted before implementation proceeds"* — and nothing in
  `cli/` or `ci/` had ever read it.
  - `governance/approval_policy.yaml` (+ its schema) names which platform
    logins hold the Approver role. `AUTHORITY_AND_APPROVAL_CONTRACT.md`, which
    govkit ships to govern *its users'* agent systems, states that "a reviewer
    does not gain approval authority" and lists "approval by an unauthorized
    identity" among prohibited patterns — so a review becomes an approval only
    once a policy says that identity may give one. Ships inert, with a
    `YOUR_APPROVER_LOGIN` sentinel.
  - `ci/{github,azure}/adr-approval-gate.yml` requires, for every ADR changed
    in a PR that claims `Accepted`, an approving review from an approver in the
    policy, bound to the head commit. It **fails closed** when the policy names
    nobody. The GitHub half carries the payload's first `permissions:` block.
  - `govkit validate` gains the working-tree half: the policy is well-formed
    and names a real approver, and ADRs claiming `Accepted` with no approval
    record are reported. No new command.
- **Measured evidence.** `govkit evidence` reads what CI produced — the test
  report, axe results — and gives a verdict per rubric dimension. Wired up by
  `ci/{github,azure}/evidence-gate.yml`. Working and Accessibility are gated
  today; Fast becomes gated once a team sets `--fast-max-seconds`. Everything
  else reports `INCONCLUSIVE`, which is **not** a pass.
- `docs/<area>/evaluation/EVIDENCE_CONTRACT.md` — the delivery-side evidence
  vocabulary, promoted from the L5 extension that already governed the agent
  systems govkit's users build.

### Changed

- **The `adr-author` skill writes `Proposed` and stops.** The backend skill
  handed the agent the full status vocabulary, so nothing stopped it writing
  the one status it cannot earn. Both skills now name where approval authority
  lives and what proves it. All three agents in lockstep.
- **The ADR templates' Approval section requests a decision rather than
  recording one.** `## Status` and `## Approval` sat ~140 lines apart, unlinked,
  and Approval was three empty colon-terminated labels bound to no identity, no
  date and no commit. `ci/README.md` loses its *"ADR required when preflight
  flags it | No ADR validation"* gap row, which this closes.
- **The FIRST/Virtue prediction is now an advisory forecast, not a merge gate.**
  Those scores are written by the agent that did the work; the evidence contract
  makes a producer self-check advisory by definition. A threshold breach now
  WARNs. Internal contradiction and missing values still FAIL — the artifact
  must be complete and honest about itself, it just no longer carries a verdict.
  This applies to backend and UI the argument ADR-0001 accepted for data in July.
- `eval-gate` and `ui-eval-gate` are marked advisory in their headers. Their
  behavior is deliberately unchanged, so nothing breaks on `govkit upgrade`.
- `docs/backend/evaluation/EVAL_STACK.md` described a "Home-Grown Evaluation
  Framework" that enforced FIRST and Virtue scores at CI time and was "required
  on all projects". **No such framework was ever built** — the only
  implementation was a parser reading the agent's own numbers out of `plan.md`.
  Replaced with `govkit evidence` and a note recording what happened.
- The four scoring rubrics ended with "validate against actuals during review".
  Nothing implemented it. They now say what the scores are for and where the
  real gate is.
- `tests/test_ci_govkit_dependency.py` enumerated `doctor|validate|apply|init`,
  so `govkit evidence` could ship in a gate without a version pin and the suite
  stayed green. It now matches any subcommand.
- Removed two stale rows from `ci/README.md`'s "Not Enforced by CI" table; both
  checks shipped some time ago.

- **Defect lane.** A change that restores already-established behavior now
  carries one schema-backed record — `fixes/<id>/fix.yaml` — instead of the
  five-artifact feature contract. `govkit fix init <id>` scaffolds it,
  `govkit validate` checks it, and `/govkit-fix-record` walks the agent through
  eligibility before any code is written. L4+; L3 keeps no artifact model.
- `governance/schemas/fix_record.schema.json` — area-agnostic, shipped as a
  governed file to every project type.
- `ci/{github,azure}/fix-lane-gate.yml` — the only gate with the diff, and so
  the only one that can catch a source change carrying no governance at all.
  Inactive until `SOURCE_PATHS` is configured, mirroring `repo-scope-check`.

### Changed

- `govkit validate` now reports a second artifact family alongside features,
  following the extensions precedent: silent when absent, own exit code.
- `PARITY_TEST.md`'s skill inventory said 11 skills / 33 files against an actual
  12 / 36. Corrected, and a test now pins it so the stated count cannot drift.
- `ci/README.md`'s workflow matrix listed three Next.js rows twice.

## [0.18.0] — 2026-08-12

The React and Angular UI doc sets become individually fully functional —
each now carries its own styling and testing contracts instead of leaving
those decisions implicit — and the feature design-reference contract
learns about interactive prototypes, including AI-generated ones.

**Upgrading:** `govkit upgrade` on a `ui-react` or `ui-angular` install
adds two governed docs (`STYLING.md`, `TESTING.md`) and refreshes the
per-stack docs and agent rules. A `BRAND.md` you have edited is
edit-protected and keeps your content; the new "Brand Sources" section
arrives only where BRAND.md is unmodified. Existing feature `design.md`
files are yours and are never touched — the prototype wording ships in
newly scaffolded features.

### Added

- `docs/ui/architecture/react/STYLING.md` and `angular/STYLING.md` — how
  each stack implements the `BRAND.md` semantic tokens. React styles with
  Tailwind per its declared stack; Angular uses component-scoped styles
  over CSS custom properties, with no Tailwind mandate. Brand values live
  only in `BRAND.md`; the styling docs carry mechanism, never values.
- `docs/ui/architecture/react/TESTING.md` and `angular/TESTING.md` — the
  per-stack test-layer contract (API boundary, hooks/queries and stores,
  component tests, Playwright journeys, visual comparisons), matching the
  pattern nextjs and every backend stack already followed.
- **Brand Sources** section in `BRAND.md` — records the external brand
  guides or design systems a team translated into the contract, so
  completed values stay traceable. Sources remain advisory; the completed
  contract is what binds.
- Interactive prototypes in the design-reference contract: feature
  `design.md` and `design/references/` now explicitly accept an
  AI-generated HTML prototype or design-tool export alongside screenshots
  and mockups. Prototypes are advisory like every reference, and prototype
  code is never imported, copied, or extended in `src/` — behavior
  transfers only by promotion through `design.md`. The UI planning skills
  inventory prototypes accordingly.
- **doctor D020** — `design/references/` files undocumented in
  `design.md`, and documented files that no longer exist. Warnings in both
  directions; `design.md` remains advisory to `govkit validate`.

### Changed

- `govkit calibrate` for `ui-react`/`ui-angular` points its testing step
  at the new per-stack `TESTING.md` instead of the evaluation-criteria
  fallback used when no such doc existed.
- React and Angular `COMPONENT_CONVENTIONS.md` testing sections slim down
  to component-test rules plus a pointer to `TESTING.md`.

### Fixed

- React's docs contradicted each other on styling: `TECH_STACK.md`
  mandated Tailwind while `COMPONENT_CONVENTIONS.md` still showed CSS
  modules in its file layout and naming rules. Tailwind is the single
  source of truth; the CSS-module remnants are gone.
- Angular's `COMPONENT_CONVENTIONS.md` said Vitest (with `vi.mocked` and
  `vitest-axe` examples) while `TECH_STACK.md` declares Jest + Angular
  Testing Library. The conventions now match the declared stack.
- React `TECH_STACK.md`'s governance table pointed at
  `docs/ui/architecture/COMPONENT_CONVENTIONS.md` and
  `STATE_MANAGEMENT.md` without the `react/` segment — paths that do not
  exist.

## [0.17.0] — 2026-08-04

Boundary enforcement now runs in a tool that understands each backend stack,
multi-service repos are described and governed as such, and several checks
that could pass without examining anything were repaired.

**Upgrading:** `govkit upgrade` moves files in two cases. In a multi-service
repo, Codex's layer rules move from the repo root into each service; the old
root copies are left in place and reported by the new D018 rather than
deleted. Codex's managed `AGENTS.md` block also gains a content hash line.
Neither touches content you wrote.

### Added

- Boundary enforcement for every backend stack, in a tool that can read its
  source: `dependency-cruiser` (nodejs-fastify), `go-arch-lint` (go-gin),
  ArchUnit (java-spring-boot) and ArchUnitNET (dotnet-aspnet) join
  import-linter (python-fastapi). The gate is selected per stack, and each
  reference contract ships at L3. All five are executed against generated
  fixtures in CI, not merely asserted structurally.
- `architecture.services` in `.govkit/skill_context.yaml` — one entry per
  service package, with `name` and `root` — so a skill can scope its work to
  one service. Absent for single-service repos, which keeps every existing
  file valid. `SkillContext.services` exposes it as typed `ServiceRef`s.
- The backend `spec-planning` and `implementation-plan` skills ask which
  service to plan for when a repo holds several and the request names none,
  and scope every path in their output to that service's root.
- `govkit --version`, reporting the same version recorded in
  `.govkit/marker.json` and compared by `upgrade`.
- **doctor D018** — path-scoped rules left where govkit no longer writes
  them, with different advice for a govkit orphan and a file you authored.
- **doctor D019** — packages govkit almost recognised as services and did
  not list, so the omission stops being silent.

### Changed

- **Codex's path-scoped rules install once per service in a multi-service
  repo** (`src/orders/api/AGENTS.md`), instead of a single copy at the repo
  root that governed no code — Codex resolves `AGENTS.md` upward from the
  file being edited and never reached it from service code.
- **Codex's managed `AGENTS.md` block records a hash of its own content**, so
  govkit can tell your edit from its own. Replacing the block is unchanged
  and still documented in the block; what is new is that govkit now says so
  when it discards an edit made inside it.
- `architecture.source_root` is derived from the repo instead of being
  hardcoded to `src/`. `""` now means "no single source root" — layers at
  the repo root, several services, or a layout govkit cannot read — and is
  read together with `services`.
- The backend planning skills read the detected architecture rather than
  assuming hexagonal. On a Clean, layered or dbt repo, Codex and Copilot
  previously named packages that did not exist.
- Stack-agnostic backend docs no longer state stack-specific rules or name a
  boundary tool; they defer to `TECH_STACK.md`. Python code examples remain
  as labelled illustrations.
- The hexagonal layer vocabulary is consistent across the payload, and
  `REPO_STRUCTURE_README.md` documents the multi-service shape.
- `doctor` and `calibrate` discover nested installs in a monorepo instead of
  stopping at the first governed root.

### Fixed

- The shipped import-linter reference analysed **nothing**: it declared
  `root_package = "src"`, which is not a package in the prescribed src
  layout, so grimp resolved zero dependencies and every contract reported
  KEPT — including against injected violations. It also now ships from L3.
- L4+ installs ran `boundary-check`, `sonarqube`, `security-scan` and
  `commit-format` **twice** on every push, because the L3 and L4 gate files
  both defined them.
- D001 could not expand brace globs (`**/*.{py,go,ts}`), so installs
  carrying such a rule reported a permanent, unfixable error against a
  correct repo.
- D008 missed LLM dependencies: the marker list omitted `claude-agent-sdk`
  (which never pulls in `anthropic`), and the scanned manifests omitted
  `.csproj`, `go.mod` and `build.gradle`, so .NET, Go and Java projects
  false-negatived regardless of SDK.
- Team edits to the `architecture` block of `skill_context.yaml` survive the
  rewrite that every apply, upgrade, stack apply and calibrate performs.
- `calibrate` correcting the architecture style now re-scopes the installed
  rules, and re-renders the PII keyword list into rule bodies.

## [0.16.0] — 2026-07-30

### Added

- Added `ui-nextjs` as a standalone project type for Next.js 16 App Router,
  React 19, strict TypeScript, and Tailwind CSS v4. It installs separately
  from `ui-react` and `ui-angular`, rejects stack overlays, ships server-first
  API-first architecture guidance for all three agents, and includes dedicated
  GitHub Actions/Azure DevOps gates.
- Added an editable UI brand contract and per-feature `design.md` with an
  advisory screenshot/mockup reference workflow. UI validation now requires
  this sixth feature artifact.
- Added `govkit doctor` enforcement for forbidden database packages/imports,
  SQL/migration artifacts, and connection-string keys in `ui-nextjs`
  projects. Direct database access and UI-owned business logic cannot be
  authorized by ADR.

### Changed

- The dotnet-aspnet stack overlay (v0.11.0) recommends **Reqnroll** for BDD
  in place of the discontinued SpecFlow: TESTING.md and TECH_STACK.md name
  Reqnroll, and the overlay's `testing.bdd` default assumption and
  `skill_context.bdd_test` are now `reqnroll` (still `review_required` —
  the checklist asks teams on legacy SpecFlow to confirm). Doctor's D009
  framework check already recognizes both.

## [0.15.0] — 2026-07-24

### Added

- Data installs ship an eval-criteria schema
  (`governance/data/schemas/eval_criteria.schema.json`): integer `version`,
  `mode: deterministic | none` (no `llm`), and criteria of
  `id`/`description`/`measurement`/`threshold`/`severity` where thresholds
  are query predicates — deliberately not the backend evaluator-tool shape.
  The data starter conforms, all 3 agents install the schema at data L4, and
  local `govkit validate` on a data repo goes from WARN to real instance
  validation.
- The dbt CI gate (`dbt-gate`, github + azure) now statically blocks a PR
  when a model under `models/marts/` lacks an enforced model contract
  (`contract: {enforced: true}`) or appears in no `exposures:` entry. On
  dbt-core < 1.5 the contract check downgrades to a warning with an upgrade
  pointer. `dbt-project-evaluator` layer-boundary enforcement is documented
  as an opt-in, and the python-dbt overlay docs (v0.11.0) document model
  contracts, `deprecation_date`, and model versions as the mart
  change-control mechanism.
- Stack overlays can ship agent rules (`rules:` in `overlay.yaml`),
  replacing the type defaults for the entries they name.
  `databricks-lakehouse` (v0.11.0) ships medallion-worded bronze/silver/gold
  layer rules for all three agents — byte-identical bodies, `**/bronze/**`
  style globs still templated via `layers.*` — while `python-dbt` keeps the
  dbt rules. `govkit stack apply` now also refreshes the agent rule files
  and runs the full post-install finalize, so swapped rules are re-templated
  (previously stack apply never re-templated rules).
- The architecture-preflight skill gains a `3.7 Data Impact` block —
  Pipeline / Contract / PII / Lineage Impact sections a data report adds
  (backend/UI reports skip them) — and spec-planning gains a `Data projects`
  note covering the data NFR categories and deterministic eval-criteria
  shape. Both blocks are byte-identical across the three agents and the
  data starter's worked preflight example mirrors the skill's report
  sections by construction.

### Changed

- `govkit validate` now skips any `features/` directory whose name matches
  the starter grammar (`starter_*`), matching `upgrade`'s behavior. The
  definition of "starter feature" has a single owner (`cli/features.py`);
  previously validate excluded only a hard-coded list of known starters, so
  a starter shipped by a newer govkit could be mis-validated as a user
  feature.
- Internal: validate's check outcomes are an explicit `CheckStatus`
  (PASS/FAIL/WARN) instead of `bool | None` with `None` meaning warn, and
  the skip-on-failure file read has a single owner (`fs.read_text_or_none`)
  instead of 21 inline try/excepts. CLI output is unchanged.
- The planning skills (`adr-author`, `spec-planning`, `architecture-preflight`,
  `implementation-plan`) now resolve the docs tree from the install instead of
  hardcoding `docs/backend/`. Skill sources reference
  `docs/{{docs_area}}/...`, and the token is expanded at install time —
  mirroring rule-glob templating — from a new `docs_area` fact in
  `.govkit/skill_context.yaml` derived from the marker's `options.type`
  (api/cli → backend, ui-* → ui, data → data). A data install's skills now
  cite `docs/data/architecture/`; backend and UI installs are unchanged. When
  the marker type is missing or unknown the token is left in place and the
  new doctor check D015 flags it (identical for all three agents).
- Team-tunable values left the rule bodies. The PII keyword list lives in
  `.govkit/skill_context.yaml` (`pii.keyword_list`, seeded with the default
  seven keywords; a team-tuned list survives the regeneration upgrades
  perform) and is rendered into installed rules at install time; the
  dbt-gate's PII regex is documented as mirroring the same seed.
  Materialization and naming defaults moved from the layer rule bodies to a
  `MODEL_LAYERING.md` citation — the doc is editable, the rules are not.
- Data features no longer require a `plan.md` `evaluation_prediction` block
  (ADR-0001, shipped under `docs/data/architecture/ADR/`): the FIRST/Virtue
  rubrics score application code, and the data starter's copy had drifted
  into an uncalibrated vocabulary. `govkit validate` skips the prediction
  check when the marker records `type: data`; backend and UI are unchanged.
  The data starter's plan drops the forked block.

### Fixed

- Edit-protection for governed and shared docs is now content-based. The
  `govkit:editable` header records a SHA-256 hash of the installed doc body,
  and a doc counts as user-edited iff its body no longer matches — so team
  edits survive consecutive upgrades (previously the `applied_at` re-stamp
  made protection forget edits after one upgrade) and fresh clones no longer
  trigger mass false refusals (mtime is no longer an ownership signal for
  hashed docs). Docs installed before the hash field keep the old
  mtime-vs-`applied_at` comparison until their next overwrite records a hash;
  refusing such a doc now prints a note about that protection window. Two
  edits are invisible to the hash by design: line-ending-only changes and
  changes confined to the header itself (e.g. tweaking `see:`). Legacy
  agent-file reconciliation (managed instruction blocks) still uses mtime.
- Pre-namespace retirement no longer uses timestamps as proof of ownership.
  A legacy rule file is deleted only when identical to the bundled source; a
  legacy skill directory only when its whole tree matches (same paths, same
  content, no extra files). Previously a team-authored file or directory
  merely predating the marker's `applied_at` could be deleted. Unverifiable
  leftovers are kept, with a note pointing at the possible duplicate.
- `is_user_edited` no longer raises `TypeError` on the mtime fallback path
  when the marker's `applied_at` is timezone-naive; unknown history now means
  no protection triggered, matching the legacy-instruction reconciliation.
- `govkit validate` now actually checks data NFR coverage, closing the gap
  against what `l4-data.md` promises. The Gherkin tag check knows the data
  categories (`freshness`, `quality`, `pii`, `lineage`, `cost`), normalizes
  `## @nfr-<category>` headings to the same category as plain `## <Category>`
  headings, and recognizes table-style sections (the data NFR format) — a
  section now counts as populated on a non-TBD table data row, not just a
  `- ` bullet. Header-and-delimiter-only tables are scaffolding and demand no
  tag. The data starter gains the two tagged scenarios (`@nfr-observability`,
  `@nfr-compliance`) it was missing under its own contract.
- `govkit validate` no longer misreads the installed `starter_data` directory
  as a user feature (it was missing from the starter skip-list, so data repos
  always saw a spurious failure); a guard test now asserts the skip-list
  covers every bundled starter. `govkit init` derives its prompt default from
  the marker's recorded `options.type` — a data repo defaults to the data
  starter, a cli repo to the cli starter — instead of always suggesting
  backend. An explicit `--starter` still wins.
- `govkit validate` now really validates `eval_criteria.yaml` against the
  installed schema. Previously it ran `check-jsonschema --check-metaschema`
  on the instance file — validating the YAML *as a schema*, which proved
  nothing for any project type. The check now resolves
  `governance/*/schemas/eval_criteria.schema.json` from the install and runs
  `check-jsonschema --schemafile <schema> <instance>`; a non-conforming file
  is a FAIL with the validator's message. When no schema is installed for the
  project type (data, today) the check WARNs visibly instead of passing.
  Schema resolution follows the marker's recorded `options.type` (api/cli →
  backend, ui-* → ui, data → data), so a stale governance tree left by a
  previous `apply --type` is never validated against; without a marker to
  choose by, multiple installed schemas WARN as ambiguous rather than
  silently picking one.

## [0.14.0] — 2026-07-22

### Added

- Added a first-class `implementation_profiles` mechanism for extensions. An
  extension can now ship advisory **default product bindings** — a profile that
  maps a neutral contract set to concrete products a team may customize —
  separate from its provider-neutral `contract_sets`. The generic
  extension-manifest schema documents the key (`id`, `path`, `profiles_for`,
  `authority`, `product_selection_requires_adr`, and a reserved `gate`), and
  profiles are validated for path safety while remaining exempt from the
  contract-neutrality overlap heuristic (a profile is meant to name products).
  Two profiles ship on top of it: `AGENT_RUNTIME_STACK.md`
  (`skill-oriented-agent-architecture`) mapping the SOAA runtime
  responsibilities to default bindings, and `GATEWAY_STACK.md`
  (`llm-application`) mapping the model-gateway/observability/guardrail ports.
  Both are advisory, require an ADR to deviate, and wire no blocking CI gate.
- Added the bundled `skill-oriented-agent-architecture` extension. It translates
  approved SOAA v0.2 decisions into five progressively loaded contract sets for
  core semantics, selection and authority, context and resilience, assurance,
  and lifecycle interoperability. The package is provider-neutral, owns agent
  architecture outside the core baseline, and includes focused validation and
  installation tests.
- Added the bundled, provider-neutral `llm-application` extension with
  progressively loaded contracts for model gateway access, model evaluation,
  model observability, and model guardrails. Coding-agent rules and Level 5
  preflight/plan templates now load those contracts while concrete gateway,
  telemetry, evaluator, guardrail, and orchestration products remain optional
  implementation profiles selected in `TECH_STACK.md` or an ADR.

### Removed

- Removed the deprecated `agentic-skills` extension. It was the predecessor to
  `skill-oriented-agent-architecture`, which supersedes it; the two were never
  meant to be installed together. The generic extension-manifest JSON schema it
  hosted was a shared framework asset used by every extension's tests and has
  moved to `governance/schemas/extension-manifest.schema.json` (alongside the
  agent-manifest, marker, and stack-overlay schemas). The agentic-only smoke
  script `scripts/smoke-extensions.ps1` was removed with it.

### Fixed

- `govkit upgrade` no longer erases the team's calibration. It wrote the marker
  without threading the stored `stack`, `assumptions`, and `calibration`
  blocks, so every upgrade reset them to `null` / `[]` / no decisions —
  discarding each `calibration.decisions[]` entry, every `review_required:
  false` an assumption had earned, and the selected stack. The loss cascaded:
  `post_install_finalize` regenerates `.govkit/skill_context.yaml` from the
  marker, so a wiped `stack` silently blanked the stack facts the agent reads
  (`stack.id: null`). `apply`, `stack apply`, and `calibrate` already carried
  these through; `upgrade` was the lone writer that did not. `applied_at` still
  advances on upgrade — that is a re-install, and edit-protection depends on it.
- `govkit upgrade` now retires the pre-namespace rules and skills it used to
  leave behind. Moving govkit's rules under `.claude/rules/govkit/` (and
  `.github/instructions/govkit/`) and prefixing its skills `govkit-` changed
  where those files install, but upgrade wrote the new paths without removing
  the copies govkit itself had written at the old ones — so an agent that
  auto-loads its rules directory recursively ingested both, duplicating
  governance and contradicting it wherever the two versions had drifted.
  Upgrade now removes a superseded rule or skill when it is provably govkit's
  own (byte-identical to what govkit installs today, or untouched since the
  last apply); a file the team wrote or edited at the old path is kept, and
  govkit's namespaced copy installs alongside it — which is the point of the
  namespace. The cleanup runs only while the marker predates the move, and a
  delete it cannot perform warns instead of aborting the upgrade.
- `govkit upgrade` no longer crashes when the marker's `applied_at` is
  timezone-naive, or when a superseded file cannot be deleted. The first
  raised `TypeError` comparing a naive timestamp against a timezone-aware
  mtime; both are now treated as unknown history, which never authorizes a
  delete.

### Changed

- Removed the duplicate core `AGENT_ARCHITECTURE.md`,
  `LLM_GATEWAY_CONTRACT.md`, `EVALUATION_LLM_CONTRACT.md`,
  `OBSERVABILITY_LLM_CONTRACT.md`, and `GUARDRAILS_CONTRACT.md` files. Their
  maintained guidance now lives in `skill-oriented-agent-architecture` or
  `llm-application`; core apply/upgrade no longer needs maturity-level filename
  exclusion logic for those documents.
- **govkit's layer rules now install under a `govkit/` subdirectory**, so a team's
  own same-named rule survives. claude-code rules move to `.claude/rules/govkit/`
  and copilot's to `.github/instructions/govkit/` — a team that keeps their own
  `.claude/rules/api.md` (or `api.instructions.md`) is no longer clobbered by
  govkit's `api` rule; both coexist and load. Skill namespacing is not included
  here (it would change how govkit skills are invoked, e.g. `/spec-planning`), and
  codex's nested per-layer `AGENTS.md` files are unchanged for now.
- **govkit's skills are now prefixed `govkit-`**, so a team's own skill that shares
  a bare name with one of govkit's is no longer overwritten. This renames both the
  installed skill directory and its invocation name — e.g. `/spec-planning` becomes
  `/govkit-spec-planning` (and `$spec-planning` for codex). Governance content and
  skill descriptions are updated to the prefixed names. A team's own
  `.claude/skills/spec-planning/` now coexists with govkit's `govkit-spec-planning`.
- **Codex's nested per-layer `AGENTS.md` files are now installed as managed
  blocks too.** They must live in real source directories (`api/`, `services/`,
  …) for codex's path-scoping, so they can't move to a namespace — instead
  govkit fences its per-layer guidance in the same `BEGIN/END GOVKIT GOVERNANCE`
  block used for the root `AGENTS.md`, preserving a team's own content in those
  files.
- **govkit no longer overwrites your `CLAUDE.md` or `.github/copilot-instructions.md`.**
  Both agents natively auto-load a separate instructions directory, so govkit's
  governance now installs there — `.claude/rules/govkit/governance.md` for
  claude-code (plus a `src/**`-scoped `governance-src.md` for UI types) and
  `.github/instructions/govkit/governance.instructions.md` (`applyTo: "**"`) for
  copilot — and govkit writes no top-level instruction file at all. A team that
  wrote its own `CLAUDE.md` keeps it untouched while govkit's governance still
  loads every session. On `upgrade`, an existing install's old govkit-authored
  instruction file is retired automatically when it is govkit's own — either
  byte-identical to the current governance or untouched since the last apply
  (so older-version files clean up too); if you edited it, it is kept and
  governance install is skipped (with a warning) so you never get duplicate
  governance. Codex (`AGENTS.md`, which has no native rules directory) is
  unchanged for now.
- `govkit doctor`'s rule-glob check (D001) now scans the rules directory
  recursively, so rules in subdirectories — including govkit's own
  `.claude/rules/govkit/` — are validated instead of silently skipped.
- **Codex `AGENTS.md` is no longer overwritten wholesale.** Codex has no
  auto-loaded rules directory, so its governance must share `AGENTS.md` with the
  team — govkit now installs it as a managed block fenced by
  `<!-- BEGIN GOVKIT GOVERNANCE -->` / `<!-- END GOVKIT GOVERNANCE -->`, and
  preserves whatever the team wrote outside it. On `upgrade`, an existing
  pre-block govkit `AGENTS.md` is replaced by the block when it is provably
  govkit's own (byte-identical or untouched since `applied_at`); a team's file
  keeps its content with the block appended below. Nested per-layer `AGENTS.md`
  files are unchanged for now.

### Changed — internal

- Version comparison now treats absent components as zero, so `0.14` and
  `0.14.0` compare equal. Comparing the parsed tuples directly made
  `(0, 14) < (0, 14, 0)`, which sorted a version before the release it names —
  enough to put a marker on the wrong side of the gates that gate on `0.7.0`
  and `0.14.0`. Markers are not schema-validated, so abbreviated versions are
  reachable by hand-editing.
- `write_managed_agent_block` and `install_agent_file` were each defined twice,
  byte-identically, in `cli/install_common.py`; the redundant copy is removed.
  Python kept the second definition and the two matched, so there was no
  behavior change.
- The two stack marker records (the `stack.id` assumption and the `stack`
  metadata block) are now built only by `stack_select.build_stack_assumption`
  / `build_stack_meta`; `govkit stack apply` consumes them instead of
  inlining copies, so the two write paths cannot drift apart. See
  `plans/STACK_RECORD_DEDUP_PLAN.md`.
- The three one-time migration warnings in `cli/marker.py` (version, shape,
  directory) now share a single `_OneTimeWarning` value object instead of
  three copies of the flag/env-check/reset machinery. Messages, suppression
  env vars, and test reset helpers are unchanged. See
  `plans/MARKER_WARNING_CONSOLIDATION_PLAN.md`.
- Stack overlays are now the single owner of per-stack facts: `overlay.yaml`
  gains a required `supported_types` list (schema-enforced), doctor D005
  reads the expected language from the overlay's `skill_context.language`,
  and type-gating in stack selection reads `supported_types`. Deletes the
  parallel `_STACK_PRIMARY_LANGUAGE` and `_STACK_SUPPORTED_TYPES` code
  tables — adding a stack is now purely additive. Guard tests keep every
  bundled overlay declaring both facts. No user-facing behavior change and
  no overlay version bumps. See `plans/STACK_METADATA_UNIFICATION_PLAN.md`.
- Per-agent on-disk layout facts (instruction file, rules dir, rules glob,
  frontmatter glob key/shape) now have a single owner: `cli/agent_layout.py`.
  Replaces four private copies in `calibrate`, `setup_review`, `doctor`, and
  `rule_templating`. No user-facing behavior change; a bundle-parity test
  keeps the table and `agents/` in sync. See
  `plans/AGENT_LAYOUT_REFACTOR_PLAN.md`.

---

## [0.13.0] — 2026-06-07

### Added — Databricks and conservative data stack support

- Added a `databricks-lakehouse` data stack overlay for Databricks-native repos
  using Unity Catalog, Delta tables, Asset Bundles, Jobs, Lakeflow Pipelines,
  PySpark, SQL, and notebooks.
- Data installs now include a conservative `data-common-gate.yml` for GitHub
  or Azure. The gate runs static governance checks only and leaves warehouse,
  workspace, source freshness, and pipeline execution to opt-in stack gates.
- `python-dbt` data installs now include a conservative `dbt-gate.yml` for
  GitHub or Azure. The gate runs dbt dependency, parse, compile, SQLFluff, and
  static model YAML checks while keeping warehouse-backed execution opt-in.
- `databricks-lakehouse` data installs now include a conservative
  `databricks-gate.yml` for GitHub or Azure. The gate runs static Databricks
  configuration checks and optional bundle validation only when CLI auth is
  configured; workspace-backed execution remains opt-in.
- Added Databricks-native demo fixtures and documented mixed-signal precedence:
  when `dbt_project.yml` and Databricks bundle config are both present, GovKit
  treats the repo as `python-dbt` by default unless `--stack
  databricks-lakehouse` is passed explicitly.

### Changed — data stack selection and documentation

- Data CI behavior is now explicit in all production agent manifests: `--type
  data` installs the common repo-scope governance gate for GitHub or Azure at
  L3/L4 instead of inheriting it accidentally from the base CI block.
- `govkit upgrade` now validates marker options against the current manifest
  before resolving variants, so malformed markers fail fast instead of silently
  omitting governed CI gates.
- Manifest resolution now supports optional `by_stack` entries nested under
  `by_type`, enabling stack-aware data CI gates while preserving common CI for
  unmapped future stacks.
- README data-stack guidance now describes the conservative CI model: common
  governance is installed by default, while stack-specific execution gates
  remain opt-in until configured.
- README and Databricks stack guidance now document how GovKit and Databricks
  agent skills work together: GovKit remains authoritative for repo delivery
  governance, while `databricks aitools install` provides optional
  platform-specific assistant guidance.
- Databricks Asset Bundle repos with `databricks.yml` / `databricks.yaml` now
  auto-detect the `databricks-lakehouse` stack instead of falling back to the
  `python-dbt` data default.

### Fixed — data stack boundary and discoverability

- `govkit apply --type data --level 5` now fails fast with a clear message. Data
  projects support L3/L4 only; L5 remains the GenAI Operations tier for LLM
  application delivery.
- `govkit init --starter data --level 5` is also rejected instead of silently
  scaffolding the L4 data starter under an L5 request.
- `python-dbt` is now advertised in every production agent manifest's stack
  choices, so `govkit list` reflects the actual data default stack.
- `apply --stack` help and README stack-default wording now describe type-aware
  defaults (`python-fastapi` for `api` / `cli`, `python-dbt` for `data`).
- L4 data installs for Claude Code, Codex, and Copilot now include the
  `architecture-preflight`, `spec-planning`, and `implementation-plan` skills
  referenced by the generated data instructions.

### Maintenance

- Bumped the pinned `actions/checkout` workflow action used by CI and publish
  workflows.

---

## [0.12.0] — 2026-06-05

### Added — extension packs ship with the wheel + `govkit extension` command

Extension packs were repo-reference only and never distributed via PyPI. They now ship inside the wheel (`cli/extension_packs/`, force-included from `extensions/`), installable via a new command:

- `govkit extension list` — enumerate bundled packs (id, name, supported levels/types).
- `govkit extension add <id> --target <path> [--force]` — copy a pack into the target's `extensions/<id>/`, validate it in place, and **warn-and-proceed** on a level/type mismatch against the `.govkit` marker or a missing `relates_to.extends` core contract. `--force` overwrites an existing folder.

This makes `supported_levels` / `supported_project_types` non-inert — `extension add` now surfaces them as install-time warnings.

### Added — `vision-inference` extension pack

Governs applications that **consume** pretrained or hosted vision models (rather than train them), layered on `--type api` / `--type cli`. Two contract sets: discriminative (model-as-adapter, version pinning + drift, black-box acceptance eval, biometric data handling, PII-safe prediction logging) and generative/VLM (multimodal input, reusing the L5 GenAI-Ops contracts via `relates_to.extends`).

### Verification

- New `tests/test_cmd_extension.py` (list, add, overwrite guard, compat warnings) and `tests/test_vision_inference.py`. Full suite green on 3.11 + 3.12; wheel build confirmed to bundle `cli/extension_packs/` for both packs.

---

## [0.11.1] — 2026-06-05

### Fixed — `govkit calibrate` leaked internal PR references

The skill-context calibration step (step 9) printed internal roadmap language — `"generated at end of calibrate (PR 5+)"` and `"PR 6a wires the consumers"` — into the interactive prompt and the generated `GOVKIT_CALIBRATION_CHECKLIST.md`. Reworded to user-facing text, with a regression test asserting no calibration step exposes a `PR <n>` reference.

### Changed — README rewritten story-first

The README was reorganized so the install/customize path leads and reference material follows, addressing feedback that the getting-started flow was buried.

- New 4-step **Get started** checklist (install → apply → `govkit calibrate` → commit) with `govkit calibrate` as the canonical customize step.
- Agent/type/level/ci/stack options collapsed into one table; the full command matrix moved into a `<details>` block.
- Feature lifecycle written once (Claude Code) with a single agent-equivalents table instead of per-step 3-agent tables.
- New **Commands** table documenting all 8 subcommands; **Extensions** restructured ("how to add" before "authoring").
- Corrected stale content: `govkit doctor` and `govkit calibrate` are documented as shipped (not "future"); `doctor` positioned as a code/CI fit-check.

### Verification

- pytest green on 3.11 + 3.12 (new `test_no_internal_pr_references_in_user_facing_text`); wheel-smoke green.

---

## [0.11.0] — 2026-05-28

### Added — `--type data` parity for codex + copilot

`govkit apply --type data` (dbt/data projects) was claude-code-only. Codex and copilot now ship the same dbt data shape, bringing all three production agents to parity.

- Each agent's manifest gains `data` in `options.type.choices` and a `variants.type.data` block (L3 baseline + L4 spec-driven add-on; data has no L5 GenAI-ops tier).
- **Codex** installs `agents-md/data.md` + `agents-md/l4-data.md` (nested-`AGENTS.md` voice) and `rules/data/{staging,intermediate,marts,data-quality,pii}.md`. The dbt layers map to nested `models/<layer>/AGENTS.md`; the cross-cutting quality/PII rules land in `.agents/rules/`.
- **Copilot** installs `copilot-instructions/data.md` + `copilot-instructions/l4-data.md` and `instructions/data/*.instructions.md` with `applyTo` frontmatter (`**/models/staging/**`, etc.).
- The dbt-layer rule **bodies are identical to claude-code's** — codex strips the glob frontmatter (it scopes by nested placement); copilot uses `applyTo`. The governed `docs/data/architecture/` contracts and the `python-dbt` stack overlay are agent-agnostic and were already shared, so no new governed content was needed.

### Fixed — real `apply --type data` now selects `python-dbt`

0.10.1 fixed the `--detect` dry-run, but the **real install path still picked `python-fastapi`**: `resolve_options` silently fills `options["stack"]` from the manifest's `stack` default (`python-fastapi`, no prompt), and the stack-choice fallback consulted that value, shadowing the per-type default (`data → python-dbt`). Stack selection is now decoupled from `options["stack"]` — it reads the raw `--stack` flag (or falls through to the per-type default), so the installed marker and overlay match the requested shape. Covered by a real-`cmd_apply` regression test.

### Changed — `cli/govkit.py` decomposed (internal; no CLI behavior change)

The 1797-line `cli/govkit.py` was split into a focused module set with a strict inward dependency graph (commands → domain → kernel) and no import cycles. `govkit.py` is now ~68 lines: argparse wiring + a registrar table that dispatches via `set_defaults(func=...)`.

- New kernel modules: `cli/paths.py`, `cli/version.py`, `cli/marker.py`, `cli/fs.py`, `cli/manifest.py`, `cli/install_common.py`.
- New command modules: `cli/cmd_apply.py`, `cli/cmd_upgrade.py`, `cli/cmd_init.py`, `cli/cmd_stack.py`, `cli/cmd_list.py`, `cli/cmd_validate.py` — each owns its argparse surface via a `register(subparsers)` function. Adding a command is now a new module + one line in `_REGISTRARS` (OCP).
- **Internal import surface moved.** Code that imported helpers from `cli.govkit` (e.g. `from cli.govkit import read_govkit_marker`) must import from the owning module (`cli.marker`, `cli.fs`, `cli.manifest`, `cli.cmd_*`). The public surface — the `govkit` CLI — is unchanged. `cli.*` is not a documented API; this is flagged as the reason for the minor bump.

### Verification

- 822 pytest tests pass + 1 expected skip. New: `test_data_type_parity_across_agents` (3, parametrized over the agents), `TestApplyTypeDataStackDefault`, `tests/test_main_dispatch.py` (registry dispatch), `tests/test_stack_select.py`.
- `smoke.ps1` agent×level matrix green (L4/L5 validate-fails are by design); data-apply smoke verified for codex + copilot (correct `python-dbt` stack, files land, governed docs install).

---

## [0.10.1] — 2026-05-27

### Fixed — `--type data` stack selection

Patch release fixing two stack-selection bugs and one missing data artifact, all found while preparing a dbt demo against v0.10.0.

- **`--type data` no longer adopts an incompatible inferred stack.** When a repo had an ambient framework signal from a *different* shape — e.g. `fastapi` mentioned in `pyproject.toml` of a dbt project — `govkit apply --type data` would select the `python-fastapi` stack (high-confidence framework inference) and install its `docs/backend/architecture/` overlay docs, contradicting the requested data shape. `_resolve_stack_choice` now checks a new `_STACK_SUPPORTED_TYPES` map and rejects an inferred stack that doesn't support the requested `--type`. Precedence is now: explicit `--stack` flag → type-compatible high-confidence inference → per-type default. The user's explicit `--type` intent outranks an incidental framework signal. The same guard protects the inverse case (an ambient `dbt_project.yml` no longer hijacks a `--type api` install).
- **`govkit apply --detect` now reports the stack real apply would pick.** The dry-run path had its own inlined copy of the stack-resolution logic with the same bug. It now delegates to `_resolve_stack_choice`, so the proposed config can't drift from actual apply behavior.
- **Data installs now ship `docs/data/architecture/ADR/TEMPLATE.md`.** `l4-data.md` advertises `/adr-author` and the shared `adr-author` skill references `ADR/TEMPLATE.md`, but no ADR template was installed for data projects — the skill pointed at a missing file. Added a data-adapted ADR template (layer-boundary, data-contract, and PII/compliance impact sections instead of the backend HTTP-route framing). It ships via the existing `docs/data/architecture/` folder copy — no manifest change.

### Verification

- 805 pytest tests pass + 1 expected skip (was 798). New tests: `TestResolveStackChoiceTypeCompatibility` (5), `TestCmdApplyDetectFlag::test_detect_flag_with_type_data_ignores_ambient_fastapi`, `TestDbtProjectFixture::test_data_adr_template_installed`.
- Built wheel confirms `cli/docs/data/architecture/ADR/TEMPLATE.md` ships.

---

## [0.10.0] — 2026-05-27

### Added — Governance Accelerator

Govkit shifts from "template installer" to **calibrated governance accelerator**. Every install now (1) declares what it assumes about the repo, (2) provides a `doctor` for CI-time fit validation, and (3) provides a `calibrate` for guided team review. The goal: an install never silently contradicts the repo it landed in.

Three new commands ship in this release:

```bash
govkit stack list                      # enumerate bundled stack overlays
govkit apply --stack dotnet-aspnet     # first-class stack selection (with auto-detection)
govkit apply --detect                  # dry-run inference, print proposed config, exit 0
govkit stack apply <id> --target .     # swap stacks on an existing install (edit-protected)
govkit doctor [--target .]             # read-only fit validator with 12 checks
govkit calibrate [--target .] [--non-interactive] [--only <step>]
                                       # guided 9-step team review of installed governance
```

### Why the change

Pre-0.10 govkit installed a Python/FastAPI/hexagonal baseline regardless of the target repo, with no way to detect or warn about mismatches. A .NET repo that ran `govkit apply` got rule globs pointing at `**/adapters/**` (no matches), Python pytest examples in TESTING.md, and L5 LLM tooling sections in TECH_STACK.md it would never use. The agent then followed that contradictory guidance.

0.10 keeps the small, opinionated baseline but adds explicit assumptions, repo-fit detection, and an edit-protection contract so teams can adapt the installed governance without losing their changes on the next `upgrade`.

### `.govkit/` directory migration

The `.govkit` marker file becomes a `.govkit/` **directory** containing `marker.json` + (post-`apply`) `skill_context.yaml`. Legacy single-file markers are read tolerantly and migrated in place on first read; a one-time stderr warning fires (suppressible via `GOVKIT_NO_DIRECTORY_MIGRATION_WARNING=1`). No team action required.

`marker.json` schema (validated by `governance/schemas/govkit-marker.schema.json`) gains three new top-level fields:
- `stack: { id, version, display_name, applied_at }` — selected stack overlay metadata
- `assumptions: [ { id, value, source, confidence, evidence, files_affected, review_required, warning_message, calibrated_at, calibrated_against_overlay_version } ]` — every load-bearing choice with provenance
- `calibration: { completed_at, decisions: [...] }` — team's review state

### Edit-protection contract

Every governed/shared `.md` doc gets a `<!-- govkit:editable baseline: <id>@<version> -->` header on install. Subsequent `govkit upgrade` and `govkit stack apply` check the file's mtime against the marker's `applied_at` — if you've edited the doc since the last apply, it's preserved and the command exits without overwriting. Pass `--force` to override (the warning makes the destruction explicit). `cmd_upgrade` previously overwrote governed docs unconditionally; this PR closes that data-loss path.

### First-class stack overlays

The four stack overlays in `docs/stacks/` (dotnet-aspnet, java-spring-boot, nodejs-fastify, go-gin) move to `cli/stacks/` and gain a `python-fastapi` sibling so all 5 are structurally identical. Each carries an `overlay.yaml` with `id`, `version`, `display_name`, `summary`, `default_assumptions`, `docs`, `skill_context`, and `review_checklist`.

- `govkit apply --stack <id>` installs the chosen overlay on top of the baseline copy.
- `govkit stack list` enumerates bundled stacks from the installed wheel — no more `cp docs/stacks/...` against the repo checkout.
- `govkit stack apply <id> --target <path>` swaps stacks on an existing install.

### Repo-fit detection

A new `cli/detect.py` inspects the target tree for language, framework, CI, architecture, and LLM signals. Detection is target-scoped (per A10 — never walks from cwd, so monorepos don't cross-contaminate). csproj parsing uses `xml.etree.ElementTree` and checks `Project.Sdk` / `FrameworkReference.Include` rather than substring-matching package names (R3 — avoids false-positives like `Microsoft.AspNetCore.Authentication.Core` being mistaken for ASP.NET Core).

When `--stack` is omitted, `cmd_apply` runs detection and either: (a) high-confidence framework match → use the inferred stack, record assumption with `source: "detected"`; (b) otherwise → fall back to `python-fastapi`, record `source: "default", review_required: true` so the team is nudged to calibrate.

### `govkit doctor`

Read-only validator with monorepo auto-discovery (per A9). When `--target` is omitted, doctor walks for `.govkit/` directories under cwd and processes each install. 12 checks ship:

| ID | Severity | Catches |
|---|---|---|
| D000 | error | No `.govkit/marker.json` at target |
| D001 | error | Rule glob (agent-aware: claude-code `paths:`, copilot `applyTo:`, codex nested AGENTS.md skipped) resolves to 0 files |
| D003 | warning | Marker CI ≠ detected CI files |
| D004 | warning | Both GitHub Actions and Azure Pipelines present |
| D005 | warning | Stack's expected language disagrees with detection |
| D006 | warning | Installed doc baseline header older than bundled overlay version |
| D007 | warning | L5-only keywords (LiteLLM, DeepEval, NeMo, etc.) in a non-L5 install |
| D008 | info | L5 install with no LLM SDK in deps |
| D009 | warning | TESTING.md names a framework absent from dep manifests |
| D010 | warning | `review_required` assumption stale >30 days without calibration |
| D011 | error | Assumption `files_affected` lists missing paths |
| D013/D014 | error/warning | Extension manifest issues (delegates to `cli/extensions.py`) |

### `govkit calibrate`

Walks the team through a 9-step checklist (marker, TECH_STACK, BOUNDARIES, API_CONVENTIONS, TESTING, agent-instruction file, rules tree, CI gates, skill context). Two modes:

- **Interactive** (default) — prompts per step with `[y/n/s/q]` decisions
- **`--non-interactive`** — emits `GOVKIT_CALIBRATION_CHECKLIST.md` as a markdown todo file (CI-friendly)

Decisions are recorded in `marker.json.calibration.decisions[]` and per-assumption `calibrated_at` + `calibrated_against_overlay_version` fields. An assumption is resolved only when ALL linked steps confirm with no `needs-review` — one needs-review keeps it open. `--only <step>` revisits a single decision. Monorepo behavior mirrors doctor's. `calibrate` preserves the original `applied_at` (per A2) so edit-protection isn't silently weakened by every calibration pass.

### Skill context

A new `.govkit/skill_context.yaml` ships alongside `marker.json`. Skills (PR 6b/c rewrites) read a typed `SkillContext` via `load_skill_context(target)` for architecture style, source root, layer-to-folder hints, stack facts, CI, LLM flag, and discovered extensions. Written by `apply`, `upgrade`, `stack apply`, and `calibrate` — always fresh.

### Rule-glob templating

Layer-bound rule files in the source tree (e.g. `agents/claude-code/rules/backend/adapters.md`) now declare `paths_template: layers.outbound` alongside a hexagonal fallback `paths:`. At install time, `template_installed_rules(target, agent, layers)` expands the directive using `skill_context.layers.*` so the actual rule frontmatter ends up matching the team's folder layout (`**/Infrastructure/**` for clean architecture, `**/adapters/**` for hexagonal). Copilot's `applyTo:` (single string) is handled by the same helper via an `applyTo_template:` schema.

### L5 contract isolation

The 5 L5-only architecture contracts (`AGENT_ARCHITECTURE.md`, `LLM_GATEWAY_CONTRACT.md`, `GUARDRAILS_CONTRACT.md`, `OBSERVABILITY_LLM_CONTRACT.md`, `EVALUATION_LLM_CONTRACT.md`) now install only at L5. `cmd_apply` and `cmd_upgrade` pass an exclusion set to `copy_entry` at L3/L4. The L5-tagged sections of `TECH_STACK.md` (§4 Agent Frameworks, §4a LLM Gateway, §10a LLM Evaluation, §11 LLM Observability subsection, §11a Runtime Guardrails) were stripped from all 5 stack overlays — the same content already lived in `AGENT_ARCHITECTURE.md`. Doctor's D007 is silent on fresh L4 installs as a result.

### Skill body audit

The four claude-code backend skills (`architecture-preflight`, `spec-planning`, `implementation-plan`, `adr-author`) no longer name architecture-style folders (`ports/`, `adapters/`, `Controllers/`, `Application/`) or stack-specific libraries (`pytest`, `pydantic`, `FastAPI`) inline. They cite `docs/backend/architecture/BOUNDARIES.md` and `.govkit/skill_context.yaml` instead — the same skill text now works whether the team's repo is hexagonal, clean, or layered.

The architecture-preflight skill's §2.6 Extension Discovery block (per R4) is preserved intact; the `agent_guidance.architecture_preflight` contract on extension manifests continues to work.

### `--type data` (dbt-layered, claude-code)

A first cut of `--type data` ships for the claude-code agent so data teams can adopt the same calibrated-installer flow as backend teams. The shape mirrors `--type api`: opinionated baseline + stack overlay + worked starter feature, all editable with assumptions surfaced for team review.

- **New `--type data` choice** on `govkit apply` (claude-code only for now; copilot/codex variants land later).
- **New `python-dbt` stack overlay** (`cli/stacks/python-dbt/`) — 6 docs (TECH_STACK, QUERY_CONVENTIONS, TESTING, MODEL_LAYERING, PII_HANDLING, LINEAGE_OBSERVABILITY) covering dbt-core + a warehouse adapter (Snowflake / BigQuery / Redshift / Postgres), SQLfluff, dbt schema tests, optional `dbt-expectations` for L4.
- **New `docs/data/architecture/` baseline contracts** — 8 governed contracts (ARCH_CONTRACT, BOUNDARIES, DESIGN_PRINCIPLES, PIPELINE_CONTRACT, DATA_QUALITY_CONTRACT, LINEAGE_CONTRACT, PII_HANDLING_CONTRACT, ENVIRONMENTS) — the data-shape equivalent of the backend contracts.
- **New `.claude/rules/data/`** — 5 rules (`staging`, `intermediate`, `marts`, `data-quality`, `pii`); the layering rules use `paths_template: layers.{inbound,domain,outbound}` so they expand to whichever layer vocabulary the team uses (staging/intermediate/marts by default; medallion teams edit `skill_context.yaml`).
- **New `cli/detect.py` signals** — `dbt` framework (via `dbt_project.yml`) and `dbt-shape` architecture (via `models/{staging,intermediate,marts}/`). Detection promotes `python-dbt` to the inferred stack when `dbt_project.yml` is present.
- **New `dbt-layered` architecture style** in `cli/skill_context.py` — `inbound = models/staging/`, `domain = models/intermediate/`, `outbound = models/marts/`. Calibrate steps 3 (boundaries), 4 (now `QUERY_CONVENTIONS` instead of `API_CONVENTIONS` for data installs), and 5 (testing) speak data-team language.
- **New `features/starter_data/`** — a worked `customer_dim_freshness` L4 feature (acceptance.feature with `@nfr-freshness / @nfr-quality / @nfr-pii / @nfr-lineage / @nfr-reliability / @nfr-cost` scenarios, nfrs.md, eval_criteria.yaml, plan.md, architecture_preflight.md). `govkit init <feature> --starter data` scaffolds it.
- **New `tests/fixtures/dbt-project/`** — minimal dbt fixture (`dbt_project.yml` + `models/{staging,intermediate,marts}/` + `.github/workflows/`) backing 6 new tests in `tests/test_fixtures.py::TestDbtProjectFixture` that lock down detection, stack inference, rule-glob templating, and contract installation.

CI gates for `--type data` are intentionally left empty in `agents/claude-code/manifest.json::ci.<platform>.by_type.data` for this release — gate selection is the kind of thing teams want to shape themselves, and shipping a default would foreclose that conversation. Future releases will add opinionated dbt CI gates (source freshness checks, dbt test, SQLfluff) once we have feedback from real teams.

### Added
- **New CLI commands**: `govkit doctor`, `govkit calibrate`, `govkit stack list`, `govkit stack apply <id>`.
- **New `--stack <id>`, `--detect`, and `--force` flags** on `govkit apply`.
- **New `--force` flag** on `govkit upgrade` for explicit override of edit-protection (the existing `--force` on upgrade keeps its "re-apply at current version" meaning; both behaviors now ride the same flag).
- **`cli/detect.py`** — `RepoProfile`, `build_profile(target)`, `infer_stack(profile)`, language/framework/CI/architecture/LLM signal detectors.
- **`cli/doctor.py`** — `ValidationFinding`, `run_doctor`, `cmd_doctor`, `discover_install_targets`, and 9 registered checks (D001, D003–D011, D013/D014).
- **`cli/calibrate.py`** — `CalibrationStep`, `CalibrationDecision`, `build_checklist`, `cmd_calibrate`, `render_checklist_markdown`.
- **`cli/skill_context.py`** — `SkillContext`, `build_skill_context`, `write_skill_context`, `load_skill_context`.
- **`cli/overlay.py`** — `Overlay`, `STACKS_DIR`, `load_overlay`, `list_overlays`, `apply_overlay`.
- **`cli/headers.py`** — `format_editable_header`, `parse_editable_header`, `has_editable_header`, `prepend_header_to_file`.
- **`cli/setup_review.py`** — `write_setup_review`, `print_review_checklist` (agent-aware paths for claude-code / copilot / codex).
- **`cli/rule_templating.py`** — `expand_rule_template`, `template_installed_rules` (handles claude-code `paths_template:` and copilot `applyTo_template:`).
- **`governance/schemas/govkit-marker.schema.json`** — JSON Schema for `marker.json`, exercised by `tests/test_schemas.py`.
- **`cli/stacks/<id>/overlay.yaml`** for all 6 stacks (the 5 backend stacks + `python-dbt`) — `id`, `version`, `display_name`, `summary`, `default_assumptions`, `docs`, `skill_context`, `review_checklist`.
- **`--type data`** end-to-end (claude-code only): `python-dbt` stack overlay, `docs/data/architecture/` baseline contracts, `.claude/rules/data/` (staging/intermediate/marts/data-quality/pii), `dbt` framework + `dbt-shape` architecture detection, `dbt-layered` skill_context style, `features/starter_data/` worked example, data-aware calibrate steps. See narrative section above.
- **Five fixture repos** under `tests/fixtures/` — `dotnet-aspnet-azure/`, `python-fastapi-github/`, `empty/`, `monorepo/` (apps/api + apps/web), `dbt-project/` (dbt_project.yml + models/{staging,intermediate,marts}/) for end-to-end coverage.
- **Built-wheel smoke test** (per A12) — new `wheel-smoke` CI job: `python -m build`, `pip install dist/*.whl` into a clean venv, `govkit stack list` confirms all 5 stacks resolve, then a fresh `apply --stack dotnet-aspnet` exercises the full install path. Catches packaging regressions that editable installs can't.
- **Tests** — 326 new tests (440 → 766). New modules: `test_doctor.py` (50), `test_calibrate.py` (20), `test_skill_context.py` (17), `test_detect.py` (42), `test_overlay.py` (13), `test_rule_templating.py` (15), `test_setup_review.py` (13), `test_headers.py` (20), `test_fixtures.py` (33). Existing test modules also grew with PR-specific additions.

### Changed
- **`.govkit` marker** — now a directory (`.govkit/marker.json` + `.govkit/skill_context.yaml`). Legacy single-file markers auto-migrated on first read.
- **`copy_entry`** — extended with `applied_at`, `force`, `header_baseline`, `header_see`, `exclude_basenames`. Default values preserve pre-0.10 behavior for agent files; governed/shared paths pass the new args.
- **`write_govkit_marker`** — accepts optional `stack`, `assumptions`, `calibration`, `applied_at` kwargs; the marker always emits all four slots so the schema validates.
- **`resolve_options`** — options declared without a `prompt:` key are silently defaulted (so `--stack` doesn't interrupt users who want the default).
- **Agent manifests** for all three agents (claude-code, copilot, codex) — added `stack` option.
- **`agent-manifest.schema.json`** — `options.propertyNames` enum extended to include `"stack"`; the `prompt:` key on individual option specs is now optional.
- **`docs/stacks/<id>/` → `cli/stacks/<id>/`** — stack overlays moved under the `cli` package; the wheel ships them automatically.
- **Stack TECH_STACK.md files** — L5-only sections (§4, §4a, §10a, §11 LLM, §11a) stripped from all 5 overlays.
- **L5-only architecture contracts** — `AGENT_ARCHITECTURE.md`, `LLM_GATEWAY_CONTRACT.md`, `GUARDRAILS_CONTRACT.md`, `OBSERVABILITY_LLM_CONTRACT.md`, `EVALUATION_LLM_CONTRACT.md` excluded from L3/L4 installs via `copy_entry(exclude_basenames=...)`.
- **claude-code rules** — `api.md`, `ports.md`, `services.md`, `adapters.md` use `paths_template: layers.<key>` with hexagonal fallback.
- **copilot instructions** — `api.instructions.md`, `ports.instructions.md`, `services.instructions.md`, `adapters.instructions.md` use `applyTo_template: layers.<key>` with hexagonal fallback.
- **claude-code skills** — `architecture-preflight`, `spec-planning`, `implementation-plan`, `adr-author` no longer reference architecture-style folders or stack libraries inline; cite `BOUNDARIES.md` and `skill_context.yaml` instead.
- **CI workflow** ([.github/workflows/test.yml](.github/workflows/test.yml)) — added the self-doctor smoke step (PR 4) and the wheel-smoke job (PR 7).
- **README** — "Switching Tech Stacks" section rewritten around `govkit stack list` / `--stack` / `govkit stack apply`; the `cp docs/stacks/...` recipe is gone.
- **`pyproject.toml`** — dropped the redundant `"cli/stacks" = "cli/stacks"` force-include that caused zipfile duplicate-name warnings during build; cli/stacks/ ships via the `packages = ["cli"]` declaration.

### Removed
- **Old `cp docs/stacks/<id>/*` recipe** from README — superseded by `govkit stack apply`.
- **`docs/stacks/` directory** — moved to `cli/stacks/` (preserves git history via `git mv`).
- **L5-only sections in stack TECH_STACK.md files** — same content remains in `AGENT_ARCHITECTURE.md`, now L5-only.

### Plan amendments honored

This release ships against the 12 amendments captured in [plans/GOVERNANCE_ACCELERATOR_PLAN.md](plans/02_GOVERNANCE_ACCELERATOR_PLAN.md): A1 (.govkit → directory), A2 (upgrade edit-protection), A3 (single shared `cli/stacks/`), A4 (skill-content rule scoped to vocabulary, not file references), A5 (overlay `version:` for D006), A6 (`calibrated_against_overlay_version`), A7 (D003 warning, not error), A8 (PR 6 split into 6a/6b/6c), A9 (monorepo auto-discovery for doctor + calibrate), A10 (detectors take explicit `target: Path`), A11 (marker schema in `governance/schemas/`), A12 (built-wheel smoke verifies the wheel layout, not the editable install).

### Verification

- 785 pytest tests pass + 1 expected skip (was 440).
- Built wheel installs cleanly into a fresh venv; `govkit stack list` resolves all 6 stacks (5 backend + `python-dbt`) from the wheel layout; `govkit apply --stack dotnet-aspnet` produces a complete install with marker, skill_context, baseline header, review file. `govkit apply --type data` against a dbt fixture detects `dbt` framework + `dbt-shape` architecture and selects the `python-dbt` overlay automatically.
- Doctor on a fresh L4 install of any agent: zero D007 errors (L5 leakage closed); D001/D003 surfaces real mismatches.
- Monorepo fixture (apps/api Python + apps/web TypeScript): doctor + calibrate auto-discover both installs; per-install findings are isolated.

### Upgrade

```bash
pip install --upgrade govkit
```

Existing installs auto-migrate on the next `govkit upgrade` or `govkit validate`:
- `.govkit` (file) → `.govkit/` (directory with `marker.json` + `skill_context.yaml`). One-time stderr warning; suppressible with `GOVKIT_NO_DIRECTORY_MIGRATION_WARNING=1`.
- Governed docs gain the `<!-- govkit:editable baseline: govkit@0.10.0 -->` header on the next overwrite.
- The 5 L5-only contracts are removed from L3/L4 installs on the next `upgrade` (this is intentional — they shouldn't have been there).

For non-L5 installs that want to keep the L5 reference docs locally, copy them out before upgrading or simply re-add them as project-authored files (govkit will leave them alone if they lack the editable header).

To exercise the new commands:

```bash
govkit apply --detect --target .              # see what would be inferred
govkit doctor --target .                       # validate fit
govkit calibrate --target . --non-interactive  # emit the review checklist
govkit stack list                              # see bundled stacks
govkit stack apply dotnet-aspnet --target .    # swap overlays (edit-protected)
```

---

## [0.9.0] — 2026-05-24

### Added — extension pack discovery

Govkit now discovers and validates **self-describing extension packs** placed under `<project>/extensions/<id>/`. Extensions are optional, additive, and live in-place — there is no install command for them. The folder itself *is* the install. Govkit needs no per-extension code changes; new extension types are recognized as soon as their `manifest.yaml` appears in a consuming project.

```text
<project>/
├── docs/
├── governance/
├── features/
├── extensions/
│   └── <extension-id>/
│       ├── manifest.yaml      # self-describing — id, contract_sets, capabilities, agent_guidance
│       ├── docs/
│       └── governance/
└── .govkit
```

### Conflict-resolution model

When an extension contract covers the same topic as a core govkit contract (e.g. an `AGENT_EVALUATION_CONTRACT.md` extension alongside core `EVALUATION_LLM_CONTRACT.md`), the manifest declares the relationship via `relates_to`:

```yaml
contract_sets:
  - id: my_contracts
    paths: [docs/backend/architecture/AGENT_EVALUATION_CONTRACT.md]
    relates_to:
      extends:    [docs/backend/architecture/EVALUATION_LLM_CONTRACT.md]   # both apply; stricter wins
      supersedes: []                                                        # extension replaces core (requires ADR)
```

Undeclared overlap is detected by a filename-topic heuristic and surfaced as a WARN (or FAIL with `--strict`). The architecture-preflight skill reads core contracts first, then extensions, and HALTs for an ADR when an applicable contract conflict isn't declared.

### Added
- **Extension discovery** — `cli/extensions.py` with `discover_extensions`, `load_manifest`, `report_extensions`, `validate_extension`. Discovery returns `[]` when `extensions/` is absent (zero behavior change for non-extension projects).
- **Extension validation in `govkit validate`** — checks required manifest fields, id format, id↔folder name match, `contract_sets[].paths` existence under the extension folder, `templates[].path` existence, `relates_to.{extends,supersedes}` paths existence under project root, and undeclared overlap with core contracts under `docs/backend/architecture/`.
- **`--strict` flag on `govkit validate`** — promotes extension manifest warnings to failures (exit 1). Default mode warns and exits 0 so existing CI pipelines aren't broken by a new extension.
- **Extension discovery in `govkit apply`** — prints an "Extensions detected" summary after the marker write when extensions are present. Silent otherwise.
- **Section 2.6 "Extension Discovery"** added to all 6 `architecture-preflight/SKILL.md` files (claude-code, codex, copilot × backend, ui). Identical content per the agent-parity invariant. Instructs the agent to discover extensions dynamically without hardcoded names, list applicable contracts in the preflight report, and apply the core-first + `relates_to` reading order on conflict.
- **Reference extension `extensions/agentic-skills/`** — reshaped to mirror the core govkit layout (`docs/`, `governance/`). Manifest declares `relates_to.extends` for the 4 core L5 contracts whose topic it overlaps: `EVALUATION_LLM_CONTRACT.md`, `OBSERVABILITY_LLM_CONTRACT.md`, `OBSERVABILITY_PORT_CONTRACT.md`, `GUARDRAILS_CONTRACT.md`.
- **JSON Schema `extensions/agentic-skills/schemas/extension-manifest.schema.json`** — describes the manifest shape (id, name, version, extension_type, contract_sets, templates, agent_guidance, relates_to). Tested in `tests/test_schemas.py`.
- **`scripts/smoke-extensions.ps1`** — end-to-end smoke script covering 8 scenarios: baseline (no extensions/), discovery via apply, valid validate, valid `--strict`, broken contract path (warn vs strict), undeclared overlap, no-extensions regression. Configurable target via `-ProjectPath`.
- **Tests** — 37 new tests across `tests/test_extensions.py`, `tests/test_agent_skills.py`, and extension-related additions to `tests/test_schemas.py` and `tests/test_govkit.py`. Total test count grew from 366 → 440.
- **Documentation** — root README gains an "Extensions" section covering the discovery contract, manifest schema, conflict-resolution model, and a pointer to the reference example.

### Changed
- **PyYAML as runtime dependency** — first runtime dep added to govkit (`pyyaml>=6.0`). Required to parse `manifest.yaml`. `pip install --upgrade govkit` picks it up automatically.
- **`extensions/agentic-skills/` reshape** — templates moved from `templates/backend/agentic/` to `governance/backend/templates/`; manifest paths updated; install model documented as in-place rather than CLI-installed.

### Verification
- 440 pytest tests pass (was 366).
- Smoke script reports 9/9 scenarios PASS against a fresh sandbox.
- Reference `agentic-skills` extension validates cleanly against the live repo (zero issues), pinned by `test_agentic_skills_extension_validates_cleanly_against_repo`.

### Upgrade

```bash
pip install --upgrade govkit
```

Projects that don't use extensions need no other changes. Projects that want to adopt an extension drop the extension folder under `<project>/extensions/<id>/` and re-run `govkit validate` — no `govkit apply` needed for the extension itself.

---

## [0.8.0] — 2026-05-18

### Breaking changes — one install = one project shape

The orthogonal `--type {api,cli}` × `--ui {none,react,angular}` cross-product is gone. The `--type` flag now takes one of **four flat choices**: `api`, `cli`, `ui-react`, `ui-angular`. The `--ui` flag has been **removed entirely**.

| 0.7.0 | 0.8.0 |
|---|---|
| `govkit apply --type api --ui none` | `govkit apply --type api` |
| `govkit apply --type api --ui react` (broken on Claude/Copilot — dead sidecar) | `govkit apply --type ui-react` |
| `govkit apply --type api --ui angular` (broken on Claude/Copilot — dead sidecar) | `govkit apply --type ui-angular` |

### Why the change

The 0.7 cross-product made three project shapes look like four configurations and broke the case it claimed to support. UI guidance landed in `CLAUDE-UI.md` / `.github/copilot-instructions-ui.md` sidecars that neither Claude Code nor Copilot's loaders pick up — UI rules were functionally dead for two of the three agents in fullstack mode. There was also no UI-only install path (`--ui react` always shipped backend rules alongside).

The flat model fixes both: every install is one shape with clean rule isolation, and fullstack monorepos are supported via per-subdir installs (see [docs/MONOREPO_PATTERN.md](docs/MONOREPO_PATTERN.md)).

### What this means for adopters

After upgrading, govkit prints a one-time stderr warning per command invocation when a legacy `.govkit` marker carries the dropped `ui` option. Suppress with `GOVKIT_NO_SHAPE_MIGRATION_WARNING=1` if needed.

**No automated marker migration.** Re-apply with the new flag:

```bash
pip install --upgrade govkit

# UI-only project — replaces a 0.7 `--type api --ui react` install
govkit apply --agent claude-code --type ui-react --target .

# Backend-only project — replaces a 0.7 `--type api --ui none` install
govkit apply --agent claude-code --type api --target .

# Fullstack monorepo — replaces a 0.7 `--type api --ui react` install
govkit apply --agent claude-code --type api      --target apps/api
govkit apply --agent claude-code --type ui-react --target apps/web
```

The 0.7 sidecar files (`CLAUDE-UI.md`, `.github/copilot-instructions-ui.md`, `src/AGENTS.md` from the old cross-product) are no longer written. If they exist in your project from a 0.7 install, delete them after re-applying.

### Changed
- **`--type` choices** — `api`, `cli`, `ui-react`, `ui-angular`. Default is still `api`.
- **`--ui` flag removed** from `govkit apply` argparse. Re-introducing it via custom scripts will error.
- **`--starter` choices** — `backend`, `cli`, `ui-react`, `ui-angular`. The legacy `ui` value is rejected. Both `ui-react` and `ui-angular` map to the framework-agnostic `starter_ui/` directory; if they diverge later, dedicated starter dirs can be added without resolver changes.
- **Skills converged on Open Skills format** — `SKILL.md` frontmatter is now byte-identical across the three agents per skill. `name:` + `description:` only; no `argument-hint:` (Claude Code) or `user-invocable:` (Copilot) extensions; no `$ARGUMENTS` substitution in bodies. The 33 SKILL.md files across `agents/{claude-code,codex,copilot}/skills/**/` are now in lockstep parity.
- **Skill descriptions** include a "Use when…" cue per Open Skills standard — the harness uses this to decide whether to invoke.
- **Progressive loading hardened for UI shapes**:
  - **Claude Code** — UI shapes now plant a consolidated `src/CLAUDE.md` containing component / viewmodel / API / accessibility layer rules. The 0.7 pattern of flat `.claude/rules/{components,viewmodel,ui-api,accessibility}.md` is replaced; Claude's recursive `CLAUDE.md` loader picks up the nested file when working under `src/`.
  - **Codex** — UI shapes add `src/AGENTS.md` as an intermediate subtree map between the root `AGENTS.md` and the per-layer leaf `AGENTS.md` files. Codex's hierarchical loader picks up the right file at each level.
  - **Copilot** — UI instruction `applyTo:` globs are tightened from `**/<layer>/**` to `src/**/<layer>/**` to prevent accidental matching against `node_modules/`, `dist/`, and other non-source paths.
- **CI dispatch is type-aware (`by_type`)** — `variants.ci.{github,azure}` blocks now route per-`--type` value. Backend installs get `l3-quality-gate.yml`; UI installs get the new `l3-ui-quality-gate.yml`. At L5, backend installs get the LLM-specific gates without the UI gates and vice versa (UI installs still get the LLM eval gates because UI features can consume LLM-backed endpoints through the backend).
- **`repo-scope.md` split into backend and UI variants** — `rules/generic/repo-scope-backend.md` references `services/`, `adapters/`, `ports/`; `rules/generic/repo-scope-ui.md` references `src/features/`, `src/shared/` and forbids importing LLM provider SDKs directly. Backend shapes ship the backend variant; UI shapes ship the UI variant. The original `repo-scope.md` is removed.
- **`/architecture-preflight` skill** declares `eval_criteria.yaml` as a third spec input (alongside `nfrs.md` and `acceptance.feature`). The UI variant also gained an explicit Feature specs section.
- **Smoke scripts rewritten** — `smoke.ps1`, `smoke-ui.ps1`, `smoke-dotnet.ps1` drop `--ui none`. `smoke-ui.ps1` uses `--type ui-react`/`--type ui-angular` via a new `-Types` parameter (previously `-Frameworks`). Sandbox features now ship only the 3 spec inputs (`acceptance.feature`, `nfrs.md`, `eval_criteria.yaml`); `plan.md` and `architecture_preflight.md` are intentionally absent so the planning skills can be exercised against the sandbox. L4/L5 validate failures are tolerated by the exit-code logic; only L3 validate must pass.
- **Manifest schema** — `propertyNames` enums on `options` (`["level", "type", "ci"]`) and `variants` (`["type", "ci"]`) actively reject the dropped `ui` dimension. New `by_type` sub-block accepted on `variant_config` and `level_override`.

### Added
- **`docs/MONOREPO_PATTERN.md`** — per-subdir install pattern with per-agent loader specifics (Claude recursive `CLAUDE.md`, Codex hierarchical `AGENTS.md` walk, Copilot `applyTo:` globs with the monorepo-prefix tweak), CI options (path-filtered vs composite), per-app feature governance, upgrade flow, gotchas.
- **6 new L5 UI root files** — `agents/{claude-code,codex,copilot}/{claude-md,agents-md,copilot-instructions}/l5-ui-{react,angular}.md`. Pre-0.8 the L5 UI manifest blocks silently fell back to the L4 UI root file; this is now fixed.
- **2 new L3 UI CI gates** — `ci/{github,azure}/l3-ui-quality-gate.yml`. Mirrors the structure of `l3-quality-gate.yml` but targets the UI toolchain (ESLint with a11y plugin, Vitest/Jest, npm run build, Snyk npm scan).
- **`scripts/smoke-inspect.ps1`** — visual inspection helper for the sandbox matrix. Supports `-Config <name>`, `-Pattern <wildcard>`, `-All` selection; `-Editor explorer|code|tree` output. Tree mode is redirect-safe for baseline capture.
- **`_apply_by_type()` resolver helper** in `cli/govkit.py` — folds `block.by_type[type_value]` into the parent block before merge/replace logic runs. Currently used only by the `ci` dimension; extensible to other dimensions without code changes.
- **`_maybe_warn_shape_migration()`** — one-time stderr warning when a `.govkit` marker carries the legacy `ui` option. Suppressible via `GOVKIT_NO_SHAPE_MIGRATION_WARNING=1`. Mirrors the existing v0.6→v0.7 migration warning pattern.
- **`TestShapeMigrationWarning`, `TestNoUiDimensionInManifests`, `TestValidateUiShapes`** test classes plus 5 by_type dispatch tests in `TestResolveVariantFiles`. Test count grew from 315 to 366 across this release.
- **Schema tests for the new shape** — `test_rejects_options_ui`, `test_rejects_variants_ui`, `test_accepts_new_ui_type_in_choices_and_variants`, `test_accepts_by_type_at_base_and_levels`, `test_rejects_unknown_key_in_by_type_entry`.

### Removed
- **`--ui` flag** from `govkit apply` argparse.
- **`options.ui` and `variants.ui`** from all 3 agent manifests.
- **`rules/generic/repo-scope.md`** and **`instructions/generic/repo-scope.instructions.md`** (Copilot) — superseded by the backend/ui split.
- **Legacy `--starter ui`** option — replaced by `--starter ui-react` / `--starter ui-angular`.
- **`scripts/smoke-ui-new.ps1`** — tactical helper from mid-refactor; its content moved into the rewritten `smoke-ui.ps1`.

### Verification

- 366 pytest tests pass (was 315 pre-refactor).
- Smoke matrix: 36/36 configs apply, all L3 validate PASS, L4/L5 validate FAIL by design.
- Zero cross-shape leakage in either direction (18 backend × 12 UI patterns, 18 UI × 14 backend patterns — all clean).
- Every Claude UI sandbox ships `src/CLAUDE.md`; every Codex UI sandbox has the full nested `AGENTS.md` tree (6 dests); every Copilot UI sandbox carries `applyTo:` globs on every instruction file.

### Support and pinning

- v0.7.x will receive bug-fix-only backports for one minor cycle. Pin with `pip install govkit==0.7.*` if you want to defer the re-apply.
- The full refactor plan and per-increment commit trail are in [plans/PROJECT_SHAPE_REFACTOR_PLAN.md](plans/PROJECT_SHAPE_REFACTOR_PLAN.md).

### Migration commands

```bash
pip install --upgrade govkit

# Backend-only project (was --type api --ui none)
govkit apply --agent <agent> --type api --target /path/to/project

# UI-only project (was --type api --ui react/angular)
govkit apply --agent <agent> --type ui-react --target /path/to/project       # or --type ui-angular

# Fullstack monorepo (was --type api --ui react/angular at repo root)
govkit apply --agent <agent> --type api      --target /path/to/repo/apps/api
govkit apply --agent <agent> --type ui-react --target /path/to/repo/apps/web
```

---

## [0.7.0] — 2026-05-08

### Breaking changes — maturity model reframed

The meaning of Level 3 and Level 4 has changed. **If your project's `.govkit` marker says `level: "3"` or `level: "4"`, please read this section before upgrading.**

| Level | v0.6.x | v0.7.0 |
|---|---|---|
| **L3** | Spec-Driven Development (3 artifacts per feature) | **Governed AI Delivery (Foundations)** — agent rules + architecture docs only; no `features/` directory |
| **L4** | Governed AI Delivery (5 artifacts per feature) | **Spec-Driven Add-On** — adds `features/` and the 5-artifact contract on top of L3 |
| **L5** | GenAI Operations | GenAI Operations *(unchanged)* |

The new model is additive (L4 ⊃ L3) and splits at a clearer boundary: whether your project adopts a `features/` directory model.

### What this means for adopters

After upgrading, govkit prints a one-time stderr migration warning per command invocation until you run `govkit upgrade --migrate-levels`. Suppress with `GOVKIT_NO_MIGRATION_WARNING=1` if needed.

**If your marker says `level: "3"`** (3-artifact features under v0.6.x):

Your project's shape (a `features/` directory with 3-artifact dirs) maps most closely to the new **L4**, but L4 requires 5 artifacts per feature. Run `govkit upgrade --migrate-levels` for an interactive prompt with four options:

1. Migrate to L4 with stub generation — govkit creates `eval_criteria.yaml` and `architecture_preflight.md` stubs in each feature dir; you fill them in over time. Stubs use TBD placeholders that will fail validation until completed.
2. Migrate to L4 without stubs — you author the two new artifacts manually. Validation will fail until you do.
3. Adopt new-L3 (Foundations) — you confirm we should DELETE your `features/` directory and switch to architecture-only governance (no per-feature artifacts).
4. Abort — pin `govkit==0.6.*` in your project until you're ready.

**If your marker says `level: "4"`** (5-artifact features under v0.6.x):

No data migration needed. Your project shape is correct under v0.7.0; only the level label flips from "Governed AI Delivery" to "Spec-Driven Add-On". Run `govkit upgrade --migrate-levels` to clear the migration warning.

**If your marker says `level: "5"`:**

Nothing changes for you. Run `govkit upgrade --migrate-levels` to clear the migration warning.

### Changed
- **CLI default level** — `govkit apply` now defaults to `--level 3` (was `4`). Three agent manifests' `options.level.default` flipped to `"3"`.
- **`govkit init` at L3 errors** — points to `govkit apply --level 4` (Foundations has no `features/` directory model).
- **`govkit validate` at L3 is a no-op** — returns 0 with informational message (Foundations has no per-feature artifacts; CI quality-gate is the L3 compliance surface).
- **`govkit apply --level 3`** — no longer creates an empty `features/` directory in the target.
- **Manifest schema** — `level_3` key removed; `level_4` key added with optional `mode: "merge" | "replace"`. Default mode for `level_4` is `"merge"`; for `level_5` is `"replace"`. The `governed` array property is now formally allowed (previously the schema rejected it despite all live manifests using it — a long-standing schema bug, fixed here).
- **L3 CI gate** (`l3-quality-gate.yml`) rewritten as a lean codebase-wide gate: commit-format, import-linter (architecture boundaries), SonarQube, Snyk. No per-feature artifact checks.
- **Test-first and spec-compliance rules** (`test-first.md`, `spec-compliance.md`) move from L3 to L4. They are still part of the kit; they are now part of the spec-driven add-on (binding rather than recommended).

### Added
- **`govkit upgrade --migrate-levels`** — interactive marker migration for v0.6.x → v0.7.0 maturity model swap.
- **One-time migration warning** — `read_govkit_marker` emits a stderr warning when `version < "0.7.0"`. Suppressible via `GOVKIT_NO_MIGRATION_WARNING=1`. Auto-suppressed once the marker is rewritten to `0.7.0+`.
- **L4 add-on manifest blocks** with `mode: "merge"` semantics — `level_4` entries layer additively over the L3 base, with `dest`-collision resolution preferring the override (used to swap `CLAUDE.md` / `AGENTS.md` / `.github/copilot-instructions.md` between L3 and L4 modes).
- **Twelve new L3 entry-point instruction files** (4 per agent × 3 agents) — Foundations content focused on architecture-aware development without per-feature artifacts. Existing v0.6 governed instructions preserved at `l4-*.md` paths.
- **`tests/test_maturity_model.py`, `tests/test_schemas.py`, `tests/test_l3_instructions.py`** — 200+ new tests locking in the model.

### Removed
- `features/starter_{backend,cli,ui}_l3/` — 3-artifact starters (the new L3 has no `features/` model).
- `governance/{backend,ui}/templates/l3-plan.md` — L3 has no plan.md artifact.
- `agents/<a>/skills/<area>/l3-{spec-planning,implementation-plan}/` — replaced by the L4 add-on skills (which now ship at L4 instead of being level-specific).
- `agents/<a>/<inst>/l3-{backend-api,backend-cli,ui-react,ui-angular}.md` — superseded by the new L3 entry-point files (current top-level paths) and the renamed `l4-*.md` files (preserved L4 content).

### Support and pinning

- v0.6.x will receive bug-fix-only backports through the v0.8.0 release.
- Pin with `pip install govkit==0.6.*` if you want to defer the migration.

### Migration commands

```bash
pip install --upgrade govkit
govkit upgrade --migrate-levels --target /path/to/your/project
```

---

## [0.4.0] — 2026-04-09

### Added
- **Level 5: GenAI Operations** — governed tooling for LLM-powered features
- **Architecture contracts** — LLM_GATEWAY_CONTRACT.md (LiteLLM), OBSERVABILITY_LLM_CONTRACT.md (OpenLLMetry + Langfuse), GUARDRAILS_CONTRACT.md (NeMo + Guardrails AI), EVALUATION_LLM_CONTRACT.md (DeepEval + Promptfoo + RAGAS)
- **Practical guides** — 8 usage guides in `docs/backend/guides/` (one per tool)
- **Guardrails config schema** — `governance/backend/schemas/guardrails_config.schema.json`
- **L5 feature starters** — `starter_backend_l5/`, `starter_cli_l5/` with LLM NFRs, deepeval criteria, L5 preflight sections
- **L5 plan and preflight templates** — extended with LLM gateway, guardrails, and evaluation sections
- **L5 agent rules** — `llm-gateway.md`, `guardrails.md`, `llm-evaluation.md`, `llm-observability.md` (Claude Code + Copilot)
- **L5 agent skills** — `/genai-preflight` (validates L5 architecture decisions), `/eval-suite-planning` (plans DeepEval/Promptfoo/RAGAS suites)
- **L5 CI templates** — `deepeval-gate.yml`, `promptfoo-gate.yml`, `guardrails-check.yml` (GitHub Actions + Azure DevOps)
- **L5 CLAUDE.md variants** — `l5-backend-api.md`, `l5-backend-cli.md`
- **L5 Copilot instruction variants** — `l5-backend-api.md`, `l5-backend-cli.md`
- **L5 validation checks** — `check_llm_nfrs()`, `check_l5_eval_criteria()`, `check_l5_preflight_sections()` (9 total checks at L5)

### Changed
- **eval_criteria.schema.json** — added 11 new eval_class values (deepeval_*, promptfoo_*, ragas_*) and optional `tool` field
- **evaluation_prediction.schema.json** — added optional `llm_evaluation` object for L5 predictions
- **agent-manifest.schema.json** — added `level_5` to variant_config properties
- **TECH_STACK.md** — added sections for LLM Gateway, LLM Evaluation, LLM Observability, Runtime Guardrails
- **AGENT_ARCHITECTURE.md** — updated tool integration, observability, evaluation, added guardrails section
- **EVAL_STACK.md** — replaced LangSmith/Arize with Langfuse, added DeepEval/Promptfoo/RAGAS
- **check_gherkin_nfr_coverage()** — now skips non-standard NFR categories (e.g., LLM-specific)
- **CLI** — `--level` accepts "5", `cmd_init` selects L5 starters, marker version bumped to 0.4.0

---

## [0.3.0] — 2026-04-08

### Added
- **Maturity model** — govkit now supports Level 3 (Spec-Driven Development) and Level 4 (Governed AI Delivery)
- **`--level` flag** — `govkit apply`, `govkit init`, and `govkit validate` accept `--level 3` or `--level 4`
- **`.govkit` marker file** — written after `govkit apply`, tracks level and options for auto-detection by `init` and `validate`
- **Level 3 feature starters** — `starter_backend_l3/`, `starter_cli_l3/`, `starter_ui_l3/` with 3 artifacts (no eval_criteria.yaml, no architecture_preflight.md)
- **Level 3 plan templates** — simplified plan.md without evaluation_prediction blocks
- **Level 3 generic agent rules** — `test-first.md` and `spec-compliance.md` (no path-scoped rules)
- **Level 3 CLAUDE.md variants** — `l3-backend-api.md`, `l3-backend-cli.md`, `l3-ui-react.md`, `l3-ui-angular.md`
- **Level 3 agent skills** — simplified `/spec-planning` and `/implementation-plan` without evaluation scoring
- **Level 3 Copilot equivalents** — L3 copilot-instructions and prompts for all project types
- **Level 3 CI templates** — `l3-quality-gate.yml` for GitHub Actions and Azure DevOps (no eval gates, no boundary checks)
- **Level-aware validation** — `govkit validate` checks 3 artifacts for L3, 5 for L4; skips eval checks at L3
- **Manifest `level_3` sub-key** — variant overrides co-located with parent variants; schema updated

### Changed
- **Manifest schema** — `variant_config` now accepts optional `level_3` override with same shape
- **`resolve_variant_files()`** — respects level selection, uses `level_3` override when level is "3"
- **`run_validation()`** — accepts `level` parameter; auto-detects from `.govkit` marker
- **`check_completeness()`** — parameterized to accept custom artifact list
- **Starter skip list** — includes L3 starters (`starter_backend_l3`, etc.)

---

## [0.2.0] — 2026-04-02

### Added
- **FIRST Scoring Rubric** — concrete 1–5 scoring definitions for each FIRST principle (backend and UI)
- **7 Virtues Scoring Rubric** — concrete 1–5 scoring definitions for each code virtue (backend and UI)
- **Observability Port Contract** — port interface, adapter example, and testing guidance
- **Error Mapping Contract** — domain exception hierarchy and HTTP status mapping
- **Cross-Cutting Concerns** — DTOs, validation boundaries, pagination, timestamps, soft deletes, audit trails, configuration
- **LangGraph vs LangChain decision matrix** in TECH_STACK.md
- **Evaluation prediction schema** — JSON Schema for plan.md prediction blocks
- **Import-linter reference config** — ready-to-merge config for hexagonal architecture enforcement
- **CI governance artifact checks** — jobs to verify architecture preflight exists and commit message format
- **CI README** — documents what's enforced vs predicted vs stubbed vs agent-only
- **README expansion** — prerequisites, concepts, interactive prompt example, post-install verification, troubleshooting, FAQ, glossary, governance structure explanation
- **CONTRIBUTING.md** and **CHANGELOG.md**

### Changed
- **Evaluation prediction format standardized** — UI now uses same `first`/`virtues`/`accessibility` structure as backend
- **UI eval-gate** now checks Virtue scores in addition to FIRST scores (GitHub Actions + Azure DevOps)
- **Copilot prompts enhanced** — added template locations, output paths, scoring rubric references, increment sizing
- **Starter templates** — added mode selection instructions to backend and CLI starters
- **Skill invocation syntax** — corrected `/project:` prefix to `/` in README and all CLAUDE.md variants

### Fixed
- **CLI error handling** — source path validation, UTF-8 encoding, JSON parse error handling, manifest structure validation
- **`cmd_list`** — now skips non-directory entries and handles malformed manifests gracefully

---

## [0.1.0] — 2026-04-01

### Added
- Initial release
- Two agents: `claude-code` and `copilot` with variant-based manifests
- Variant options: `--type` (api/cli), `--ui` (none/react/angular), `--ci` (github/azure)
- CLI: `govkit apply`, `govkit list`, `govkit validate`
- Backend architecture docs: ARCH_CONTRACT, BOUNDARIES, API_CONVENTIONS, CLI_CONVENTIONS, SECURITY_AUTH_PATTERNS, TECH_STACK, TESTING, DESIGN_PRINCIPLES, GHERKIN_CONVENTIONS
- UI architecture docs: MVVM_CONTRACT, COMPONENT_CONVENTIONS, STATE_MANAGEMENT (React + Angular)
- Evaluation standards: eval_criteria.md (backend + UI), EVAL_STACK.md
- Feature starters: starter_backend, starter_cli, starter_ui
- Worked examples: schema_contract_example, ui_task_dashboard
- CI templates: quality-gate, eval-gate, ui-quality-gate, ui-eval-gate (GitHub Actions + Azure DevOps)
- Governance schemas: eval_criteria.schema.json (backend + UI)
