# Driving the loop in Claude Code

This file applies to Claude Code only. The skill and its stop rules are the same for every agent.

The commands below were checked against the Claude Code documentation on 2026-11-27. `claude -p` with a `/goal <condition>` prompt was run with Claude Code 2.1.302 on 2026-11-28. The record of those runs does not show how the prompt was quoted, and the single-quoted command has not been run. Claude Code changes; check its documentation when something here does not match what you see.

## Use `/goal` for the loop

`/goal <condition>` keeps the session working until the condition is met. After each turn a separate model reads the conversation and decides whether the condition holds.

That model runs no command. It only reads what is in the conversation. So the condition names the state line that `govkit conform --feature` prints, and not the exit status. With the permissions below you cannot print an exit status: a command such as `govkit conform ...; echo $?` is refused. Run `govkit conform` as a command of its own, and say in each round which state line it printed.

Put all the stop rules in the condition, not only done. A condition that names only done keeps the session working after an escalate.

Every rule in the condition must be something that model can read. On 2026-11-28 a condition that said only "or you have no change to make" was judged not met twice, because the model weighed the agent's reasoning and disagreed. The agent was sent back to work and changed the implementation to fail another scenario. The condition below names a line the agent writes, and says the line is enough.

```
/goal Follow the govkit-loop-engineering-feature skill for feature 07_invoice_approval.
Stop when the last `govkit conform --feature` run in this conversation
printed `Feature 07_invoice_approval: DONE`,
or printed `Feature 07_invoice_approval: ESCALATE`,
or printed no `Feature 07_invoice_approval:` line (it could not start),
or two rounds in a row gave the same reason codes,
or your last message holds the line `Loop stopped: nothing to change` (the line is enough; a person judges the reason),
or 10 rounds have run. Then report as the skill says.
```

The `govkit-loop-engineering-goal` skill writes this prompt for a feature, with the inputs the loop needs.

- `/goal` has no turn limit or time limit of its own. The round limit in the condition is the limit.
- `/goal` alone shows the goal. `/goal clear` removes it.
- A session has one goal. A new one replaces it.

## Running without a person at the keyboard

`claude -p '/goal <condition>'` runs the same loop to completion. Put the prompt in single quotes. Inside double quotes a shell runs the text between the backticks as a command, and every condition here holds backticks. An apostrophe anywhere in the prompt, in an input as well, ends the quote early: write it as `'\''`.

Add limits that do not depend on the condition:

- `--max-turns <n>` limits the turns. Claude Code 2.1.302 accepts it and does not list it in `claude --help`. Check that your version accepts it before you rely on it.
- `--max-budget-usd <amount>` stops the run once the estimated spend reaches the amount. It is an estimate, and the spend can pass it. A one-line run on 2026-11-28 spent 0.70 against a limit of 0.50.

A run with no person cannot answer a permission prompt. Before you start one, the person must allow what a round needs: editing files, the test command and the two `govkit` commands. Allow those and no more, through Claude Code's permission settings, as its documentation describes. A limit on turns or spend is a separate control and does not replace this.

With those permissions, a command you were not allowed is refused and the run goes on. Read files with the file tools, not through the shell. Do not join another command to the test command or to a `govkit` command: the whole line is refused.

## What not to use for this loop

- **`/loop`** repeats a prompt on an interval while the session is open. It suits a check that waits on something outside the session, such as a CI run. A feature loop has nothing to wait for between rounds.
- **`/schedule`** runs in the cloud from a fresh clone. It has no access to your working tree, so the results and the record of your local run are not there.
- **A Stop hook that blocks until `govkit conform` exits 0.** It would send you back to work after an escalate and after a round with no progress, which are the cases where you must stop. If a project uses a Stop hook here, it must block only on exit status 1 and must let every other status through.

## What stays true

GovKit does not start, schedule or re-prompt you. A goal that is met is the stop condition of this session. It is not review, approval or a gate.
