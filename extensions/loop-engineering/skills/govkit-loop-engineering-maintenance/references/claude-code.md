# A pass on a trigger in Claude Code

This file applies to Claude Code only. The skill, its prompt and its finish lines are the same for every agent.

One pass was run with `claude -p` and Claude Code 2.1.302 on 2026-11-29. No trigger below was tried. What this file says about them was read in Claude Code's documentation on 2026-11-29: the pages "Run prompts on a schedule" (`/loop`), "Automate work with scheduled tasks" (`/schedule`) and the desktop scheduled tasks page. Claude Code changes; check its documentation before you rely on a detail here.

You do not create a trigger. Show the person the prompt and what follows, and stop.

## One pass, by hand

```
claude -p 'Follow the govkit-loop-engineering-maintenance skill and run one maintenance pass.
Read and report only: change no file, make no commit and push nothing.
End with one line that starts `Maintenance pass finished:`. Do not start another pass.'
```

The prompt is in single quotes. Inside double quotes a shell runs the text between the backticks as a command. An apostrophe anywhere in the prompt, in an input as well, ends the quote early: write it as `'\''`.

Give the inputs the skill asks for in the same prompt, below these lines. Do not start the prompt with `/goal`: a pass runs once, and there is no condition to work towards.

## Permissions

A run with no person cannot answer a permission prompt. Before one, the person must allow the two commands a pass runs, `govkit maintain assess` and `govkit evidence`, and no more, through Claude Code's permission settings, as its documentation describes.

The agent also needs a way to list the directories under `features/`, such as `ls features`. On 2026-11-29 a file search by pattern found no directory there.

Run each command as a command of its own. A line that joins two commands is asked about as a whole, and a run with no person has it refused.

Do not allow editing files, `git commit` or `git push` for a pass. A pass needs none of them, and a refused command is the second guard after the skill's own rules.

For `claude -p`, add `--max-turns` and `--max-budget-usd`. The documentation read states no limit on turns or spend for the triggers below.

## `/loop`: in an open session

`/loop 1d <prompt>` runs the prompt again at that interval. The documentation says:

- It runs only while the session is open and idle. Closing the session stops it.
- A recurring task expires 30 days after it was created. Before Claude Code 2.1.330 the limit was 7 days, so it is 7 days for version 2.1.302, the one used for the pass above.
- Each run goes through the session's permission checks.
- The person lists and cancels tasks by asking in the session.

The project is the person's own working tree, so a pass reads the evidence record that is there.

## `/schedule`: in the cloud

`/schedule` saves a prompt with one or more repositories and runs it on a schedule in the cloud. The documentation calls the feature a research preview, and says:

- Each run clones the repository and starts from its default branch.
- A schedule cannot run more often than once an hour.
- The person does not choose a permission mode for it.
- A run may push to a branch whose name starts with `claude/`. Branch protection rules on the provider control where a run can push.
- The person lists tasks with `/schedule list`, and pauses or deletes one on the web.

Tell the person what this means for a pass:

- A fresh clone has no GovKit unless the task's environment installs it. Without it the pass ends with `could not finish`.
- A fresh clone holds no result files and no evidence record unless the project commits them. A feature with no result then prints `INCONCLUSIVE`, or `ERROR` when its definition cannot be read. `INCONCLUSIVE` there is a fact about the clone, not about the feature.
- The skill forbids a push. The permission to push is still there, so the person should protect the branches that matter.

## Scheduled tasks in the desktop app

A local task runs on the person's machine while the app is open, with its own permission mode. The same permissions advice applies: allow the two commands and nothing that writes.
