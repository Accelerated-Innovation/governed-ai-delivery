# The prompt in Claude Code

This file applies to Claude Code only. The prompt and its stop rules are the same for every agent.

`claude -p` with a `/goal <condition>` prompt was run with Claude Code 2.1.302 on 2026-11-28. The record of those runs does not show how the prompt was quoted, and the single-quoted command has not been run. Claude Code changes; check its documentation when something here does not match what you see.

- Start the prompt with `/goal`, followed by a space. The whole prompt is then the condition of the session.
- The model that judges the condition reads the conversation and runs no command. The prompt therefore names the state line GovKit prints.
- For `claude -p`, tell the person to put the prompt in single quotes. Inside double quotes a shell runs the text between the backticks as a command. An apostrophe anywhere in the prompt, in an input as well, ends the quote early: write it as `'\''`.
- For a run with no person at the keyboard, tell the person what to allow first, and the limits on turns and spend. The feature loop skill's Claude Code reference describes both.

You still do not start the loop. Show the prompt and stop.
