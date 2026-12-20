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

The preset requires govkit 0.26.0 or newer. Check `govkit --version` and
upgrade with `python -m pip install --upgrade "govkit>=0.26.0"` if needed.
On 0.25.0, use the [equivalent Level 4 command](LEGACY_INSTALLATION.md#choose-your-options).
To preview the preset, run this from your project root.

```bash
govkit apply --agent codex --preset spec-driven --detect
```

This previews configuration only. Remove `--detect` in a terminal to answer
questions and confirm the result. A new project can be empty. In a populated
project, the CLI looks for frameworks and CI files. A language alone leaves
the stack open. When multiple frameworks or CI providers match, choose the
applicable one. Run `govkit stack list` to see the bundled stacks.

Use `--target apps/api` to scope both detection and installation. When you
supply `--type`, `--ci` and any applicable `--stack`, the command installs
immediately. These flags override detection and are required for automation.
For a standalone UI the type specifies the framework.

```bash
govkit apply --agent copilot --preset spec-driven --type ui-nextjs --ci azure
```

Review `GOVKIT_SETUP_REVIEW.md` in the target, then
[calibrate the installation](LEGACY_INSTALLATION.md#3-calibrate-the-defaults-to-your-repo).
This path creates `.govkit/marker.json`, feature scaffolding support and CI
templates. Wire the templates into your pipeline separately. Use `govkit upgrade`
for an existing bundle. For a project with an accepted profile, use the
[profile update workflow](DECLARATIVE_PROFILES.md#change-an-accepted-profile).

## Install one skill

Use Python 3.11+ in an active development environment. The setup skill has
supported profiles and packs since 0.25.0. Use 0.26.0 or newer for preset
guidance. From the directory you want to configure, install govkit and
choose **one** agent.

```bash
python -m pip install --upgrade "govkit>=0.26.0"
govkit setup --help
```

| Agent | Run from the project root | Expected file |
|---|---|---|
| Claude Code | `govkit setup --agent claude-code` | `.claude/skills/govkit-setup/SKILL.md` |
| GitHub Copilot | `govkit setup --agent copilot` | `.github/skills/govkit-setup/SKILL.md` |
| Codex | `govkit setup --agent codex` | `.agents/skills/govkit-setup/SKILL.md` |

Append `--preview` to inspect the destination without writing. To choose a
component from a parent directory, use `--target apps/api` and then open
`apps/api` in your agent. The directory must exist and can be empty.
See the [monorepo example](MONOREPO_PATTERN.md).

If you installed the skill with 0.25.0, [refresh the project copy](#refresh-or-remove-the-setup-skill)
to add preset guidance. You can also use [manual setup](CAPABILITY_ONBOARDING.md)
to select individual packs.

The command installs the skill from the local Python package. It leaves
project policy, agent instruction files, application code and CI alone.
It needs no existing govkit profile, Git history or network connection.

## Review a proposal with the skill

Ask the agent to use `govkit-setup` to configure the project and show you the
changes first. To explore without installing packs, ask for a proposal only.

If you want the full bundle, ask the agent to preview `--preset spec-driven`.
After approval it delegates to `govkit apply` and hands off to calibration.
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

When the application governance pack is installed, try one of these requests.

- **New orders API** — “Use govkit-request-planning to propose acceptance criteria
  for creating an order. Ask me about the payload and public contract.”
- **Existing service** — “Use govkit-request-planning to handle an empty name
  in the greeting function. Preserve the API and propose a regression test.”

The first result can include open decisions. Confirm intent before implementation.
See [request planning](REQUEST_WORKFLOWS.md).

## Return to an existing installation

Run `govkit pack verify` before requesting changes. If you want a new capability,
ask the agent to show the smallest [profile change](DECLARATIVE_PROFILES.md#change-an-accepted-profile)
and the proposed pack operations. Review them before editing the accepted profile.

For planning skills that need additional context, `govkit calibrate --target .`
writes `.govkit/skill_context.yaml` from the profile in a marker-free project.
This is optional. With a legacy marker, calibration uses the legacy review process.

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
identical files leaves their timestamps intact. To refresh a different copy,
compare it with a fresh installation in a temporary directory, move the original
outside the skill search path, then rerun the command in the intended project.

To remove the standalone skill, review the corresponding `govkit-setup/` directory
above and remove only that directory when it contains no work you need to keep.
It is separate from the pack lock. The profile, pinned packs and other skills stay
installed. A teammate can reinstall the standalone skill at any time.
