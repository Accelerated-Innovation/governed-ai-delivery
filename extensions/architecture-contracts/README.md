# Architecture Contracts

The architecture and evaluation contracts, and the planning templates and schemas, that `govkit apply --level` installs, for a project set up with `govkit profile` and `govkit pack`.

Select the capability `architecture-contracts` in the profile. No other pack requires it.

## What it writes

Each file is written into the project at the path the level install uses, chosen by the profile's `repository.project_type`:

| Project type | Written under |
|---|---|
| `api`, `cli` | `docs/backend/architecture/`, `docs/backend/evaluation/`, `docs/backend/guides/`, `governance/backend/` |
| `data` | `docs/data/architecture/`, `governance/data/` |
| `ui-react`, `ui-angular`, `ui-nextjs` | `docs/ui/` for the project's framework, `governance/ui/` |
| every type | the shared schemas under `governance/schemas/` |

A profile with no project type gets only the shared schemas, and the preview says which files were not written.

## These are project files

They are yours to edit (ADR 0047).

- A file is written when it is absent.
- A later version of the pack replaces a file only while you have not edited it.
- An edited file, or one that was there before the pack, is left and reported. It never stops `govkit pack apply`.
- A file is never deleted, also when the pack is no longer selected.
- `govkit apply`, `govkit upgrade` and `govkit stack apply` leave a file this pack's lock lists.

Installing a contract does not accept it as project policy. Reference it from the profile's `policy.contracts` for that.

## Files that vary by stack

The profile's `repository.stack` chooses them (ADR 0049).

- A bundled stack gets its own documents, for example `TECH_STACK.md` and `TESTING.md`, and a backend stack gets its boundary-check reference under `governance/backend/`.
- A profile with no stack, or with a stack this pack does not name, gets none of them. The preview lists what was not written. Nothing is detected and there is no default.
- The six backend documents under `docs/backend/architecture/` that every backend stack replaces are held here as default text and pinned only.

## Not written

`governance/approval_policy.yaml`, CI workflows and feature starters. `govkit calibrate` writes `.govkit/skill_context.yaml`.

## Sources

- This folder is the only home of the contract documents, the templates and the boundary-check references. The level install reads them from here and writes them to the same project paths as before.
- The schemas under `governance/` here are copies of files the CLI itself loads from the repository's `governance/`.
- `stacks/<id>/` holds copies of the documents in `cli/stacks/<id>/`, which `govkit stack apply` reads.
- A test keeps each copy equal.
