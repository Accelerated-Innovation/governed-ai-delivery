# The round and the stop rules

## What the person states

| Input | What it is |
|---|---|
| Pull request and branch | The open pull request, and the branch it was opened from |
| Check name | The name of the check that runs GovKit in the project's CI |
| Check command | A command that prints that check's result for the pull request's head commit |
| Features | The feature directories to work on |
| Feature loop inputs | The request file, the base commit, the accepted policy checkout and the test command |
| May push | A plain statement that you may push to that branch |
| Push limit | How many pushes you may make. The default is 5 |

The base commit is the commit the pull request branched from. It stays the same in every round.

On GitHub, a check command is `gh pr checks <number>`, and `gh pr checks <number> --watch` waits while a check is pending. Only the GitHub form was run. On another provider, use the command the person gives you.

## The commands

```bash
<your test command>                       # must write JUnit XML
govkit evidence --target . --record
govkit conform --request <request file> --base <base> \
  --policy-target <policy checkout> --feature <name>
```

Run the tests and record once, then run `govkit conform` once for each feature. Every feature is judged by the same recorded results. A test run for each feature would replace the results the feature before was judged by.

These are the feature loop's commands, and its rules for them apply: run them in this order, add `--execute-check <id>` only for a check the person told you to execute, and read the state from the line `Feature <name>: DONE`, `CONTINUE` or `ESCALATE`.

## Why you commit before the run that counts

The record names the commit. It ties the result files to the commit and the working tree, and a new commit makes results recorded before it stale. So step 5 runs the commands again after the commit. Push only what that run answered done.

The record command says whether the working tree matches the commit. Push only when it does. A test run that changed a tracked file leaves a tree that is not the commit you would push: commit again and run step 5 again.

Commit only the files you changed for the features. Do not commit result files or the evidence record. CI runs the tests and makes its own.

## Reading the check

Read the result for the check the person named, and for the head commit of the pull request.

- **Pending.** Wait, then read it again. A wait is not a round and not a push.
- **No check reported.** Right after a push the provider may not list the check yet. Read it again. Stop on this only when the check stays unreadable.
- **Passed.** Stop.
- **Failed.** Reproduce it on your machine. Do not work from the check's log: the answer you act on is the one `govkit conform --feature` gives you.
- **Another commit.** If the pull request's head is not the commit you have, someone else pushed. Stop. Do not pull their commits into your work and do not push over them.

## The stop rules

| Rule | The line you write |
|---|---|
| The check passed | `Pull request loop stopped: check passed` |
| A feature needs a person | `Pull request loop stopped: feature needs a person` |
| No progress | `Pull request loop stopped: no progress` |
| The local run and CI disagree | `Pull request loop stopped: local and CI disagree` |
| Push limit | `Pull request loop stopped: push limit` |
| You cannot go on | `Pull request loop stopped: cannot continue` |

The line matters. Whatever drives your loop may judge only what it can read, and it cannot check your reasoning. It can check that the line is there.

### A feature needs a person

This applies when step 2 or step 5 prints `ESCALATE` or no state line for a feature, and when the feature loop you followed in step 3 stopped on escalate, on no progress, on nothing to change or at its round limit. Report the feature loop's own stop as well.

### No progress

Step 2 of each round gives a set of features that are not done, each with its reason codes. When the check failed after each of your last two pushes and that set was the same both times, your last push changed nothing that GovKit can see. Step 2 of the first round comes before any push of yours and is not compared. Compare the features and the codes, not the messages.

### The local run and CI disagree

The check failed, and on your machine every feature is done at the same commit with nothing changed. There is nothing for you to fix. The difference is in the environment, in the inputs CI uses, or in a check you did not run. A person finds out which.

Do not try another commit to see what happens, and do not run the check again.

### Push limit

Count a push each time `git push` succeeds. After the last push the limit allows, read the check once more. If it passed, the rule is the first one. If it failed, it is this one.

## What a passed check means

The check ran GovKit in CI for the head commit, with CI's own test results. It is not review or approval, and it says nothing about the other checks on the pull request.
