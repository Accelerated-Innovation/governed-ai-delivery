---
name: govkit-loop-engineering-maintenance
description: Run one read-only maintenance pass over a project's GovKit state and report it, or write the prompt a person gives to a trigger of their own.
---

# Maintenance pass

One pass reads the project's GovKit state and reports it. It changes nothing. A person decides what to do with each finding.

A person may run a pass again on a trigger of their own, such as a timer. You never create that trigger. GovKit does not start, schedule or re-prompt an agent, and neither do you.

Read [the pass and its prompt](references/maintenance-pass.md) before you begin. In Claude Code, also read [a pass on a trigger in Claude Code](references/claude-code.md).

## Two uses

- **A person asks for the prompt.** Follow "Write the prompt" below. You run no pass.
- **You were started with that prompt.** Follow "Run one pass" below. You write no prompt.

## Write the prompt

1. Propose each input a pass needs, with where you found it.
2. Ask the person to confirm or correct every proposal.
3. Show the prompt in the conversation, in one block the person can copy.
4. Tell the person what they must allow before a run with no person: the two `govkit` commands, and nothing that writes.

Put a value in the prompt only after the person confirmed it. Do not make up a path. Never propose a discovery baseline: a baseline is a record the person reviewed, and only they can name it.

## Run one pass

1. **Assess.** Run the assess command as the prompt states it. Note each dimension with its state, and each recommendation with its action and identifier, as GovKit printed them.
2. **Read the features.** For each feature the prompt names, run the evidence command and note the outcome GovKit printed. Leave out a directory whose name starts with `starter_` or with a dot: it is not a feature. Do not run the tests first.
3. **Report and finish.** Give the report below, then write one finish line.

## Finish lines

Write the line for the rule that applied, on a line of its own, as the last line of your last message.

- `Maintenance pass finished: nothing to report`: every dimension printed `pass` or `not-applicable`, GovKit printed no recommendation, and every feature printed `PASS`.
- `Maintenance pass finished: findings for a person`: every command ran, and anything else was printed.
- `Maintenance pass finished: could not finish`: a command could not run, or printed no answer. Report what did run.

A state of `unknown` is a finding. It is never nothing to report.

## What you must not do

- Do not change, create or delete a file in the project. Do not write the report to a file.
- Do not commit, push, open a pull request or open an issue.
- Do not run the tests, and do not run `govkit evidence --record`. A pass reports results that are no longer current. It does not renew them.
- Do not run `govkit maintain refresh` or `govkit maintain preview`, and do not run `govkit conform`.
- Do not start a feature loop or a pull request loop, even when a feature could be fixed.
- Do not start another pass, and do not create, change or remove a trigger. The trigger is the person's.
- Do not write the prompt to a file.
- Do not call a pass with nothing to report a review, an approval or a gate.

## What you report

- Each dimension and its state, as printed.
- Each recommendation: its action and its identifier, as printed.
- Each feature and its outcome, as printed. Name the features that did not print `PASS`.
- Any command that could not run, with its message.
- The finish line.

A loaded skill is guidance, never evidence that a check passed. Accepted project policy remains authoritative.
