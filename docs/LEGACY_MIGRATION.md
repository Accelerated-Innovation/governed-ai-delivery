# Migrate an existing GovKit installation

`govkit migrate` proposes a declarative profile from an existing installation. It
preserves legacy files and adds profile metadata, pinned capability resources and
native guidance. This is ordinary governance adoption; it does not refactor the
application or approve an architecture transition.

**Removing GovKit?** [Repository removal](UNAPPLY.md) refuses legacy,
mixed and migrated installations. To undo a migration, see
[idempotence and rollback](#idempotence-and-rollback). Rollback preserves
the original legacy installation.

## Review a full preset migration

GovKit 0.26.0 installed `spec-driven` with a Level 4 marker. A marker-only
project can keep running `govkit upgrade --target .`. Running a new preset
against it stops before writing. Use `--preset spec-driven` for Level 4 or
`--preset genai` for Level 5 in **both** previews and the approved apply.
For a smaller migration or Level 3, see [Review before writing](#review-before-writing).

```sh
govkit migrate preview --target /work/service --preset genai --json > /work/proposal.json
# Review and save only the proposed_profile object as /work/accepted.json.
govkit migrate preview --target /work/service --preset genai --profile /work/accepted.json --json > /work/review.json
# Check ready, operations, controls and decisions. Use the digest of this second preview.
govkit migrate apply --target /work/service --preset genai --profile /work/accepted.json --expected-digest "$DIGEST" --json
```

Inspect all controls before accepting. GenAI adds `llm-application` for APIs
and CLIs. Reconcile any existing copy before adding the pack. Keep a legacy
`skill-oriented-agent-architecture` extension in place. Migration never adds
that optional pack implicitly. Marker authority selects enforcement alone.
Reporting remains a separate decision.

Existing rules, skills, calibration, custom extensions, team policy and active
workflows stay in place. The preview identifies retained native files.
The lock covers newly installed resources. Review existing guidance and CI
independently. The source, marker and receipt remain required alongside the
profile. `govkit conform` keeps legacy checks and reports unverified migration
obligations as blocking. Reconcile missing or conflicting records before
changing the installation. Keep both control paths until enforcement parity
is established. Use [protected rollback](#idempotence-and-rollback) to undo
an unchanged migration. Review any newly supplied project files separately.

## Review before writing

```sh
govkit migrate --target /work/service --json > /work/migration-preview.json
```

The default is preview. No target files are written. Review `proposed_profile`,
`decisions`, `operations`, `controls`, `local_verification`, `discovery_coverage`
and the canonical `maintenance` assessment. Maintenance distinguishes version
updates, resource reconciliation, capability review and CI repair. It does not
turn these findings into automatic migration operations. An optional
`--assessment /work/assessment.json` rechecks a saved assessment; use the same
option for the subsequent apply. Both commands check evidence freshness against the
current clock and reject changed release/CI freshness before writing. A still-valid
record keeps its reviewed digest; post-operation verification uses the current time.
See [maintenance assessment](MAINTENANCE_ASSESSMENT.md).
The proposed profile uses the accepted-profile syntax for review; it is **not
accepted** until you deliberately supply it through `--profile`.

Save the reviewed `proposed_profile` object as `/work/accepted-profile.json`, then:

```sh
govkit migrate preview --target /work/service \
  --profile /work/accepted-profile.json --json > /work/approved-preview.json

govkit migrate apply --target /work/service \
  --profile /work/accepted-profile.json \
  --expected-digest <digest-from-approved-preview> --json
```

Keep preview/profile output outside the target when possible: adding or editing a
file within the inspected tree changes the preview's identity. Application rereads
inputs and recomputes operations; it never executes a saved list of actions. A
changed marker, contract, extension, pipeline, source profile, destination or pack
requires a fresh preview. The digest identifies the exact proposal, not its
reviewer's identity. Use the project's normal review/authorization process.

The explicit mapping retains legacy intent:

| Existing selection | Proposed capabilities |
|---|---|
| L3 | Application governance |
| L4 | Application governance and Gherkin delivery |
| L5 | Application governance, Gherkin delivery and LLM evaluation |

Agent, project type, CI and selected stack remain explicit. The proposal references
existing architecture documents and records the complete original marker, including
calibration and opt-in authority settings. Current bundled manifest selections are
reference evidence; they do not prove that an older release installed identical
bytes. All inventoried existing files are preserved, including edited contracts,
custom extensions, instructions, workflows and pipelines. No exemplars or fresh
legacy bundle are copied over them.

### Architecture contracts

The proposal does not select the `architecture-contracts` pack. A migrated project
already holds its contracts, and they stay where they are. A person may add the
capability to the reviewed profile, for example so that a contract added in a later
GovKit version is written. The preview then lists each contract with one action:

| Action | Meaning |
|---|---|
| `left` | The file is there and is not the pack's bytes. Every Markdown contract a level install wrote is `left`, because it carries the editable header. It is not changed |
| `current` | The file already holds the pack's bytes, for example a schema. It is not changed |
| `write` | The file is absent. Applying the migration writes the pack's version |

- `left` is not an error and does not stop the migration.
- The files are chosen by the profile's project type and stack. The proposal copies
  both from the marker.
- A contract the migration wrote is a project file. The lock and the receipt do not
  own it, and rollback leaves it in place (see below).
- `govkit apply`, `govkit upgrade` and `govkit stack apply` afterwards leave every
  contract the pack lock lists.
- `.govkit/skill_context.yaml` is preserved. With the marker in place,
  `govkit calibrate` still reads the marker.

Missing/unknown marker versions, pre-0.7 level meanings, obsolete `ui`, unsupported
options and native-skill collisions require focused reconciliation. Use the existing
`upgrade --migrate-levels` flow for the old pre-0.7 level swap first. An already
partially declarative installation without a migration receipt is protected;
reconcile it using the existing profile/pack tools. Local legacy extensions stay
in place; this command does not automatically convert them into executable packs
or infer their semantics. Capability providers are selected from the bundled
catalog; unsupported additional selections remain unresolved.

## Installation and enforcement are separate

A ready preview means its metadata operations can be applied. It does not mean
legacy checks pass or that any CI gate is active. The preview includes read-only
local conformance findings, observed discovery evidence and bounded coverage.
After applying, GovKit reruns repository conformance and returns `verification`,
`controls`, `remaining` and canonical `maintenance` verification. Maintenance
separates resolved, remaining, unverified and new recommendations. Changed-policy
or incomplete evidence cannot establish resolution. `enforcement_parity` stays false. A broken extension,
missing schema, skipped LLM evaluation or unknown approval is not repaired by
writing profile metadata.

The accepted profile carries an always-applicable `legacy-migration` workflow:
legacy doctor/features/extensions/approval checks remain obligations. Additional
`migration:legacy-controls`, `migration:custom-controls`, `migration:ci-enforcement`
and `migration:authority` obligations preserve unmapped legacy semantics and
provider enforcement as unknown. They are deliberately blocking when no trusted
provider is configured. They are not executable-pack declarations, and a successful
pack installation does not satisfy them. Retain and reconcile these controls under
accepted policy; a task label cannot waive them. An absent authority configuration
or an explicit `source: none` adds no authority obligation; `source: pdg` retains it.
Unknown nonempty legacy authority configurations remain unresolved obligations.
No PDG connection is made or enabled.

Migrated repositories can use `govkit request plan` and the verified installed
request-planning guidance. Actual-change conformance still requires the independently
accepted policy checkout and providers described in
[CHANGE_CONFORMANCE.md](CHANGE_CONFORMANCE.md). Missing providers stay unknown.
[Canonical maintenance](MAINTENANCE_ASSESSMENT.md) already feeds migration
preview and post-operation verification. [Provider admission and evidence](PROVIDER_EVIDENCE.md)
can supply CI observations to that assessment, while imported success claims
and absent protected-caller evidence remain unknown.

## Idempotence and rollback

A second application of the same reviewed profile is a no-op if its migration-owned
resources remain intact. The receipt `.govkit/migration.json` records the original
marker layout, preserved file digests/modes/timestamps, created resources and the
proposal digest. `.govkit/migration-source.json` preserves configuration provenance
and source references. Existing `.govkit/marker.json` is unchanged; a legacy flat
`.govkit` file is relocated byte-for-byte into that directory without changing its
stored version, authority, permissions or modification time.
The receipt and source record, which duplicate marker data, use owner-only
permissions instead of inheriting a potentially permissive default file mode.

```sh
govkit migrate rollback --target /work/service \
  --expected-digest <original-migration-digest> --json
```

Rollback derives ownership from the verified profile/pack lock, checks every
created resource's bytes and modes, and removes only migration-created files and
empty directories created for them. It restores a flat marker's original bytes and
metadata when applicable. User edits to migrated resources block rollback; reconcile
or back up those edits first. Other later user files and directories are preserved.
A changed flat marker (including permissions or modification time) or additional
metadata prevents destructive layout reversal.

A project file that the migration wrote for a selected pack, such as a missing
architecture contract, is not removed by rollback. The receipt lists it under
`project_files`, the rollback result names it under `project_files_kept`, and an
edit to it does not block the rollback. Delete it by hand if it is not wanted.

Writes are atomic per file and roll back caught failures, including a failed flat
marker restoration. This is not a concurrent-writer transaction or a crash-recovery
journal. Keep a normal repository/filesystem backup before authorizing migration;
stop other writers during application and rollback. Receipts and digests are local
consistency records, not signed approval or tamper-proof evidence.

## Bounds and compatibility

The snapshot allows 8,192 entries, 4,096 regular files, 2 MiB per file, 64 MiB total
and 20 directory levels. Symlinks and special files in measured scope fail closed.
`.git`, `.venv`, `venv`, `node_modules`, `vendor`, `dist`, `build`, `__pycache__`,
`.pytest_cache` and `.ruff_cache` are excluded by directory/file name. They are not
migrated or assessed. Discovery has its own smaller limits, shown in the report;
incomplete discovery is never complete policy understanding. Existing destinations
remain protected even outside the snapshot. There is no implicit network lookup,
dependency installation, project-test execution or external transmission.

Updating the **developer CLI package** changes the executable and available bundled
catalog. It does not refresh a repository. Migrating or running **profile/pack
operations** changes repository metadata/resources; it does not update the CLI.
Later resource refreshes need their own reviewed pack previews and verification.

New adoption uses [explicit capabilities](CAPABILITY_ONBOARDING.md).

## Deprecation and retirement policy

The maintainer has approved this boundary for level-based legacy inputs:

| | |
|---|---|
| **Inputs covered** | `govkit apply` and `govkit upgrade` level-based installs, the `--level` flag (`apply`, `init`, `fix init`, `validate`), legacy variant and flat agent manifests, and `.govkit/marker.json` (or a pre-0.10 flat `.govkit` file) as the configuration source for legacy commands |
| **Warning starts** | 1.0.0 |
| **Support during 1.x** | Every covered input stays supported and optional, with unchanged behavior and continued fixes. Nothing is removed in a 1.x release |
| **Earliest removal** | 2.0.0, released no sooner than six months after 1.0.0 **and** after at least two minor releases (1.1.0 and 1.2.0) carrying the warning, whichever is later |
| **Before removal** | Profile/pack equivalents for features that are configurable only through the marker or a level ship during 1.x ([#220](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/220)): PDG authority checks, stack overlays, feature/fix scaffolding and extension/evidence project facts. An input whose equivalent has not shipped is not removed |
| **Announcement** | This guide, the README and the CHANGELOG |

From 1.0.0, a command that consumes a covered input prints a one-time notice on
stderr naming the boundary. Its exit status and output are otherwise unchanged.
Set `GOVKIT_NO_LEGACY_WARNING=1` to suppress it, for example in CI logs. The
replacement commands (`migrate`, `discover`, `profile`, `pack`, `request`, `conform`,
`maintain`, `posture` and `pipeline`) do not print it.

Migration keeps the legacy marker in place, so legacy commands run against a
migrated repository still print the notice. That is accurate: they still depend on
a deprecated input. PDG authority verification remains off (`authority.source:
none`) unless a project opts in, and its CI gate keeps asserting the expectation
with `--require-authority`.

Removal is a separate reviewed change in 2.0.0, announced in the CHANGELOG once the
conditions above are met. Reaching a date does not delete anything automatically.

The executable pilot is [tests/wheel_migration_smoke.py](../tests/wheel_migration_smoke.py).
It installs real L3/Codex, L4/Claude Code and L5/Copilot bundles into isolated fixtures,
preserves customizations, exercises the new request path, and verifies both drift
rejection and rollback with runtime-only dependencies.
