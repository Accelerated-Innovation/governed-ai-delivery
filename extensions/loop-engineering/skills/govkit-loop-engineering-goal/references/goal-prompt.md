# The inputs and the prompt

## Read the feature first

Read `features/<name>/`. Tell the person what you found before you propose anything.

| What you find | What it means for the loop |
|---|---|
| No `acceptance.feature`, or one with no scenario | GovKit reports `no-scenarios`. The loop cannot reach done |
| A criterion in `eval_criteria.yaml` whose `execution_class` is `paid` or `human` | GovKit reports `result-owed` until a person supplies the result. The loop ends at escalate |
| Criteria that GovKit does not compare | GovKit reports `criteria-not-compared`. The loop ends at escalate |
| Scenarios that already have tests | The loop must not edit those tests |

These are forecasts from reading the files. GovKit's answer decides.

## The inputs

| Input | Where a proposal may come from |
|---|---|
| Feature name | The directory the person named |
| Request file | A request file in the project that names this work. `govkit request template` prints a starting point for the person to fill in |
| Base commit | The commit the work starts from: the merge base with the default branch, or the current commit when no work has started. Give the full commit, not a branch name |
| Baseline tag | Only a tag the person names. Never propose one. Without it GovKit compares the definition with the nearest `baseline/*` tag, when the repository has one |
| Policy checkout | A path the project's instructions or its CI configuration name. It is a separate checkout the loop does not edit. Never propose the working tree |
| Test command | The project's instructions, its CI configuration or its build file. It must write JUnit XML. If the command you found does not, say so and propose the change as a proposal |
| Checks to execute | `govkit request plan <request file> --target <policy checkout>` lists the required checks. The person names the ones the loop may execute |
| Round limit | 10, unless the person states another number |
| Run record | Only a path the person states, outside the working tree. Never propose one. Without it the loop writes no record |

Show the proposals together, each with its source, and ask the person to confirm or correct each one.

## A first answer, before any change

Ask the person whether you may run the confirmed `govkit conform ... --feature <name>` command once, with nothing changed and without `--json`. The command writes no file itself. It executes only the checks the person named. A named check runs its command in the working tree and can write files, so tell the person which checks the run would execute.

| The first answer | What to tell the person |
|---|---|
| `Feature <name>: CONTINUE`, and every reason is one the agent can act on | The loop can start |
| A reason that needs a person, such as `check-not-satisfied` | A loop cannot clear it. Settle it first. Often the accepted policy does not cover a path the loop will change, or a required check was not named for execution |
| No `Feature <name>:` line | The run could not start. Report the message. An input is wrong |

The reasons the agent can act on are listed in the feature loop skill.

## The prompt

Fill in the confirmed values. Keep every stop rule.

```
Follow the govkit-loop-engineering-feature skill for feature <name>.
Stop when the last `govkit conform --feature` run in this conversation
printed `Feature <name>: DONE`,
or printed `Feature <name>: ESCALATE`,
or printed no `Feature <name>:` line (it could not start),
or two rounds in a row gave the same reason codes,
or your last message holds the line `Loop stopped: nothing to change` (the line is enough; a person judges the reason),
or <round limit> rounds have run. Then report as the skill says.

What the person starting the loop states:
- Feature: <name>
- Request file: <request file>
- Base commit: <full commit>
- Accepted policy checkout: <policy checkout>
- Test command: <test command>
- Record command: govkit evidence --target . --record
- Conform command: govkit conform --request <request file> --target . --policy-target <policy checkout> --base <full commit> --feature <name>
- Baseline tag: <tag the person named, or none>
- Checks the loop may execute: <check ids, or none>
- Round limit: <round limit>
- Run record: <path outside the working tree, or none>
```

Add `--execute-check <id>` to the conform command for each check the person named, and no other.

Add `--baseline <tag>` to the conform command only when the person named a baseline tag.

The stop condition names the line GovKit prints, not the exit status. An agent cannot always show an exit status, and the line is always in the output.

## What the prompt is not

It is a draft the person starts. It is not a plan the project accepted, and a loop that ends in done is not review, approval or a gate.
