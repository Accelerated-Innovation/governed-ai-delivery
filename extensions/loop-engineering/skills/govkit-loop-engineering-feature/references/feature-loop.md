# The round and the stop rules

## The commands of a round

```bash
<your test command>                       # must write JUnit XML
govkit evidence --target . --record
govkit conform --request <request file> --base <base> \
  --policy-target <policy checkout> --feature <name>
```

Add `--execute-check <id>` only for a check the person told you to execute.

Add `--baseline <tag>` only when the person named a baseline tag. Without it GovKit compares the feature's definition with the nearest `baseline/*` tag behind the current commit, when the repository has one. A repository with no such tag is not compared, and nothing changes for it.

Do not add `--json` in a loop. With it GovKit prints a `govkit.feature-verdict` document and prints no state line, and the stop rules below read the state line.

Run the three commands in this order, every round. The record ties the result files to the commit and the working tree. Any change after it makes the results stale, and stale results do not count. That includes a file you add for your own notes.

## Reading the answer

GovKit lists every reason. Each has a code. The state is decided in this order:

1. `escalate` when a reason is present that needs a person now.
2. `continue` when a reason is present that you can act on.
3. `escalate` when a reason is present that needs a person once you have nothing left to do.
4. `done` when there is no reason.

### Reasons you can act on

| Code | What to do |
|---|---|
| `result-failed` | Fix the implementation, then run the tests again |
| `result-missing` | Write or bind the missing test, or run the free evaluation, then record |
| `results-stale` | Run the tests again and record |
| `results-unrecorded` | Run `govkit evidence --target . --record` |
| `record-unusable` | Run the tests again and record |
| `check-failed` | Resolve the findings of the check that failed |

### Reasons that need a person now

`definition-changed`, `definition-not-baselined`, `protected-changed`, `result-error`, `evidence-unreadable`, `check-error`.

Stop at once. Do not try to undo the cause and run again without saying so: report what happened.

`definition-not-baselined` means the feature's scenarios or criteria differ from the baseline tag. GovKit lists up to 50 of them as added, revised or removed, and counts the rest. A new baseline is a person's step: never create, move or delete a tag to clear it.

### Reasons that need a person once you have nothing left to do

`result-skipped`, `result-owed`, `skips-unmarked`, `criteria-not-compared`, `no-scenarios`, `check-not-satisfied`, `evidence-inconclusive`.

While a reason you can act on is also present, the state is `continue`. Work on that one. When only these remain, the state is `escalate`.

## The stop rules

| Rule | When it applies |
|---|---|
| Done | Exit status 0 |
| Escalate | Exit status 3 |
| Could not start | Exit status 2 |
| No progress | The set of reason codes is the same as in the round before |
| Round limit | You have completed the stated number of rounds. The default is 10 |
| Nothing to change | The state is `continue` and there is nothing the reasons call for that you may do |

The first three rows are also printed as the state line: `Feature <name>: DONE`, `Feature <name>: ESCALATE`, and no state line at all when the run could not start. `Feature <name>: CONTINUE` is exit status 1.

Compare the codes, not the messages. Two rounds with `result-failed` are the same set even when another scenario failed.

Count a round each time you run `govkit conform --feature`. A round that only ran the tests and recorded, to clear `results-stale`, still counts.

### Nothing to change

Start every round with what the reasons call for. That is not always a change to a file: `results-stale` and `record-unusable` call for running the tests again and recording, and that round is allowed. A round that repeats the commands with nothing changed tells you nothing new, and its answer would count as no progress after only one real attempt.

Stop without running the round when:

- the only change that would clear a reason is one you must not make, such as an edit to the definition or to an existing test;
- the reasons contradict each other, so that no implementation clears them all;
- you cannot find what a reason asks for.

Write the line `Loop stopped: nothing to change`. Then say which of these it is, and name the scenarios or checks involved. A person decides what happens next.

The line matters. Whatever drives your loop may judge only what it can read, and it cannot check your reasoning. It can check that the line is there.

This rule applies after GovKit answered `continue`. It never applies before the first round. When the definition looks impossible before you start, implement what it supports, run the round and let GovKit report.

## What a done means

A local `done` shows that result files exist for the commit and the working tree, and that every required check passed on this machine. It is not proof that the tests ran, and it is not review or approval. CI runs the same command with its own results.
