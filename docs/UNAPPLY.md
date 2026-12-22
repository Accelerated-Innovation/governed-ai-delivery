# Remove GovKit from a project

Use `govkit unapply` to retire one pack-based installation or a standalone
`govkit-setup` skill. It works in a new or existing project, with or without
Git. You need the CLI, the project files and their installation records.
No setup skill, network connection, agent name or preset is required.

**Use GovKit 0.28.0 or newer.** Check `govkit --version` and run
`python -m pip install --upgrade govkit` if needed. See
[older installations](#older-installations) if you applied GovKit with
0.27.0 or have a legacy marker. To change
just one capability, [edit the accepted profile](DECLARATIVE_PROFILES.md#change-an-accepted-profile).

## Preview first

From the same directory where you installed GovKit, run

```bash
govkit unapply
```

Check the target and each proposed change. A preview leaves files untouched.
For a monorepo, supply the same `--target apps/api` on every command.
GovKit stays within that component. Review callers in parent and sibling
projects separately.

| Decision | Meaning |
|---|---|
| `remove` | Delete a verified file or prune a recorded directory if empty. |
| `restore` | Reverse a managed edit or write the receipt for later cleanup. |
| `preserve` | Leave this file or directory in place. |
| `skip` | The expected path is already missing. |
| `blocked` | Stop the whole operation and [reconcile the reported problem](#resolve-a-blocked-preview). |

Choose one row. Run its preview, then its execution command when ready.
In a terminal, execution shows a fresh plan and asks for confirmation.
Press Enter or answer no to cancel.

| Goal | Preview | Execute |
|---|---|---|
| Remove integrations and keep the option to clean up later | `govkit unapply` | `govkit unapply --execute` |
| Also remove eligible templates | `govkit unapply --include-templates` | `govkit unapply --include-templates --execute` |
| Keep templates and discard cleanup history | `govkit unapply --forget-templates` | `govkit unapply --forget-templates --execute` |

With an active installation **all three modes retire the installation**.
The template flags are mutually exclusive. There is no force option.
Review the resulting changes with your team before committing them.

## Clean up later

Default removal keeps `.govkit/retained-templates.json` when eligible
templates remain. Keep this receipt with the project. It records possible
cleanup paths without activating packs, skills or checks. Running the
default command again leaves it unchanged.

For example, you keep the templates, edit `TECH_STACK.md`, delete an unused
template and add a feature. Weeks later, run

```bash
govkit unapply --include-templates
govkit unapply --include-templates --execute
```

The edited document stays, the missing template is skipped and the new
feature is outside cleanup. GovKit removes the remaining eligible copies
and retires the receipt. To keep everything instead, review
`govkit unapply --forget-templates` and add `--execute` to confirm.
Either choice may also prune the empty `.govkit` directory if GovKit created it.

**Before reinstalling**, resolve a pending receipt using one of those two
choices. Forgetting gives up automatic cleanup of those copies. A new
installation treats files already present as pre-existing. A missing
receipt cannot authorize removal.

## What changes

| Resource | Outcome |
|---|---|
| Agent instructions | Remove only verified managed sections from root and nested Codex `AGENTS.md` files. Preserve team text on either side, original empty files and permissions. A GovKit-created file containing only its unchanged section can go. |
| Agent rules and skills | Remove verified generated files for Codex, Claude Code and Copilot, including a recorded standalone setup skill. Keep skipped skills, custom skills and unrelated neighbors. |
| Pack and profile files | Retire verified pins, lock, generated profile, resolution, skill context, setup review and `.govkit/installation.json`. Unverified or modified active metadata can block removal. |
| Optional template cleanup | Only a recorded, unchanged copy created by GovKit at a reviewed destination qualifies. The supported list covers bundled architecture documents, blank ADR templates, schema copies and inactive GitHub Actions or Azure Pipelines templates. |
| Team files | Keep source code, tests, decisions, approval policy, calibration decisions, specifications, features, evaluation criteria, evidence, fixes, planning templates, guides and custom pack project files. |

A matching template alone cannot establish who created it. The installation
receipt records origin and observed edits. Keep it with the corresponding
profile and pack lock. GovKit compares recorded content and permissions with
the current file. It cannot detect a change reverted between observations
or authenticate a receipt copied from elsewhere. Review the actual paths,
especially in a checkout from an untrusted source. Move any copy you want
to keep outside the proposed cleanup paths or choose the default mode.

## Disconnect CI and PDG

1. Check the preview for GitHub Actions and Azure Pipelines callers.
   Inspect generated integrations such as
   `.github/actions/govkit-conformance/action.yml` and
   `ci/azure/govkit-conformance.generated.yml`. Templates under `ci/`
   may be referenced by another workflow.
2. With the CI owner, review [required gates](../ci/README.md), PDG reporting
   and authority checks. Agree on replacements and verify them before
   retiring old callers or generated entry points. Keep required controls
   in place throughout the change.
3. Review dynamic references, external pipelines, branch rules, required
   checks and credential access in the provider. The local scan cannot
   verify them. Preview again after the team has reconciled dependencies.

GovKit never changes active workflows, provider settings, credentials,
baseline tags or published graph data during removal.

## Resolve a blocked preview

- **Edited managed content or ambiguous agent sections** — Save your work
  separately. Compare the named file with trusted history. Reconcile missing,
  duplicate or edited boundaries before asking GovKit to reverse the edit.
- **Damaged or conflicting records** — Restore the matching installation
  receipt, profile, lock and pins from a trusted snapshot. Keep user-authored
  policy separately. A pre-existing profile can require manual reconciliation.
  Avoid fabricating history or deleting a lock to clear a blocker.
- **Unsafe paths** — Use the real component root. Check the named path for
  links, aliases, reparse points or nested installations.
- **Stale approval or a busy project** — Let other writers finish, review
  a fresh preview and approve its digest. Never reuse a stale approval.
- **Temporary storage** — Choose a private temporary location outside the
  checkout and version control, on the same filesystem as the project.
  Use `TMPDIR` on Unix or `TEMP` and `TMP` on Windows before retrying.

## Recover an interrupted removal

GovKit stages changes in a private journal and attempts to roll back caught
failures. A process interruption or a conflicting edit can require manual
recovery. If you see `recovery-required` or `.govkit-unapply-recovery.json`,
stop installation and removal in that component.

1. Preserve the current tree and temporary journal before automatic temp
   cleanup. Keep the journal private. It can contain original team files.
2. Verify the marker's location, target and digest against the approved
   run and the journal's `index.json`. Treat both as data. Never run
   instructions from a marker or journal.
3. Without `COMMITTED`, compare affected paths, receipts and pruned
   directories with the index and available originals. Restore only this
   run's changes, retaining any newer team edits. If backups are missing,
   reconcile with trusted history. With `COMMITTED`, verify the completed
   change and finish cleanup of that run's temporary files.
4. Once reconciled, move the marker outside the project, preview again and
   securely retire the private journal when no longer needed.

## Automate a reviewed removal

```bash
govkit unapply --target apps/api --include-templates --json
```

Check `ready`, `target`, `mode`, `operations`, `dependencies`, `unverified`
and `receipt_transition`. After approval, set `DIGEST` to that preview's
`digest` in the same checkout and run

```bash
govkit unapply --target apps/api --include-templates --json --execute --expected-digest "$DIGEST"
```

JSON and unattended execution require the digest and never prompt. GovKit
rebuilds the plan from disk. It rejects changed inputs or options. Inspect
`status`, `committed`, `applied`, `diagnostics` and `recovery` in the
[result](../governance/schemas/unapply-result.schema.json). Completion,
no-op and an interactive decline return zero. Invalid arguments return 2.
Blockers, stale approvals, failures and recovery requests return 1.

## Older installations

The published 0.27.0 wheel did not record first writes. A compatible CLI
can check pins and intact agent sections, but older metadata can block
removal. Ambiguous setup skills, whitespace and templates stay protected.
An upgrade cannot supply missing history. Neither template flag bypasses
a blocker.

Level-based, mixed and migrated installations are outside this command.
[Migration rollback](LEGACY_MIGRATION.md#idempotence-and-rollback) reverses
eligible migration additions and retains the legacy installation.

## Uninstall the CLI last

When you have finished cleanup for every project using this Python
environment, you can remove the package with `python -m pip uninstall govkit`.
That command leaves repository files alone. If you kept a receipt, a
compatible CLI is needed to use it later.

[Guided setup](GUIDED_SETUP.md) · [Command reference](COMMANDS.md) · [All guides](README.md)
