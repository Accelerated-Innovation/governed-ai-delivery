# Loop Engineering

Guidance for an agent that works in rounds: on one feature until GovKit answers that it is done, or on a pull request until the project's GovKit check passes. It also holds a read-only maintenance pass that a person can run on a trigger of their own.

GovKit does not run the loop. It does not start, schedule or re-prompt an agent. The agent's own tools own the iteration. This pack supplies the instructions for a round, the rules for stopping, and what to report.

## What it holds

- `govkit-loop-engineering-feature`: the feature loop. A round is a change, a test run, `govkit evidence --record` and `govkit conform --feature`. The agent stops on done, on escalate, when two rounds give the same reasons, when it has no change to make, or after a stated number of rounds.
- `govkit-loop-engineering-goal`: writes the prompt that starts the feature loop. It reads the feature, proposes the inputs for the person to confirm, and shows the prompt in the conversation. It writes no file and starts no loop.
- `govkit-loop-engineering-pull-request`: the pull request loop. A round reads the project's GovKit check, reproduces a failure with the feature loop's commands, commits, confirms and pushes. The agent acts on no other check and on no review comment, and it pushes only when the person said it may. It stops when the check passes, when a feature needs a person, on no progress, when the local run and CI disagree, or after a stated number of pushes.
- `govkit-loop-engineering-maintenance`: one maintenance pass, and the prompt for it. A pass runs `govkit maintain assess` and `govkit evidence --feature` for each feature, reports what GovKit printed and ends with one line. It changes no file, runs no test and pushes nothing. The person owns the trigger that runs it again.
- A run record: a small JSON file the agent writes about its own run, when the person gives a path for it outside the working tree. It holds codes and counts only. `schemas/run-record.schema.json` is its schema, and `examples/` holds one record for each loop.
- Inside each skill, `references/claude-code.md`: how to drive the loop in Claude Code.

## Which agent it supports

Claude Code only, from version 2.0.0. The guidance was written for Claude Code and tried only there, and the goal skill writes a prompt for Claude Code's `/goal`.

- A profile whose agent is Codex or Copilot and that selects `loop-engineering` is refused: `loop-engineering supports claude-code only; this profile's agent is codex`. Nothing is installed.
- A Codex or Copilot project that installed an earlier version keeps its files. `govkit pack verify` still passes for them, and a later `govkit pack apply` is refused with the reason above and removes nothing. To stop the refusal, take `loop-engineering` out of the profile; the next `pack apply` then removes the skills it installed. A skill you edited is reported as protected instead, and nothing is removed until you reconcile that file: GovKit does not overwrite or delete your edits.
- A profile that pins an earlier version of the pack is refused with `unavailable-pin` instead, whatever its agent: the pin is checked first, and this release holds 2.0.0 only.

## What it needs

- A GovKit release that has `govkit conform --feature`.
- A test command that writes JUnit XML.
- A request file, a base commit and an accepted policy checkout, as `govkit conform` requires. See `docs/CHANGE_CONFORMANCE.md` in GovKit.
- An accepted policy that covers every path the loop will change, the tests directory included, and a person who names the required checks the loop may execute. Without these the first answer is escalate, and a loop cannot clear it.
- On a project installed with `govkit apply --preset`, two entries in the accepted profile: an architecture contract with its scope, and the conformance configuration. The preset writes neither. See "What a preset project adds" in `docs/CHANGE_CONFORMANCE.md` in GovKit.

## What it is not

- It adds no check and no command. Removing it changes no required control.
- A loop that ends in done is a stop condition for the agent. It is not review, approval or a gate. The same holds for a pull request loop that ends on a passed check.
- The pack does not read a pull request or push to one. The agent reads and pushes, with the permissions the person gave it. The skill forbids merging.
- The prompt the goal skill writes is a draft the person starts. It is not a plan the project accepted.
- A maintenance pass with nothing to report is not review, approval or a gate. The pack creates no trigger and no schedule.
- A run record is self-reported. Nothing checks one when it is written. `govkit verification-run build --run-record` is the one command that reads one, when a person names the file, and it copies codes and counts without checking them. It is not evidence that a test or a check ran.
- Installing the pack does not accept its guidance as project policy. Select it explicitly in the desired profile.
