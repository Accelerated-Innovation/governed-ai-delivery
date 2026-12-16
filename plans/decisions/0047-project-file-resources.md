# ADR 0047: A pack resource may be a project file

Status: Proposed with the PR for increment C1 of #352. Merging that PR accepts the contract below.

## Context

A pack wrote only two kinds of file: its pinned copy under `.govkit/packs/`, and native skills. Both are owned by the lock: a file that differs from the lock is `protected` and stops the whole apply.

Architecture contracts do not fit that rule. A team is expected to edit them, and a project that edited one could then never apply its packs again. `plans/CONTRACTS_THROUGH_PACKS_PLAN.md` plans to install the contracts through a pack (#352). The maintainer decided on 2026-12-16 how such a file behaves (plan decisions C-D1, C-D7, C-D8 and C-D12).

This increment adds the mechanism only. No bundled pack uses it yet.

## Decision

1. **A resource entry may state `install_to`,** a destination in the project. `govkit pack` then also writes the resource there, as a project file. A resource without it is pinned only, as before.
2. **A resource entry may state `project_types`,** only together with `install_to`. The file is written only when the accepted profile's `repository.project_type` is one of them. A profile with no project type gets no typed file, and the preview says so.
3. **The destination is checked.** It is relative, inside the project and not under `.govkit/`. One pack states a destination once, and one source file states at most one destination. A destination that the lock being replaced owns as a resource is refused: one apply would otherwise both remove it and count it as a project file. Two selected packs that write the same destination for the project's type are unresolved, with the code `duplicate-project-file`. The preview is still built, so the report states it; the apply is refused.
4. **The bytes written are the pack's bytes.** No header is added.
5. **The lock does not own a project file.** It records `project_files`: each destination with the digest of the bytes the pack holds for it. The map comes from the pinned manifests and the profile alone, so the lock still replays. The file is not in `files` or `owners`.
6. **A preview gives each project file one state:**

   | State | Condition | `apply` |
   |---|---|---|
   | `write` | The file is absent | writes it |
   | `update` | The file's bytes equal the digest the replaced lock recorded, and the pack's bytes differ | replaces it |
   | `current` | The file's bytes equal the pack's bytes | does nothing |
   | `left` | Anything else | does nothing |

7. **`left` never stops an apply.** It covers an edited file, a file that was there before the pack, a file that cannot be read or has no write permission, and a destination that is a folder, another kind of file or behind a link.
8. **A file that already holds the pack's exact bytes is `current`** and is from then on treated as one the pack wrote (C-D12). The two cases cannot be told apart from the bytes.
9. **A destination that leaves the selection is not deleted** (C-D7).
10. **`govkit pack verify` reports a state for each project file and never drift** (C-D8). A missing file is `write`: the next apply writes it. The JSON report gains `project_files` only when the lock lists any.
11. **No key, no change.** A lock, a preview or a verify report of a pack that states neither key is byte-identical to before.
12. **The four state names and `duplicate-project-file` are a public contract:** add, never rename.

## Consequences

- An installed contract is not accepted project policy. That stays the profile's `policy.contracts` (ADR 0003).
- `govkit extension add` does not write a project file. It copies the pack as before.
- After an edit, the file stays `left` for good: the lock follows the pack's digest, and the file no longer matches any digest the lock recorded. A person who wants the pack's version back deletes the file and applies again.
- `migration-preview.schema.json` and `discovery.schema.json` list the operation names of a pack preview. They do not hold `write`, `current` or `left` yet. No bundled pack produces those, so nothing fails today; increment C2 adds them before one does.
- A level command does not know about project files yet. `govkit upgrade` overwrites a governed `.md` file that has no header, so it would overwrite an edited project file at the same path. No bundled pack writes one yet; the rule that level commands leave such a destination (C-D11) is built with the pack that needs it, in increment C2.

## Measured for the plan (Section 5.9)

- **Path length.** The 83 files that increment C2 would move have a longest wheel path of 100 characters under `cli/ext/architecture-contracts/`, against a budget of 116 that the longest existing member already uses in full. The longest pinned path in a project would be 171 characters below the project root, against 187 for the longest existing one.
- **A level install after a pack install.** `govkit apply --level 4` renders every `.md` under the agent's skills folder again.
  - The bundled `gherkin-delivery` skills do not change, for all three agents and for `api`, `data` and `ui-nextjs`: they are already written for the project type. A test keeps this so.
  - A pack skill for every project type that still holds a `{{docs_area}}` token is rewritten, and the lock then reports drift. No bundled pack ships such a skill. A test records this limit; it is not fixed here.

## Not verified

- No bundled pack states the keys, so no real contract was installed this way.
- The path lengths were computed from the source tree, not from a built wheel that holds the pack.
- Windows was not tried.
