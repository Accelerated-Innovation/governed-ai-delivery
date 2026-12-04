# The prompt in Claude Code

This file applies to Claude Code only. The prompt and its stop rules are the same for every agent.

`claude -p '/goal <condition>'` was run with Claude Code 2.1.302 on 2026-11-28. Claude Code changes; check its documentation when something here does not match what you see.

- Start the prompt with `/goal`, followed by a space. The whole prompt is then the condition of the session.
- The model that judges the condition reads the conversation and runs no command. The prompt therefore names the state line GovKit prints.
- For `claude -p`, tell the person to put the prompt in single quotes. Inside double quotes a shell runs the text between the backticks as a command.
- For a run with no person at the keyboard, tell the person what to allow first, and the limits on turns and spend. The feature loop skill's Claude Code reference describes both.

You still do not start the loop. Show the prompt and stop.
