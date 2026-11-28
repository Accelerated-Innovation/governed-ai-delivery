# Driving the pull request loop in Claude Code

This file applies to Claude Code only. The skill and its stop rules are the same for every agent.

`claude -p "/goal <condition>"` was run for this loop with Claude Code 2.1.302 on 2026-11-28. Claude Code changes; check its documentation when something here does not match what you see.

## Use `/goal`

`/goal <condition>` keeps the session working until the condition is met. A separate model reads the conversation after each turn and decides. It runs no command and only reads, so the condition names the line you write when you stop.

```
/goal Follow the govkit-loop-engineering-pull-request skill for pull request 42.
Stop when your last message holds a line that starts `Pull request loop stopped:` (the line is enough; a person judges the reason).
```

Give the inputs the skill asks for in the same prompt, below the condition.

## Permissions

A run with no person cannot answer a permission prompt. Before you start one, the person must allow what a round needs: editing files, the test command, the two `govkit` commands, the check command, `git add`, `git commit` and the one push command, written out in full as `git push origin <branch>`. Allow those and no more, through Claude Code's permission settings, as its documentation describes.

Do not allow `git push` in general. A rule for the one command keeps a push to another branch, and a forced push, refused.

Add `--max-turns` and `--max-budget-usd` as for the feature loop. They are separate controls and do not replace the permissions.

## Waiting for the check

Run the check command as a command of its own. A command that waits, such as `gh pr checks <number> --watch`, can run longer than Claude Code lets one command run. When it is cut off, run it again. Do not join it to another command: the whole line is refused.
