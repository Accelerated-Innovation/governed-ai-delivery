# ADR 0050: `govkit calibrate` writes the skill context from the accepted profile

Status: Proposed with the PR for increments C2 to C5 of #352. Merging that PR accepts the contract below.

## Context

`.govkit/skill_context.yaml` tells the agent skills the project's docs area, stack, CI provider and architecture layout. Only `govkit apply`, `upgrade`, `stack apply` and `calibrate` wrote it, and all four need `.govkit/marker.json`. A project set up with `govkit profile` and `govkit pack` has no marker and so had no skill context.

The maintainer decided on 2026-12-16 that `govkit calibrate` works from the accepted profile when there is no marker (plan decision C-D5), and that it then writes the skill context only (C-D10).

## Decision

1. **`build_skill_context` takes its configuration from `ContextFacts`:** project type, CI provider, stack identifier, stack version and display name, whether LLM evaluation applies, and the authority block.
2. **Two adapters fill it.** `facts_from_marker` reads what a level install recorded. `facts_from_profile` reads the accepted profile.
3. **From the profile:**
   - Project type, CI provider and stack are the profile's `repository` and `integrations` values.
   - The stack's version and display name are the bundled overlay's when GovKit bundles that stack. Another stack is recorded by identifier only.
   - `llm` is whether the profile selects the capability `llm-evaluation`.
   - `authority` is `{source: none}`. A profile has no authority field yet (item 1 of #220).
4. **Everything else is read from the project as before:** detection of the architecture style and source root, the team's kept edits, the PII keywords and the installed extensions.
5. **With a marker nothing changes.** The command reads the marker, never the profile, and writes the same bytes as before. A test compares them.
6. **With no marker and a valid `.govkit/profile.yaml`, `govkit calibrate` writes `.govkit/skill_context.yaml` and nothing else.** No checklist is shown or written, no decision is recorded and no marker is created. `--non-interactive` and `--only` then print that there is no checklist.
7. **Installed skills and rules are not rendered again on that route.** A pack's skill bytes must stay equal to its lock.
8. **The profile is read without following a link.** A profile that is missing, a link, or not valid ends the command with status 1 and writes nothing. With no marker and no profile the message is the one printed before.
9. **Without `--target`,** a working directory that holds a profile and no marker is the target.

## Consequences

- A profile-only project can hold a skill context. It is a file the team may edit; the next run keeps the edits as before.
- The planning skills from the `gherkin-delivery` pack are written for the profile's docs area at install time and do not depend on this file for that.
- `govkit doctor` still needs a marker. Its comparison of the marker's authority with the skill context (D021) does not run on a profile-only project.

## Not decided here

- An authority field in the profile (item 1 of #220).
- `govkit doctor` on a project with no marker.

## Not verified

- No test shows that an agent reads the skill context.
