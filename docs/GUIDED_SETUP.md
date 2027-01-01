# Guided setup

Use this guide for a new project, an existing codebase or a review of an installed
profile. For a repository with a legacy marker, start with
[migration preview](LEGACY_MIGRATION.md).

## Choose between the CLI and the setup skill

**The CLI handles detection, configuration and installation.** If you want the
full spec-driven workflow, you can install it directly. The optional setup
skill helps you evaluate trade-offs, reuse team policy and review the proposal.
It calls the same CLI commands you can run yourself.

### Install the full bundle directly

Both pack presets require GovKit 0.27.0 or newer. Check `govkit --version`.
To upgrade the CLI, run `python -m pip install --upgrade govkit`.
GovKit 0.26.0 wrote a legacy marker when you chose `spec-driven`.
See [migration and rollback](LEGACY_MIGRATION.md) for existing installations.

Choose `spec-driven` for reviewed specifications or `genai` for the same
workflow plus model evaluation and guardrails. Preview from the project root.

```bash
govkit apply --agent codex --preset spec-driven --detect
```

A new project can be empty. In an existing project, inspect the detected
frameworks and CI. A language alone leaves the framework undecided. Run
`govkit stack list` to see compatible stacks. Use `--target apps/api`
throughout for a single component. Omit `--stack` for standalone UIs.
Use `spec-driven` for data. For GenAI APIs and CLIs the preview includes
`llm-application`. Add `--agent-architecture` only for applications running
governed skills on Claude Code, Codex or Copilot. Check roots with `govkit extension list --installed --target .`.

Remove `--detect` in a terminal to answer open questions, review the actual
files and confirm before writing. A fully specified, conflict-free command
accepts the preset defaults immediately. For example,

```bash
govkit apply --agent copilot --preset spec-driven --type ui-nextjs --ci azure
```

**Starter policy, revision 1.** Review behavior, Gherkin scenarios, measurable
constraints and architecture before coding. Plan the change, test it and
record evidence. Obtain team approval for decisions. Forecasts are advisory.
GenAI adds applicable model preflight and evaluation. Templates remain inactive.
The defaults authorize no external checks, publishing or access to credentials.
Use [manual selection](CAPABILITY_ONBOARDING.md) to agree on team policy sources,
custom pins or external checks. Detected files alone confer no approval.

**Approval in automation.** Supply all applicable choices with `--detect`.
Review the checks, file operations, preserved edits, versions and preview digest.
To accept a reviewed change, repeat that exact command with `--expected-digest`
and its digest in place of `--detect`. A stale digest, missing inputs or a
protected destination stops the install. Review a fresh preview. `--force`
cannot override this protection. A partial command needs an interactive terminal.

**PDG options.** Either preset accepts `--pdg` for reporting and
`--pdg-authority` for enforcement. Select independently or combine them.
Omitting flags retains existing settings. Review additions through the same
preview. Disabling a setting requires an explicit [profile change](DECLARATIVE_PROFILES.md#change-an-accepted-profile).
Keep protected CI enforcement in place while reviewing changes.

Verify with `govkit pack verify`, review `GOVKIT_SETUP_REVIEW.md` and run
`govkit calibrate --target .`. Inspect team files marked `left`. Run
`govkit validate` separately and [connect selected CI jobs](../ci/README.md#preset-templates-and-the-pdg).
No workflows are enabled by setup.

To check a change with `govkit conform --request`, or to use the Claude Code-only `loop-engineering`
pack, first add [an architecture contract and a conformance configuration](CHANGE_CONFORMANCE.md#what-a-preset-project-adds)
to the profile. On a preset project this needs GovKit 0.28.1 or newer.

## Install one skill

Use the same Python 3.11+ environment and CLI as above.
From the directory you want to configure, choose **one** agent.

```bash
govkit setup --help
```

| Agent | Run from the project root | Expected file |
|---|---|---|
| Claude Code | `govkit setup --agent claude-code` | `.claude/skills/govkit-setup/SKILL.md` |
| GitHub Copilot | `govkit setup --agent copilot` | `.github/skills/govkit-setup/SKILL.md` |
| Codex | `govkit setup --agent codex` | `.agents/skills/govkit-setup/SKILL.md` |
| [Devin](#devin) | `govkit setup --agent devin` | `.agents/skills/govkit-setup/SKILL.md` |
| Grok Build (formerly Cursor), desktop app only | `govkit setup --agent grok-build` | `.agents/skills/govkit-setup/SKILL.md` |

Append `--preview` to inspect the destination without writing. To choose a
component from a parent directory, use `--target apps/api` and then open
`apps/api` in your agent. The directory must exist and can be empty.
See the [monorepo example](MONOREPO_PATTERN.md).

If you installed an earlier skill, [refresh the project copy](#refresh-or-remove-the-setup-skill)
to add preset guidance. You can also use [manual setup](CAPABILITY_ONBOARDING.md)
to select individual packs.

The command installs the skill from the local Python package. In a project
without a legacy marker it records the skill in `.govkit/installation.json`.
Keep that receipt with the project. It distinguishes files GovKit created
from files already present. Setup alone leaves the profile and packs
unconfigured. It leaves project policy, agent instructions, code and CI alone.
It needs no existing govkit profile, Git history or network connection.

For a trial with Devin or Grok Build, use the [sample planning exercise](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/plans/MILESTONE_1_DEVIN_GROK_BUILD_PLAN.md#live-planning-pilots).
Check that the agent loads the intended skill and preserves the acceptance
criteria. Repeat validation on the final code in independent CI. A successful
planning check covers only the files as they existed at that step.

### Devin

Check that `govkit list` includes `devin`. Choose a single agent for each project root.
Devin, Codex and Grok Build share `AGENTS.md` and `.agents/skills/`. In a manual
profile set `integrations.agent` to `devin`. For an existing level-based install,
review [migration and rollback](LEGACY_MIGRATION.md) under its original agent.

For guided setup, run `govkit setup --agent devin`. Make the reviewed files
available in a [connected repository](https://docs.devin.ai/integrations/gh).
In a fresh session, select that repository and type `@skills:govkit-setup`
even if the [skill picker](https://docs.devin.ai/product-guides/skills) has no match.
Look for `User invoked skill: govkit-setup` in the activity trace. If you cannot
confirm invocation, use the CLI directly.
For example, review the FastAPI preview before applying the same choices.

```bash
govkit apply --agent devin --preset spec-driven --type api --stack python-fastapi --ci github --detect
govkit apply --agent devin --preset spec-driven --type api --stack python-fastapi --ci github
govkit pack verify
```

Use `--preset genai` for GenAI delivery on supported project types. Omit
`--level` and `--agent-architecture`. The `skill-oriented-agent-architecture`
and `loop-engineering` packs exclude Devin. Check eligibility with `govkit pack list`.

**Check discovery before use.** In the [connected trial](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/plans/MILESTONE_1_DEVIN_GROK_BUILD_PLAN.md#connected-devin-discovery),
Devin invoked a manual test skill by name both at the repository root and
with only `apps/api/.agents/skills/` installed. The picker showed neither copy.
Verify each delivery skill in your project, especially if several components
share a skill name.

Check the activity trace for the project and nested [rules](https://docs.devin.ai/onboard-devin/agents-md)
that apply to the target file. Native edits loaded both in the trial. A Python
edit showed neither. Before scripted changes, have Devin read any missing
`AGENTS.md` files and confirm the applicable instructions. GovKit tests fresh
generated rules against a 16 KiB budget per file. Review longer team files and
shared context limits separately.

**Keep approval independent.** Require GovKit checks in CI before merging.
A Devin completion report cannot establish that the checks passed. Give Devin
credentials that cannot approve scope, tag baselines or change gates. Keep Devin
out of `governance/approval_policy.yaml`. Disable [Devin Review Autoapprover](https://docs.devin.ai/work-with-devin/devin-review#autoapprover)
during trials and limit access to the disposable repository. Check the saved
GitHub App selection and Devin's repository list before sharing private work.
Resolve any discrepancies with the administrator first.

### Grok Build desktop

Open the [Agents Window](https://docs.grok.com/build/agents-window/skills.md) at the project root.
Check that `govkit list` includes `grok-build`. The Terminal UI is unverified.
Use `--agent grok-build` or the CLI shortcut `--agent cursor`. In a profile, always use
`integrations.agent: grok-build`. Codex and Devin share these paths, so keep one agent per root.

For guided setup, run the setup command above and invoke `/govkit-setup`. For a
direct FastAPI install, review the preview before applying the same choices.

```bash
govkit apply --agent grok-build --preset spec-driven --type api --stack python-fastapi --ci github --detect
govkit apply --agent grok-build --preset spec-driven --type api --stack python-fastapi --ci github
govkit pack verify
```

Both `spec-driven` and `genai` work with the normal project-type restrictions.
Manual profiles and packs are also supported. Omit `--level`. The
`skill-oriented-agent-architecture` pack behind `--agent-architecture` and the
Claude Code-only `loop-engineering` pack both exclude Grok Build. Check each
pack's supported agents with `govkit pack list`. To change an existing legacy
installation, first review [migration and rollback](LEGACY_MIGRATION.md) under
its original agent.

Check the root and [nested instructions](https://docs.grok.com/build/agents-window/rules.md)
in your Git workspace. The [desktop trials](https://github.com/Accelerated-Innovation/governed-ai-delivery/blob/main/plans/MILESTONE_1_DEVIN_GROK_BUILD_PLAN.md#grok-build-desktop-pilot)
found nested instructions in Git but missed them in plain folders. If a rule is
missing, have the agent read the applicable `AGENTS.md` files before editing.
Verify which copy runs if a skill in `.agents/skills/` also exists under `.claude/skills/`,
`.codex/skills/` or `.cursor/skills/`. GovKit warns about matching project paths and
leaves those copies alone. Use `/govkit-spec-planning my_feature` to plan a feature.

Before granting repository access, require independent GovKit checks in CI.
An agent's completion message cannot establish that the checks passed. Give
Grok Build a credential that cannot approve scope, tag baselines or change gates.
Keep it out of `governance/approval_policy.yaml`. Disable automatic approvals in
[PR Routing & Approval](https://docs.grok.com/build/agents-window/approval-agents)
during trials.

## Review a proposal with the skill

Ask the agent to use `govkit-setup` to configure the project and show you the
changes first. To explore without installing packs, ask for a proposal only.

Ask the agent to preview `--preset spec-driven` or `--preset genai`.
The agent asks about reporting and authority separately, shows the exact
CLI preview, waits for approval and passes the approved digest to `govkit apply`.
It checks the installed packs and identifies the remaining CI steps.

If you want to choose individual capabilities, the conversation follows the
profile and pack steps below.

1. **Inspect.** The agent runs `govkit discover` and reports what it found.
   Empty results and `install_ready: false` are normal before a profile exists.
2. **Choose the rules.** In an empty project, describe a first use case and
   how you’ll judge the work. The agent can draft a policy in chat. In an
   existing project, identify authoritative sources and any mandatory checks.
   For example, your current contribution guide can serve as the policy source.
3. **Select capabilities.** For guidance and request planning, try
   `application-governance`. Add `architecture-contracts` if you want editable
   templates or `gherkin-delivery` for scenario-based planning. Project type
   determines which planning skills are available. Confirm the stack if you
   need stack-specific documents. `llm-evaluation` adds a required check.
4. **Review before writing.** Inspect the proposed profile, pack versions,
   mandatory checks, files to create or change and any skipped paths. Review
   the exact text of any new policy file separately. Decline to keep your
   project as it was after installing the setup skill.
5. **Apply and verify.** After approval, the agent saves the profile, installs
   packs and runs `govkit pack verify`. A project file marked `left` remains
   yours. Check its contents. A verified lock does not mean your tests ran.

Ask the agent to summarize the diff and outstanding checks. Review new files as
well as tracked changes. Commit the agreed policy, profile, resolution, lock,
pinned pack resources and native pack skills together. See
[ownership and portability](CAPABILITY_PACKS.md#portable-resources-and-ownership).

## Try the installed skills

Product can [create and refine a feature in Claude Code](DELIVERY_WORKFLOWS.md#bring-a-reviewed-feature)
without the CLI or a discovery service. Bring the reviewed package into the project before architecture
preflight. For engineering scope and check selection see [request planning](REQUEST_WORKFLOWS.md).

## Return to an existing installation

If only `.govkit/retained-templates.json` remains, the installation is inactive.
[Finish cleanup or forget the retained templates](UNAPPLY.md#clean-up-later)
before reinstalling. If `.govkit-unapply-recovery.json` exists, stop and
[reconcile the interrupted removal](UNAPPLY.md#recover-an-interrupted-removal).

For an active installation, run `govkit pack verify` before requesting changes. If you want a new capability,
ask the agent to show the smallest [profile change](DECLARATIVE_PROFILES.md#change-an-accepted-profile)
and the proposed pack operations. Review them before editing the accepted profile.

Use `govkit upgrade --target .` to refresh an accepted preset. Calibration
records team decisions separately from the lock. Legacy installations keep
their [own upgrade and migration path](LEGACY_MIGRATION.md).

## Troubleshooting

| Symptom | What to do |
|---|---|
| `setup` is unknown | Check `govkit --version` and `govkit setup --help` in the agent’s environment. Older development wheels can report 0.25.0 without the command. Use the [manual route](CAPABILITY_ONBOARDING.md) if the release is unavailable. |
| The agent cannot find the skill | Check the project root and expected file above. Start a fresh session there, name the skill explicitly and check whether the client allows project skills. |
| The client blocks discovery | Review the requested read-only commands individually. Run `govkit discover --target . --json` yourself or follow [manual setup](CAPABILITY_ONBOARDING.md). |
| Setup reports a conflict | Compare the existing directory with a preview in an empty project. Back up your copy outside the skills directory before reinstalling. Setup has no force option. |
| Setup cannot create a hard link | Choose a local filesystem that supports hard links or use manual setup. Linked destinations are refused. |
| A preview shows a protected path or missing check | Reconcile ownership or provide the required check’s trusted provider. Keep the lock and mandatory checks intact. |
| A run stopped after profile apply | Inspect `govkit profile preview` and `govkit pack preview`. If the profile is current and the lock is absent, review the operations, run `govkit pack apply` and verify. |
| Verification fails | Inspect the named paths. Restore the reviewed lock and resources together or reconcile changed files before previewing another update. |

For Windows installation paths and validation errors, see [troubleshooting](TROUBLESHOOTING.md).

## Refresh or remove the setup skill

Updating the Python CLI leaves project copies unchanged. Repeating setup with
identical files leaves their timestamps intact. For Claude Code, start with
`govkit setup --agent claude-code --preview`. On conflict, compare your copy
with a fresh installation in a temporary project. With the owner's approval,
move the entire old directory outside the skills path and keep it as a backup.
Preview again, then run `govkit setup --agent claude-code`. Review the diff
and installation history and reconcile local edits before using the new copy.
Use the same agent and target as the original installation.

With GovKit 0.28.0 or newer, run `govkit unapply` from the project
where you installed only the skill.
Review the verified skill and receipt, then use `govkit unapply --execute`.
Keep any pre-existing or changed skill for review.

**With a profile or packs, this removes the whole installation.** If you
only want to retire the setup skill, leave the packs in place and review the
individual skill file with your team. [Review scope and ownership](UNAPPLY.md)
before changing shared agent files.
