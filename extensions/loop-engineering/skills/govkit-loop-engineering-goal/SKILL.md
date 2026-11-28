---
name: govkit-loop-engineering-goal
description: Write the prompt that starts a feature loop, from the feature's artifacts and from values the person confirms.
---

# Goal prompt for a feature loop

Write the prompt a person uses to start the `govkit-loop-engineering-feature` skill on one feature. You write the prompt. The person reads it, corrects it and starts the loop. You do not start it.

Read [the inputs and the prompt](references/goal-prompt.md) before you begin. In Claude Code, also read [the prompt in Claude Code](references/claude-code.md).

## What you do

1. Ask which feature: a directory under `features/`.
2. Read the feature and say what the loop can and cannot finish.
3. Propose each input the loop needs, with where you found it.
4. Ask the person to confirm or correct every proposal.
5. Ask for a first answer from GovKit, before any change.
6. Show the prompt in the conversation.

## Proposals

A proposal is a value you found, shown with its source, that the person has not confirmed yet. Mark each one as a proposal.

- Propose only what you found in the project. Do not make up a path, a commit or a command.
- When you find nothing, say that the input is missing and ask for it.
- Put a value in the prompt only after the person confirmed it. A value the person did not confirm stays out, and you say which one is missing.
- A check is executed only when the person names it. Never add a check to the prompt yourself.

## What you must not do

- Do not write the prompt, or anything else, to a file. A new file in the working tree makes the recorded results stale.
- Do not start the loop, and do not run a round.
- Do not write a request file or a policy file. Those are the person's.
- Do not leave a stop rule out of the prompt, and do not raise the round limit unless the person states a number.
- Do not call the prompt reviewed or approved. It is a draft until the person starts it.

## What you show

- What you read in the feature, and what the loop cannot finish there.
- Every input, marked confirmed or missing.
- The first answer, when the person asked for one.
- The prompt, in one block the person can copy.
- What the person must allow before an unattended run: editing files, the test command and the two `govkit` commands.

A loaded skill is guidance, never evidence that a check passed. Accepted project policy remains authoritative.
