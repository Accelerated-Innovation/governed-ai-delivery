# ADR 0046: The planning skills install through the gherkin-delivery pack

Status: Proposed with the PR for #320. Merging that PR accepts the contract below.

## Context

A project set up with `govkit profile` and `govkit pack` received no architecture-preflight, spec-planning or implementation-plan skill. Only `govkit apply --level 4` installed them, so the harborlight-claims recordings ran both installs side by side (govkit 0.24.0).

The maintainer decided on 2026-12-15 (plan decision D26) that the `gherkin-delivery` pack carries them, and on 2026-12-16 (D30 to D33) how.

Three facts shaped the design:

- There are two sets of three skills, one for backend, CLI and data projects and one for UI projects. A pack installed every skill it listed.
- The skill text holds `{{docs_area}}` tokens and sections for one docs area, which only the level install filled in.
- A project that ran the level install already holds skills of the same names. A pack treated any file it did not own as protected and refused to apply.

## Decision

1. **`gherkin-delivery` 1.1.0 carries the six planning skills,** from one source under `extensions/gherkin-delivery/skills/`. It installs them for all three agents at each agent's native location.
2. **A skill entry may state `project_types`.** `govkit pack` installs such a skill only when the accepted profile's `repository.project_type` is one of them. A skill that states none is for every project type, as before. A skill for another project type is not installed, so two packs that name the same skill for different project types are not a `duplicate-skill`.
3. **A typed skill is written for the project's docs area.** Its `SKILL.md` goes through the same `expand_skill_tokens` the level install uses, for the docs area of the profile's project type. The pinned source under `.govkit/packs/` keeps its tokens. A skill that states no `project_types` is not rendered this way, so every existing pack installs the bytes it installed before.
4. **A profile with no project type gets no typed skill, and is told.** The preview carries a notice that names the skills and the reason. It is not an error.
5. **A skill entry may state `level_install: true`,** meaning `govkit apply` ships a skill of the same name. When the project already holds that skill and the lock being replaced does not own it, `govkit pack` leaves it in place, owns none of its files and reports it. The lock records the name in `skills_left`.
6. **Leaving is never a way around protection.** A skill the lock owns is protected when edited, as every pack resource is. A lock that leaves a skill no selected pack allows it to leave is refused. Without `level_install` an existing file is still protected and still stops the apply.
7. **When the level copy is gone, the next apply installs the pack's own.** Nothing removes the level install's copy; that is the level install's file.
8. **`govkit extension add` installs neither kind.** It skips a skill that states `project_types` or `level_install`, also with `--force`: it cannot write a skill for a project type, and with `--force` it would replace the level install's copy. The skipped skill's name still counts when the command rewrites references, so a skill it does install refers to the skipped one by its installed name.
9. **The pack copy and the three level-install copies are kept equal by a test.** Copilot's spec-planning differed from the other two in wording and is brought into line. That removes a section only Copilot's copy had, which asked for the Evaluation Compliance Summary at this step; the implementation-plan skill and the entry instructions of all three agents still require it. The level install is otherwise untouched.
10. **The six skills gain one section,** `## Project contracts that are not installed`, identical for all three agents and the pack. When a contract under `docs/`, a template or schema under `governance/`, or `.govkit/skill_context.yaml` does not exist, the agent says which, works from what exists, invents no contract and states that the contract was not checked. It confirms nothing against a missing contract and reports no comparison with a scale the contract defines as passed, and it asks the person before a step the skill allows only after such a check. A missing `skill_context.yaml` is not read as an empty one, so no single-service or source-root default is taken from it, and the agent asks when the code does not show the layout. The section does not cover a file under `features/` (review of pull request 349).
11. **Locks and previews without these features are byte-identical.** `skills_left` and `notices` appear only when there is something to state. No renderer version changes.

## Consequences

- A profile-only project can plan a feature with the skills, but not against architecture contracts: `docs/<area>/architecture/` and `.govkit/skill_context.yaml` are still installed only by `govkit apply`. Installing them through a pack is a separate increment and involves stack overlays (#220).
- A project that ran both installs keeps the level install's skills. They become the pack's only after the level copies are removed, which no command does yet.
- A migrated level 4 project selects `gherkin-delivery`. Its planning skills are left and reported, where before this change the same files would have been protected and stopped the apply.
- Four copies of each planning skill exist until levels are removed. `tests/test_gherkin_delivery_planning.py` fails when they part.
- `expand_skill_tokens` is now part of what a lock replays. A change to it that alters a typed skill's bytes makes an existing lock unverifiable; such a change needs a renderer version.
- **The pack's `govkit_min_version` is not raised here, and it should be at the next release.** No released GovKit reads the two new keys: one before this change would install all six skills, unrendered, for any project type. The first release that reads them is not numbered yet, and the development version is still 0.24.0, so a higher minimum would refuse the bundled pack in its own tests. The release that ships this must raise the minimum to its own number. The bundled pack always ships with a GovKit that reads the keys; the gap is a pack copied to an older GovKit with `--source`.

## Not verified

- No test shows that an agent follows a skill, or the new section.
- The harborlight-claims recordings were not rerun.
- No project was taken from the level install to the pack install end to end, because nothing removes the level install's skills.
