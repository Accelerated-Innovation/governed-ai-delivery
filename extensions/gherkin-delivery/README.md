# Gherkin Delivery

Use Gherkin scenarios when accepted workflow policy calls for them.

This pack supplies advisory guidance. Installing it does not accept its examples as project policy. Select it explicitly in the desired profile; native skill copies reference the pinned pack resources.

## Planning skills

The pack carries the planning skills, chosen by the profile's `repository.project_type`:

- `api`, `cli` or `data`: `govkit-architecture-preflight`, `govkit-spec-planning` and `govkit-implementation-plan`.
- `ui-react`, `ui-angular` or `ui-nextjs`: the three `govkit-ui-` skills of the same names.

A profile with no project type gets none of them, and the preview says so.

A project that ran `govkit apply --level 4` already holds these skills. `govkit pack` leaves them in place and reports each one. `govkit extension add` does not install them.

The skills read architecture contracts under `docs/` and `.govkit/skill_context.yaml`, which only `govkit apply` installs today. Without them a skill names the missing file and plans from what exists.

Legacy `extension add` can copy this source and guidance, but it does not create a declarative lock or accept this capability as project policy. Use explicit profile/pack setup for locked controls.
