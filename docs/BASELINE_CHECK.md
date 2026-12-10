# Baseline check

`govkit baseline check` compares each feature's definition in your working tree with the same feature at your repository's baseline tag. It reads files and Git. It writes nothing, creates no tag and opens no connection.

You do not need a Product Definition Graph to use it. A project with no `baseline/*` tag is unaffected by anything on this page.

## What a baseline is

A baseline is a Git tag named `baseline/<anything>`, for example `baseline/2026-12-10`. It marks the feature definitions a team agreed to build. A person creates it:

```
git tag baseline/2026-12-10
git push origin baseline/2026-12-10
```

GovKit never creates, moves or deletes a tag.

**The current baseline is the nearest `baseline/*` tag behind the commit you are on.** "Nearest" follows Git's history, not the tag's name or date. You do not store its name anywhere.

## Run it

```
govkit baseline check
govkit baseline check --feature claims
govkit baseline check --baseline baseline/2026-12-01
govkit baseline check --digest-contract 1
```

| Option | Meaning |
|---|---|
| `--target DIR` | The repository. Default: the current directory |
| `--feature NAME` | Check only this feature. Repeat for several. Default: every feature |
| `--baseline TAG` | Compare with this tag in place of the nearest one. It must be a tag |
| `--digest-contract VERSION` | The revision digest contract version to compare under, 1 or 2. Default 2 |

| Exit | Meaning |
|---|---|
| 0 | Every selected feature equals its baseline |
| 1 | At least one differs |
| 2 | The check could not start. This is not a pass |

## What it compares

For each feature under `features/`, two files: `acceptance.feature` and `eval_criteria.yaml`. Starter features and hidden directories are left out. The working tree is compared, so an edit shows before you commit it.

Each scenario and criterion is matched by identifier:

| Code | Meaning |
|---|---|
| `added` | In the tree and not at the baseline. A feature that is new since the baseline is all `added` |
| `revised` | In both, with a different revision digest |
| `removed` | At the baseline and not in the tree |
| `unreadable` | A definition in the tree is a link, is not a regular file, is over 1 MiB or cannot be read |
| `baseline-unreadable` | The same, for the file at the tag |

The output names identifiers and codes only:

```
Baseline baseline/2026-12-10 (commit 3f2a9c1d77b0): 2 feature(s) compared, 1 differs.
  claims: 1 added, 1 revised
    added    claims#scenario:a-later-one
    revised  claims#scenario:a-claim-is-paid
Compared under revision digest contract version 2.
A definition that changed after the baseline needs a new baseline. A person tags it; GovKit creates no tag.
```

The tag, commit and identifiers above are examples.

## When the check cannot start

| Message says | What to do |
|---|---|
| No `baseline/*` tag is on this commit or an ancestor | Create a baseline tag, or fetch tags (`git fetch --tags`). A shallow clone may not hold the tag |
| Several `baseline/*` tags are nearest | Two tags are on one commit, or on two sides of a merge. State one with `--baseline` |
| The stated baseline is not a tag | `--baseline` takes a tag name, not a branch or a commit hash |
| `--feature` matched no feature | The name is in neither the tree nor the baseline. The message lists the names that are |

## What an agent is told

The behavior-contract rule, the spec-planning and implementation-plan skills (backend and UI) and the level 4 and 5 entry instructions carry one section, identical for Claude Code, Codex and Copilot. It applies only when `git tag --list 'baseline/*'` prints a tag:

1. Show what planning changed in the definition files.
2. A definition change after the baseline needs a new baseline, which is a person's step. The agent never creates, moves or deletes a baseline tag.
3. Run `govkit baseline check` before building. On exit 1 the agent stops and tells the person.

## Limits

- **It does not judge.** Any difference is drift. Whether an edit weakens a scenario is your call.
- **A change to `eval_criteria.yaml` revises every criterion in it.** A criterion's digest is its whole file's.
- **Data-form criteria are not compared.** They have no identifiers.
- **`nfrs.md` and `plan.md` are not compared.**
- **It is not a gate.** An equal answer says the definitions match the tag. It does not say that anyone reviewed the tag, or that tests ran.
- **Not yet connected.** `govkit verification-run build` and `govkit conform --feature` do not use this check yet (#306, #307), and the pipeline templates still read `GOVKIT_BASELINE_TAG` (#312).
- **Not verified.** No test shows that an agent follows the guidance.

See [ADR 0037](../plans/decisions/0037-baseline-derived-from-git.md).
