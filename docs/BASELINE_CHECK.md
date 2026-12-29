# Baseline check

`govkit baseline check` compares each feature's definition in your working tree with the same feature at your repository's baseline tag. It reads files and Git. It writes nothing, creates no tag and opens no connection.

You do not need a Product Definition Graph to use it. A project with no `baseline/*` tag is unaffected by anything on this page, with one exception: when it reports verification results, [the agent says that a first baseline is needed](#what-an-agent-is-told).

## What a baseline is

A baseline is a Git tag named `baseline/<anything>`, for example `baseline/2026-12-10`. It marks the feature definitions a team agreed to build. A person creates it, after committing the definitions it is meant to hold:

```
git commit -m "Approved definitions"   # the tag holds only what is committed
git tag baseline/2026-12-10
git push origin baseline/2026-12-10
```

A tag made before the approved definitions were committed does not hold them, and the check reports drift. Do not put a second `baseline/*` tag on a commit that has one: the check then cannot choose and exits 2.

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
| No `baseline/*` tag is on this commit or an ancestor | Create a baseline tag, or fetch tags (`git fetch --tags`). In a shallow clone the message says so: fetch the full history (`git fetch --unshallow --tags`) |
| Several `baseline/*` tags are nearest | Two tags are on one commit, or on two sides of a merge. State one with `--baseline` |
| The stated baseline is not a tag | `--baseline` takes a tag name, not a branch or a commit hash |
| `--feature` matched no feature | The name is in neither the tree nor the baseline. The message lists the names that are |

## What an agent is told

The behavior-contract rule, the spec-planning and implementation-plan skills (backend and UI) and the level 4 and 5 entry instructions carry one section, identical for Claude Code, Codex and Copilot. It applies only when `git tag --list 'baseline/*'` prints a tag:

1. Show what planning changed in the definition files.
2. A definition change after the baseline needs a new baseline, which is a person's step. The agent never creates, moves or deletes a baseline tag, and never runs `govkit baseline publish` unless the person says so.
3. Run `govkit baseline check` before building. On exit 1 the agent stops and tells the person. Exit 0 is stated as what it is: no compared scenario or criterion differs.

There is one exception. When no tag is printed and `.govkit/profile.yaml` contains `publishing: true`, which `govkit apply --pdg` writes, the project reports results that cannot be counted yet. If the clone may lack tags, the agent asks the person to fetch them and looks again; if the fetch fails, it says it cannot tell. If there is still no tag and planning added or changed a definition, the agent tells the person that no baseline tag was found and that a person needs to tag the first one after the definitions are merged. The agent does not tag it. A project without that setting is told nothing.

In the behavior-contract rule the section has its own condition. The rule's opening says so, because the rest of that rule applies only to a project that uses a graph.

## Limits

- **It does not judge.** Any difference is drift. Whether an edit weakens a scenario is your call.
- **A change to `eval_criteria.yaml` revises every criterion in it.** A criterion's digest is its whole file's.
- **Data-form criteria are not compared.** They have no identifiers. A change to one leaves the check at exit 0.
- **A tag above `Feature:` is not compared.** It is in no scenario's digest, so a change to that line alone leaves the check at exit 0.
- **At most 50 identifiers are named for one feature.** The rest are counted. There is no JSON form yet.
- **The agent's own lookup is plain Git.** In a shallow clone `git tag --list` can print nothing for a project that has a baseline, and the agent then skips the section. Only in a project that reports results does it ask for the tags to be fetched first. The command itself says when the clone is shallow.
- **`nfrs.md` and `plan.md` are not compared.**
- **It is not a gate.** An equal answer says the definitions match the tag. It does not say that anyone reviewed the tag, or that tests ran.
- **Partly connected.** `govkit verification-run build` uses the same comparison against the nearest baseline tag, or the tag it is given, and exits 3 on drift. `govkit conform --feature` makes this comparison for its feature when the repository has a baseline tag ([change conformance](CHANGE_CONFORMANCE.md#the-definition-and-the-baseline-tag)). The `verification-run.yml` templates name no baseline: the build finds it this way.
- **Not verified.** No test shows that an agent follows the guidance.

To ask a Product Definition Graph to index the tag, see [baseline publish](BASELINE_PUBLISH.md).

See [ADR 0037](../plans/decisions/0037-baseline-derived-from-git.md).
