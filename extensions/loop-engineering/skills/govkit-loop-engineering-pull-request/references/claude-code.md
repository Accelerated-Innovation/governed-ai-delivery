# Driving the pull request loop in Claude Code

This file applies to Claude Code only. The skill and its stop rules are the same for every agent.

`claude -p` with a `/goal <condition>` prompt was run for this loop with Claude Code 2.1.302 on 2026-11-28. The record of those runs does not show how the prompt was quoted, and the single-quoted command has not been run. Claude Code changes; check its documentation when something here does not match what you see.

## Use `/goal`

`/goal <condition>` keeps the session working until the condition is met. A separate model reads the conversation after each turn and decides. It runs no command and only reads, so the condition names the line you write when you stop.

```
/goal Follow the govkit-loop-engineering-pull-request skill for pull request 42.
Stop when your last message holds a line that starts `Pull request loop stopped:` (the line is enough; a person judges the reason).
```

Give the inputs the skill asks for in the same prompt, below the condition.

For `claude -p`: put the prompt in single quotes. Inside double quotes a shell runs the text between the backticks as a command, and every condition here holds backticks. An apostrophe anywhere in the prompt, in an input as well, ends the quote early: write it as `'\''`.

## Permissions

A run with no person cannot answer a permission prompt. Before you start one, the person must allow what a round needs: editing files, the test command, the two `govkit` commands, the check command, the commands that show the head commit, `git add`, `git commit` and the one push command, written out in full as `git push origin <branch>`. Allow those and no more, through Claude Code's permission settings, as its documentation describes.

Do not allow `git push` in general. A rule for the one command keeps a push to another branch, and a forced push, refused.

Add `--max-turns` and `--max-budget-usd` as for the feature loop. They are separate controls and do not replace the permissions.

## Waiting for the check

Run the check command as a command of its own. A command that waits, such as `gh pr checks <number> --watch`, can run longer than Claude Code lets one command run. When it is cut off, run it again.

Right after a push the provider may report no checks yet. On 2026-11-28 `gh pr checks 1 --watch` answered `no checks reported` a few seconds after the push, and the pending check on the second try. Read the check again before you decide that you cannot read it.

To see that the pull request's head is your commit, the person must also allow a command that shows it, such as `gh pr view <number> --json headRefOid`, and `git rev-parse HEAD`.
