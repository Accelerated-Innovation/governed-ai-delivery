# govkit — Governed AI Delivery

[![PyPI](https://img.shields.io/pypi/v/govkit.svg)](https://pypi.org/project/govkit/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://pypi.org/project/govkit/)
[![License](https://img.shields.io/badge/license-Apache%202.0-green.svg)](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/LICENSE)
[![Tests](https://github.com/Accelerated-Innovation/governed-ai-delivery/actions/workflows/test.yml/badge.svg)](https://github.com/Accelerated-Innovation/governed-ai-delivery/actions/workflows/test.yml)

**Give your coding agent a clear definition of done.** govkit helps your agent
plan a change against your team’s rules, identify what needs testing and flag
decisions that still need a person.

**Creating or refining a feature?** Product managers can use the [GovKit specification plugin for Claude Code](https://github.com/Accelerated-Innovation/govkit-spec-plugins#install) with a plain brief. No separate discovery tools or GovKit CLI installation are required.

- **Create** — `/govkit-specs:govkit-feature-create Draft the rules and examples for cancelling an order before it ships.`
- **Refine** — `/govkit-specs:govkit-feature-refine Review our draft with Product, QA and Engineering. What if the order ships while cancellation is pending?`

Share the reviewed package with Engineering. One `eval_criteria.yaml` can describe deterministic tests and probabilistic evaluations. [Follow the handoff](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/DELIVERY_WORKFLOWS.md#bring-a-reviewed-feature).

**Setting up a repository?** Choose `spec-driven` for delivery from reviewed specifications. Choose `genai` for the same workflow plus model evaluation and guardrails.

[Quickstart](#quickstart) · [Optional guided setup](#get-setup-guidance) · [Existing installations](#existing-installations) · [Remove GovKit](#remove-govkit-from-a-project) · [All guides](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/README.md)

## Quickstart

Use Python 3.11+ in an empty project or existing service. Both pack-based presets require **GovKit 0.27.0 or newer**.

```bash
python -m pip install govkit
govkit --help
```

Already have GovKit? Run `python -m pip install --upgrade govkit` and check `govkit --version`.

Choose **one** command. Use `--agent codex`, `--agent claude-code`, `--agent copilot`, `--agent devin` or `--agent grok-build`. Both presets work without a setup skill or a handwritten profile.

**Devin.** Use `govkit apply --agent devin --preset spec-driven` or select `genai`. In a connected session, type the full command (for example, `@skills:govkit-spec-planning`) even if the picker shows no match. Check the activity trace for the invocation and applicable rules. See [Devin setup and CI safeguards](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/GUIDED_SETUP.md#devin).

**Grok Build (formerly Cursor), desktop app only.** The Terminal UI is unverified. The shortcut `--agent cursor` saves `grok-build` in the project. See [Grok Build setup and CI safeguards](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/GUIDED_SETUP.md#grok-build-desktop).

**Spec-driven delivery**

```bash
govkit apply --agent codex --preset spec-driven
```

**GenAI delivery**

```bash
govkit apply --agent codex --preset genai
```

For API and CLI projects, `genai` includes `llm-application`. For Claude Code, Codex and Copilot, add `--agent-architecture` for `skill-oriented-agent-architecture` if the application runs governed skills. For data projects use `spec-driven`. Standalone UIs omit `--stack`.

In a new project, choose the project type, stack and CI provider. In an existing project, review detected values. Add `--detect` for a read-only preview. The CLI asks before installing prompted or detected choices.

### Connect the Product Definition Graph (optional)

Both presets work offline. Choose reporting, authority checks or both.

| Goal | Example command |
|---|---|
| Report results | `govkit apply --agent codex --preset spec-driven --pdg` |
| Check authority | `govkit apply --agent codex --preset genai --pdg-authority` |
| Prepare both for spec-driven delivery | `govkit apply --agent codex --preset spec-driven --pdg --pdg-authority` |
| Prepare both for GenAI delivery | `govkit apply --agent codex --preset genai --pdg --pdg-authority` |

`--pdg` installs inactive CI templates and does not contact the graph. Once you activate and configure them, CI updates the graph at two points. Pushing a `baseline/*` tag, or running the baseline job by hand on one, asks it to index that baseline. Each push to the default branch sends that build's verification results after the tests run, provided the feature definitions match an indexed baseline. Pull request builds send nothing.

Review `GOVKIT_SETUP_REVIEW.md` and connect the selected jobs to GitHub Actions or Azure Pipelines. Configure the repository identity and endpoint in CI. Reporting needs a test command, a publishing identity and an accepted `baseline/*` tag. Authority checks need a separate read-only token and a required, protected gate. Keep credentials in CI.

[Publish a baseline](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/BASELINE_PUBLISH.md#in-ci) · [Report verification results](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/VERIFICATION_RUN.md#in-ci) · [Configure the authority gate](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/ci/README.md#the-pdg-authority-gate-holds-a-credential-so-who-can-edit-it-matters)

### Supply the choices yourself

A fully specified, conflict-free command installs immediately and accepts the [versioned starter policy](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/GUIDED_SETUP.md#install-the-full-bundle-directly). For a new FastAPI service, run

```bash
govkit apply --agent claude-code --preset spec-driven --type api --stack python-fastapi --ci github
```

For an existing [monorepo component](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/MONOREPO_PATTERN.md), run from the parent directory and continue inside `apps/api`.

```bash
govkit apply --agent codex --preset genai --target apps/api
```

### Verify the installation

```bash
govkit pack verify
govkit calibrate --target .
```

Look for **Pack resources verified.** Under `.govkit/`, review `profile.yaml`, `resolution.json`, `pack-lock.json` and `packs/`. Keep `installation.json` when present. It records which files GovKit created. Commit these records with the agent rules, skills and project files. Use `GOVKIT_SETUP_REVIEW.md` to review preserved edits and connect the inactive `ci/` templates separately. Tests and evaluations still need to run.

### Get setup guidance

For help choosing a preset or reviewing team policy, install just the optional skill. For Devin, use `govkit setup --agent devin` and type `@skills:govkit-setup` in the connected session. For Grok Build, use `govkit setup --agent grok-build` and invoke `/govkit-setup` in the desktop app.

```bash
govkit setup --agent codex
```

> Use the govkit-setup skill to configure this project. Explain your recommendations and show me the changes before applying them.

After approval the skill uses the same CLI. [Guided setup and recovery](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/GUIDED_SETUP.md) · [Choose individual capabilities](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/CAPABILITY_ONBOARDING.md) · [Pack catalog](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/CAPABILITY_PACKS.md)

## Start delivery

**I already have a feature package.** Bring it into `features/<key>/`. Preserve the reviewed files, check readiness and follow the [delivery workflow](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/DELIVERY_WORKFLOWS.md#bring-a-reviewed-feature). Skip `govkit init` for this folder.

**Start an empty feature folder.** For a new feature, run

```bash
govkit init cancel-order --target .
```

For a GenAI cancellation service, write a Gherkin scenario that blocks cancellation after shipping. Test that the order stays shipped. Separately measure how often the model correctly explains the refusal on reviewed examples. [Record both criteria and verify each result](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/SHARED_EVALUATION.md).

## Existing installations

- **Verified profile and packs** — `govkit upgrade --target .` refreshes the accepted selection. [Review profile changes](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/DECLARATIVE_PROFILES.md#change-an-accepted-profile) to change requirements.
- **Legacy marker** — GovKit 0.26.0’s `spec-driven` created a Level 4 marker. `govkit upgrade --target .` keeps the legacy installation. To review migration, use `govkit migrate preview --preset spec-driven` for Level 4 or `govkit migrate preview --preset genai` for Level 5. [Review migration and rollback](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/LEGACY_MIGRATION.md) before making changes.

<details>
<summary>Deprecation schedule for level-based installations</summary>

Deprecation starts at 1.0.0. Level-based commands remain supported throughout
1.x. Removal is planned no earlier than 2.0.0, after at least six months and
two minor releases, once profile equivalents are available.
Set `GOVKIT_NO_LEGACY_WARNING=1` to suppress the notice.
[Read the retirement policy](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/LEGACY_MIGRATION.md#deprecation-and-retirement-policy)

</details>

## Remove GovKit from a project

Use **GovKit 0.28.0 or newer**. From the project or component root, preview what will change. Run the second command only after review.

```bash
govkit unapply
govkit unapply --execute
```

The default restores verified agent edits and keeps project templates. Add `--include-templates` to **both commands** to remove eligible untouched copies now or later. To keep them permanently and discard cleanup history, use `--forget-templates` instead.

Keep the Python CLI installed until cleanup is complete. [Review CI dependencies, older installs and recovery](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/UNAPPLY.md) in the removal guide.

## Help and contributions

[Documentation index](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/README.md) · [Open an issue](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues) · [Contributing](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/CONTRIBUTING.md) · [Changelog](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/CHANGELOG.md)

Copyright 2026 Accelerated Innovation. Licensed under [Apache 2.0](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/LICENSE).
