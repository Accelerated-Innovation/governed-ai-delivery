# govkit — Governed AI Delivery

[![PyPI](https://img.shields.io/pypi/v/govkit.svg)](https://pypi.org/project/govkit/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://pypi.org/project/govkit/)
[![License](https://img.shields.io/badge/license-Apache%202.0-green.svg)](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/LICENSE)
[![Tests](https://github.com/Accelerated-Innovation/governed-ai-delivery/actions/workflows/test.yml/badge.svg)](https://github.com/Accelerated-Innovation/governed-ai-delivery/actions/workflows/test.yml)

**Give your coding agent a clear definition of done.** govkit helps your agent
plan a change against your team’s rules, identify what needs testing and flag
decisions that still need a person.

Start in an empty project or use the code, standards and tests you already have.
Python 3.11+ runs the CLI on your development machine. Your project can use any language.

[Quickstart](#quickstart) · [Capabilities](#choose-what-you-need) · [Existing installations](#existing-installations) · [All guides](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/README.md)

## Quickstart

Open a terminal in your project directory with a Python 3.11+ environment active.
An empty directory works. In a [monorepo](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/MONOREPO_PATTERN.md),
start in the app or service you want to configure.

```bash
pip install govkit
govkit --help
```

Choose one starting point. Examples use Codex. For Claude Code use `--agent claude-code`,
and for GitHub Copilot use `--agent copilot`.

| Your goal | Start here |
|---|---|
| Install the full spec-driven workflow | [Use the CLI directly](#install-the-spec-driven-bundle). No setup skill needed. |
| Get help deciding which rules and capabilities fit | [Ask your coding agent](#get-setup-guidance). The skill explains choices and asks for approval. |
| Choose individual capabilities yourself | [Write a profile and install packs](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/CAPABILITY_ONBOARDING.md). |

### Install the spec-driven bundle

The `spec-driven` preset requires **govkit 0.26.0 or newer**. Check
`govkit --version`. If you have an older version, run `python -m pip install --upgrade govkit`
or use the [equivalent Level 4 command](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/LEGACY_INSTALLATION.md#choose-your-options).

```bash
govkit apply --agent codex --preset spec-driven
```

In a **new project**, the CLI asks for project type, applicable stack and CI
provider. In an **existing codebase**, it proposes detected values and asks
about missing or ambiguous choices. Confirm before installation. Append
`--detect` to see the proposed configuration without writing files.

For automation, supply all applicable flags. **This installs immediately.**

```bash
govkit apply --agent codex --preset spec-driven --type api --stack python-fastapi --ci github
```

For a standalone UI, choose `ui-react`, `ui-angular` or `ui-nextjs` with
`--type` and omit `--stack`. Use `--target apps/api` to select one component.

You get agent rules, planning skills, architecture contracts, a `features/`
workspace and CI templates. Review `GOVKIT_SETUP_REVIEW.md` and run
`govkit calibrate --target .` to adapt the defaults. Then
[start your first feature](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/DELIVERY_WORKFLOWS.md#the-feature-lifecycle).
Connect the CI templates separately.

### Get setup guidance

Install the optional setup skill with govkit 0.25.0 or newer. For help with
the spec-driven preset, use 0.26.0 or newer. Add `--preview` to see where
the skill would go.

```bash
govkit setup --agent codex
```

Already installed the 0.25.0 skill? [Refresh your project copy](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/GUIDED_SETUP.md#refresh-or-remove-the-setup-skill)
to get the new preset guidance. Open the same directory in your coding agent
and send the prompt printed by the CLI.

> Use the govkit-setup skill to configure this project. Explain your recommendations and show me the changes before applying them.

**Starting a new project?** Tell the agent what you’re building and what a
finished change should include. For example, “We’re building an orders API.
Agree on acceptance criteria before coding. Cover new behavior with tests.”
The agent can draft your first policy and offer architecture templates.
You can leave the framework and CI provider undecided.

**Using an existing project?** The agent looks for documentation, tests and CI
settings. Confirm which sources your team follows today. For example, “Use
CONTRIBUTING.md, keep our existing architecture documents and preserve all
required checks.” The agent can reuse that file directly.

The skill helps you decide what to adopt. For the full bundle it uses the
same `govkit apply` command after your approval. For individual capabilities
it prepares a profile and previews the selected packs.

### Verify a profile and packs

The agent shows the policy, requested capabilities, required checks and files
that would change. Review the preview before you approve installation.

If you installed packs, check them from the same directory.

```bash
govkit pack verify
```

Look for **Pack resources verified.** Review any additional project-file
messages. Verification checks the installed packs against their lock.
Tests, evaluations and CI checks run separately.

[Setup help and recovery](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/GUIDED_SETUP.md) · [How profiles work](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/DECLARATIVE_PROFILES.md)

## Try your first request

If you selected application governance, your agent now has
`govkit-application-governance` and `govkit-request-planning`.
Try one of these prompts.

**New project**

> Use govkit-request-planning to plan our first endpoint for creating an order. Propose acceptance criteria and ask me about the decisions we still need to make.

**Existing project**

> Use govkit-request-planning to plan a clearer error message for invalid input. Identify the rules and tests that apply. Leave the code unchanged.

Look for a proposed scope, acceptance criteria, checks to run and open questions.
[Request workflows](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/REQUEST_WORKFLOWS.md)
explain how the plan changes for a defect, small enhancement or larger feature.

## Choose what you need

A **profile** records your choices and the policy sources you accept.
A **pack** supplies the files, skills or checks for a capability.
Choose capabilities independently and add others later.

| I want to… | Capability | What it provides |
|---|---|---|
| Plan changes using team rules | `application-governance` | Agent guidance and request planning |
| Establish architecture standards | `architecture-contracts` | Editable documents, templates and schemas for the chosen project type and stack |
| Develop features from acceptance scenarios | `gherkin-delivery` | Gherkin guidance and project-specific planning skills |
| Evaluate model outputs | `llm-evaluation` | An exact-match check for supplied results and guidance on using it |

For example, a service with established architecture documents can start with
application governance alone. A new service can add architecture contracts
when the team wants templates. Review those documents before adopting them as policy.

Use `govkit pack list` to see the installed CLI’s catalog.
[Explore capability packs](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/CAPABILITY_PACKS.md)

## What changed in my project?

The spec-driven bundle records its settings in `.govkit/marker.json`.
For a profile-based installation, review these files instead.

| Location | Purpose |
|---|---|
| `.govkit/profile.yaml` | Your project’s accepted configuration |
| `.govkit/resolution.json` | How govkit resolved those selections |
| `.govkit/pack-lock.json` and `.govkit/packs/` | Pinned versions, ownership and local pack contents |
| Your agent’s skills directory | The standalone setup skill and any skills supplied by selected packs |
| `docs/` and `governance/` | Project documents and schemas when selected |

Review the diff, including new files. Commit the accepted policy, profile,
resolution, lock, pinned resources, installed pack skills and chosen project files
together so teammates can reproduce the setup. The standalone setup skill is
optional after installation.

## Where to go next

| Task | Guide |
|---|---|
| Inspect an unfamiliar repository without writing files | [Discovery](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/BROWNFIELD_DISCOVERY.md) |
| Bring your own profile or work without an agent | [Manual setup](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/CAPABILITY_ONBOARDING.md) |
| Review architecture and evaluation templates | [Architecture reference](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/ARCHITECTURE_REFERENCE.md) |
| Check a change against project requirements | [Change conformance](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/CHANGE_CONFORMANCE.md) |
| Introduce checks in GitHub Actions or Azure Pipelines | [CI integration](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/PIPELINE_GENERATION.md) |
| Review updates to installed resources | [Maintenance](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/MAINTENANCE_ASSESSMENT.md) |
| Look up a command or troubleshoot a failure | [Commands](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/COMMANDS.md) · [Troubleshooting](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/TROUBLESHOOTING.md) |

## Existing installations

**Already have a profile?** Ask the setup skill to review it. If you change
capabilities, review both previews before updating the installed packs.
[Change an accepted profile](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/DECLARATIVE_PROFILES.md#change-an-accepted-profile)

**Have a `.govkit/marker.json` or a flat `.govkit` file?** Your level-based
installation is still supported. Start with the
[migration preview and rollback guide](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/LEGACY_MIGRATION.md)
or keep using the [legacy installer](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/LEGACY_INSTALLATION.md).

<details>
<summary>Deprecation schedule for level-based installations</summary>

Deprecation starts at 1.0.0. Level-based commands remain supported throughout
1.x. Removal is planned no earlier than 2.0.0, after at least six months and
two minor releases, once profile equivalents are available.
Set `GOVKIT_NO_LEGACY_WARNING=1` to suppress the notice.
[Read the retirement policy](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/LEGACY_MIGRATION.md#deprecation-and-retirement-policy)

</details>

## Help and contributions

[Documentation index](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/README.md) · [Open an issue](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues) · [Contributing](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/CONTRIBUTING.md) · [Changelog](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/CHANGELOG.md)

Copyright 2026 Accelerated Innovation. Licensed under [Apache 2.0](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/LICENSE).
