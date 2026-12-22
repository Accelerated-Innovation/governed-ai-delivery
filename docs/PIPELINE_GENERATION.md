# Reusable provider entry points

`govkit pipeline preview`, `generate`, and `check` manage a small reusable GitHub
composite action or Azure step template. Both call the same common conformance
engine against explicit prepared inputs. Existing workflows remain in place.

Optional [provider admission and evidence](PROVIDER_EVIDENCE.md) bind supported PR
events before execution and feed canonical maintenance. External required-check
configuration remains caller-owned. Generated files do not activate a pipeline or
establish that a control ran or is enforced.

## Review and generate

Create accepted settings independently of the profile:

```json
{
  "schema_version": 1,
  "govkit_version": "0.22.0",
  "execute_checks": ["project:tests", "llm-exact-match"]
}
```

Use the exact release you intend to provision. It must contain these entry-point
features, which first shipped in 0.22.0. Preview resolves compatibility from the
supplied packs and checks exact version syntax; it does not query package servers
or authenticate a release. The caller provisions the isolated runtime and any
test tools/dependencies. Generation performs no installation or network access.

Execution opt-ins are explicit, unique check IDs (at most 128). An empty list is
valid: required executable checks remain skipped/unconfigured until enabled,
rather than silently passing. Enabled project/pack commands remain trusted,
unsandboxed execution under the existing conformance contract.

The list is a reusable execution allowlist. The common engine validates configured
IDs, resolves the accepted request against trusted policy and actual changes, and
executes only applicable opted-in checks. A full-feature-only check or
`defect:eligibility` may remain enabled for other requests without running there.
Pack argument mappings are validated before inapplicable entries are excluded;
unknown IDs and malformed arguments still fail. Required checks are never removed
by this filtering. Direct local execution selections remain strict by default.

```sh
govkit pipeline preview --target /work/service \
  --profile /work/accepted/profile.json --settings /work/accepted/pipeline.json --json
govkit pipeline generate --target /work/service \
  --profile /work/accepted/profile.json --settings /work/accepted/pipeline.json \
  --accept-digest REVIEWED_PREVIEW_DIGEST --json
govkit pipeline check --target /work/service \
  --profile /work/accepted/profile.json --settings /work/accepted/pipeline.json --json
```

The default profile is `TARGET/.govkit/profile.yaml`. Additional `--pack-source`
paths supply explicit local snapshots. The profile chooses `github` or `azure`.
Preview includes the exact generated content, catalog, pins, required caller
configuration and proposed file operations. It writes nothing. Generation requires
the digest of the exact current preview, including source bytes and destination
bytes/modes/timestamps. Reconcile inputs and preview again after a change.

| Provider | Generated reusable file |
|---|---|
| GitHub | `.github/actions/govkit-conformance/action.yml` |
| Azure | `ci/azure/govkit-conformance.generated.yml` |

`.govkit/pipeline-lock.json` records replayable generation inputs and content.
An existing unmanaged file, edited template or invalid/edited metadata remains
protected. There is no force-overwrite option. Provider switches require explicit
reconciliation of the existing integration. Generation leaves it in place. Before [removing GovKit](UNAPPLY.md#disconnect-ci-and-pdg), review and retire generated entry points and their callers with the CI owner.
Unmodified generated files can update after a newly approved preview. Repeated
generation of the same state preserves bytes and timestamps.

Writes are individually atomic, staged and rechecked before replacement. Caught
failures restore completed files and ordinary modes/timestamps; newly created
empty directories are removed. Generation opens directory components without
following symlinks, then uses those directory handles for staging, replacement,
rollback and cleanup. Swapping a pathname to an outside symlink cannot redirect
these writes. Generation requires platform support for these operations and
rejects symlinked target ancestors; unsupported platforms fail before writes.
This is not a concurrent-writer transaction or
crash-recovery journal. Concurrent edits that prevent safe rollback are reported,
not overwritten. Local inputs and generated metadata are bounded to 4 MiB;
encoded runtime bindings are bounded to 64 KiB. Oversized proposals fail before
writes, so generation cannot create a record that its reader cannot consume.

## Prepared runtime inputs

The trusted caller supplies these values to either provider entry point:

| Input | Contract |
|---|---|
| `python` | Absolute executable path to an isolated Python with the exact pinned GovKit build |
| `target` | Absolute path to the inspected Git checkout |
| `policy_target` | Absolute path to a separate, caller-trusted accepted profile and installed pack closure |
| `request` | Absolute path to the caller-accepted normalized request JSON |
| `base` | Full 40- or 64-character trusted Git base commit SHA, already available locally |
| `pack_arguments` | Optional absolute path to a JSON mapping of check IDs to argument arrays |
| `observed_at` | Optional explicit timestamp for reproducible replay; does not authenticate CI time |

The caller must prepare complete Git history, accepted intent, independent policy
and pinned resources. Nothing in an editable target workflow authenticates those
inputs. Keep the invocation and its template under independently enforced review;
load reusable definitions from a trusted immutable revision rather than the
unreviewed change. Configure event coverage, minimal permissions, required status
checks and reviewers externally. Do not expose privileged credentials to inspected
project commands. These are caller requirements, not capabilities activated here.

Inputs bind through provider environment values, never shell interpolation. Both
templates run the pinned module with Python isolation. Before executing checks it
verifies the exact installed and lock-recorded GovKit versions, accepted profile
digest and replayed installed pack closure against the generated binding. An old
resolver version in an otherwise unchanged lock requires explicit reconciliation.
It then calls `inspect_change`, which
recomputes requirements from trusted policy and actual Git changes. The catalog is
not an allowlist; request labels, a changed plan and missing prerequisites cannot
waive mandatory checks. Different accepted requests reuse the same entry point.

Output is `change-results/v2` JSON with observation-budget provenance on stdout, with the same exit code
as local conformance. Required failures/unknown/skipped evidence remains failing.
New gate catalogs advertise that result contract. Historical version-1 catalogs,
rendered artifacts and change results still replay with their original digests;
they do not authorize expanded limits. Update readers before collecting version-2
results, and use the normal reviewed pipeline preview/apply flow to reconcile
catalog metadata. Generated scripts continue to call the shared engine.
Results are not automatically uploaded or converted into authenticated provider
evidence. Explicit check commands can have their own side effects.

## Judging the features a change touches

Add one line to the pipeline settings to make the generated entry point judge features:

```json
{
  "schema_version": 1,
  "govkit_version": "0.23.0",
  "execute_checks": ["project:tests"],
  "features": "changed"
}
```

It is off unless set. Regenerate the entry point through the normal preview and apply flow to adopt it.

With the setting, the one engine run also judges every `features/<name>/` directory the change touches. Each gets its own checks, named with the feature: `evidence:feature[07_invoices]` and, when the accepted profile selects them, the feature artifact checks such as `feature:completeness[07_invoices]`. See [one answer for a feature](CHANGE_CONFORMANCE.md#one-answer-for-a-feature-done-continue-or-escalate) for what they check and what each state means.

| What | With the setting |
|---|---|
| Standard output | Still the change-results record, now with the named checks in it |
| Exit status | Still 0 or 1. A feature that is not done fails the run through its required checks |
| Standard error | One line for each judged feature, such as `Feature 07_invoices: CONTINUE` |
| `feature_output` | A new optional input: an absolute path to a new file outside both checkouts |

The `feature_output` file holds one `govkit.feature-verdicts` document: the change results once, and for each touched feature its state (done, continue or escalate), every reason and its evidence report. Its schema is `governance/schemas/feature-verdicts.schema.json`, and `governance/examples/feature-verdict/feature-verdicts.json` is an example.

The caller's job runs the tests and records the results before the entry point:

```bash
pytest --junitxml=junit.xml
govkit evidence --record
# then the generated entry point
```

Limits to know:

- **The caller cannot choose the features.** They come from the change the engine captures.
- **A change that touches no feature judges none.** The record is then the same as without the setting.
- **A feature the change does not touch is not judged.**
- **There is no overall state across features.** Each answer stands alone.
- **The entry point does not record feature evidence.** It can execute the checks the settings enable, such as `project:tests`, but a feature is judged by result files recorded before it starts. Without recorded results a touched feature is not done: it is `continue`, unless another reason, such as a changed definition, makes it `escalate`.

See ADR 0030.

## Provider differences and configuration checks

GitHub emits composite-action metadata with required inputs and a Bash step.
Runtime validation also checks missing values because GitHub's `required` input
metadata alone does not enforce them. Azure emits typed string parameters and a
Bash step template, which an existing pipeline must include. Neither reusable
format owns workflow triggers, job permissions, checkout or branch protection.
Both currently require a Bash-capable Linux/macOS runner; Windows is unverified.
See [GitHub's metadata reference](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax)
and [Azure's template reference](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/templates?view=azure-devops).

`check` compares generated files with the explicit desired profile/settings and
returns `configuration: current`, `missing`, or `drifted`; missing/drifted states
exit unsuccessfully. Malformed/protected metadata produces a validation error.
Execution, activation and enforcement remain `unknown`, even for current files.
Follow-up requirements identify the caller configuration still needed. This result
is configuration-only; use `pipeline evidence` or `pipeline assess` to compare
explicit runtime/provider exports through the canonical maintenance contract.

The [bundled examples](../governance/examples/pipeline/README.md) include paired
golden entry points. Tests run the actual generated scripts against local Git
fixtures for all three agents, both providers, bounded/full-feature/LLM requests
and real failing evaluations. This demonstrates shared-engine behavior and
serialization, not live hosted-provider enforcement.
