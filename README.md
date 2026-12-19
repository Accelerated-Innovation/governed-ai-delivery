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

### 1. Install govkit and the setup skill

Open a terminal in your project directory. It can be empty.
With a Python 3.11+ environment active, install the CLI and look for `setup`
in the list of commands.

```bash
pip install govkit
govkit --help
```

**If `setup` is missing**, try `pip install --upgrade govkit` and check again.
Guided setup needs **govkit 0.25.0 or newer**. If your package index still
offers an older release, or you prefer to work without an agent, follow the
[manual quickstart](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/CAPABILITY_ONBOARDING.md).

When `setup` is available, choose your agent. This example uses Codex.

```bash
govkit setup --agent codex
```

| Your agent | Use this option | Where the skill goes |
|---|---|---|
| Codex | `--agent codex` | `.agents/skills/govkit-setup/` |
| Claude Code | `--agent claude-code` | `.claude/skills/govkit-setup/` |
| GitHub Copilot | `--agent copilot` | `.github/skills/govkit-setup/` |

This adds one skill to the project. Add `--preview` to see the destination
without writing anything. If you work in a [monorepo](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/docs/MONOREPO_PATTERN.md),
start in the app or service you want to configure.

### 2. Ask your agent to set up the project

Open the same directory in your coding agent and send the prompt printed by the CLI.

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

### 3. Review the changes and verify

The agent shows the policy, requested capabilities, required checks and files
that would change. Review the preview before you approve installation.

To check the installed resources yourself, run this from the same directory.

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
