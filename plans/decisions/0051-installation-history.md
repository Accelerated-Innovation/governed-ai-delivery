# ADR 0051 — Record installation history independently of pack ownership

**Status** · Proposed with increment 1 of the [unapply plan](../GOVKIT_UNAPPLY_PLAN.md).

## Context

[ADR 0047](0047-project-file-resources.md) intentionally gives an existing
file identical to a template the same update behavior as an installed copy.
The pack lock can therefore reproduce the selection without proving who
created the destination. Shared coding agent instructions also contain text
outside GovKit's control. Removing a repository installation requires a
separate record of what GovKit actually changed.

## Decision

1. **Keep the lock authoritative for pack verification.** The
   [installation receipt](../../governance/schemas/installation.schema.json)
   at `.govkit/installation.json` supplements the lock. Its identity is
   generated on the first successful write. Component identifiers are local
   to the project. Record agent names, selected capabilities, profile and
   lock digests, created directories, first action and origin, initial and
   installed file digests and permission modes, and observed changes.
   Include the provider, version, resource and digest for project files.
   Preserve original history through upgrades and changes of selection.
2. **Write history with the operation.** Opt in from standalone setup,
   profile materialization, pack and preset installation, refresh and
   calibration. Setup alone records its skill without activating a profile.
   Profile calibration can now also update the receipt, extending
   [ADR 0050](0050-skill-context-from-the-profile.md). Team decisions remain
   separate. Feature creation and legacy or migration paths acquire no new
   ownership. Unchanged receipts keep their bytes and modification times.
   Failed publication rolls back the operation's own writes.
3. **Describe the inverse of a shared edit.** For root or nested Codex
   instructions record the managed block digest, original file presence
   and inserted separator. A previously empty file is distinct from a new
   file. Only an intact, uniquely identified section can later be removed.
   Preserve team text on both sides, including newlines. Never store original
   instructions, credentials, profile contents or recovery commands here.
4. **Separate candidates from authorization.** Only project destinations in
   the selected bundled manifests can be template candidates. Start with
   architecture documents and blank ADR templates, schema copies from
   `architecture-contracts`, and GitHub or Azure templates from
   `delivery-assurance`, `genai-operations` and `pdg-integration`.
   Exclude local pack destinations, team policies, authored decisions,
   user features and active workflows. Preserve earlier files even on an
   exact match. Retain any observed customization, replacement or permission
   change. The installer cannot see a change reverted between observations.
5. **Reserve a narrow exception to ADR 0047 for a later increment.** Only
   explicitly reviewed `unapply --include-templates` may remove a candidate
   after verifying original creation, current bytes and mode, trusted
   destination mapping, source identity and absence of active dependencies.
   Standard removal will keep a minimal
   [retained template receipt](../../governance/schemas/retained-templates.schema.json)
   in `.govkit/retained-templates.json` when needed. Forgetting will
   relinquish eligibility. The first increment defines this format only.
   Neither history record is an instruction to remove files.

## Consequences

Installation history travels with project metadata. A checksum of canonical
JSON excluding the checksum field detects accidental damage. Anyone who can
edit the receipt can recompute it. Future cleanup must independently validate
every destination and refuse unknown ownership. A repository without history
gets no retroactive claim over existing copies. The same applies to an older
Codex block whose inserted separator cannot be proven.

Ordinary pack verification and project file replacement rules stay unchanged.
Recovery from an interrupted removal and dependency review belong to later
increments. This decision introduces no removal command.
