# Declarative release readiness

The release candidate is **not complete**. Protected-caller deployment evidence
and consenting-team pilot observations remain open. The legacy compatibility
boundary is approved, announced and integrated through [PR #221](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/221) (`c5c6aa9`). This record maps evidence to the
[implementation plan](declarative-governance-implementation-plan.md#10-release-candidate-definition-of-done);
it does not change release scope, approve publication or start a deprecation clock.

## Interim release 0.29.0 — sealing a behavior contract (2026-12-30)

**0.29.0** adds [`govkit seal-contract`](../docs/COMMANDS.md) (#382) in
[PR #383](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/383)
and the first-baseline reminder in
[PR #380](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/380).
The checks on both PRs passed, including the Windows jobs. The command approves
nothing. All 18 CI templates that install GovKit now use `govkit~=0.29.0`. Pack
minimums, the legacy support window and open criteria for protected enforcement
(#147) and consenting-team pilots (#142) are unchanged.

## Interim release 0.28.2 — specification setup (2026-12-27)

**0.28.2** updates the distributed setup skill and [feature handoff](../docs/DELIVERY_WORKFLOWS.md#bring-a-reviewed-feature)
to use the public specification plugin. Existing project installations need
a reviewed refresh. All 18 CI templates that install GovKit use `govkit~=0.28.2`.
Pack minimums, enforcement, the support window and open criteria are unchanged.

## Interim release 0.28.1 — request planning on preset installs (2026-12-22)

**0.28.1** fixes request planning and change conformance on projects installed
with `govkit apply --preset` (#376) in
[PR #377](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/377).
The PR's checks passed, including the Windows jobs. A preset project still adds
[its architecture contract and conformance configuration](../docs/CHANGE_CONFORMANCE.md#what-a-preset-project-adds).
All 18 CI templates that install GovKit now use `govkit~=0.28.1`. Pack minimums,
the legacy support window and open criteria for protected enforcement (#147)
and consenting-team pilots (#142) are unchanged.

## Interim release 0.28.0 — safe repository removal (2026-12-22)

**0.28.0** adds [reviewed repository removal](../docs/UNAPPLY.md) for
pack-based installations and standalone setup in
[PR #374](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/374).
The [implementation record](GOVKIT_UNAPPLY_PLAN.md#increment-4-implementation-record)
covers recovery, delayed cleanup and compatibility with 0.27.0.
The [implementation checks](https://github.com/Accelerated-Innovation/governed-ai-delivery/actions/runs/50929555969)
passed, including the Windows jobs. All 18 CI templates that install GovKit
now use `govkit~=0.28.0`. Pack minimums, the legacy support window and open
criteria for protected enforcement (#147) and consenting-team pilots (#142)
are unchanged.

## Interim release 0.27.0 — pack-based presets and evaluation handoff (2026-12-21)

**0.27.0** includes the [shared evaluation contract](../docs/SHARED_EVALUATION.md)
and [verified pack installation](PRESET_PARITY.md#increment-4-public-installation-and-migration)
from #370 and #371. Both presets use an accepted profile and lock. The four new
preset packs require 0.27.0. The 18 CI templates that install GovKit now use
`govkit~=0.27.0`. Existing marker installations keep their upgrade path.

The legacy support window and open criteria for protected enforcement (#147)
and consenting-team pilots (#142) are unchanged.

## Interim release 0.26.0 — spec-driven installation presets (2026-12-20)

**0.26.0** adds the `spec-driven` preset to `govkit apply` through
[PR #366](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/366).
Direct and guided installation use the same bundle installer. The 16 CI
templates that install govkit now select `govkit~=0.26.0`. Existing pack
minimum versions and the legacy deprecation schedule are unchanged.

The exclusions for protected enforcement (#147) and consenting-team pilots
(#142) still apply. The open release candidate criteria below remain open.
Published as [v0.26.0](https://github.com/Accelerated-Innovation/governed-ai-delivery/releases/tag/v0.26.0).

## Interim release 0.25.0 — guided setup and contracts through packs (2026-12-19)

**0.25.0** publishes the work merged after 0.24.0 (#305–#364). That covers
guided setup, the `architecture-contracts` pack 1.0.0, the planning skills in
the `gherkin-delivery` pack 1.1.0, the skill context from an accepted profile,
the baseline tag commands, the rename of the commitment side to "contract" and
the `loop-engineering` pack 2.0.0. The source version was set to 0.25.0 in
#351 without publishing, because the gate templates and two packs already
required it.

It is still not the release candidate defined below, and 1.0.0 stays reserved
for that.
- **Exclusions:** the 0.22.0 exclusions (#147, #142) still apply.
- **Open criteria:** every criterion below stays open.
- **Publication:** tagging and publishing need separate maintainer
  authorization.

## Interim release 0.24.0 — feature evidence and loop engineering (2026-12-06)

**0.24.0** publishes the work merged after 0.23.0 (#248–#302). That covers the
feature evidence report and its record, evidence for the features a change
touches, one conformance answer per feature, the `loop-engineering` pack 1.4.2,
verification runs and telemetry export. The source version was set to 0.24.0 in
#302 without publishing, because the gate templates and the `loop-engineering`
pack already required it.

It is still not the release candidate defined below, and 1.0.0 stays reserved
for that.
- **Exclusions:** the 0.22.0 exclusions (#147, #142) still apply.
- **Open criteria:** every criterion below stays open.
- **Publication:** tagging and publishing need separate maintainer
  authorization.

## Interim release 0.23.0 — SOAA Phase A (2026-11-02)

**0.23.0** publishes SOAA Phase A (#226–#242). That covers architecture
experiment records, their checks in `govkit validate`, request planning and
change conformance, the SOAA extension 0.2.0 and its applicability check, and
installed-wheel acceptance of the experiment loop. Release identity 0.23.0 was
decided with the maintainer on 2026-10-19 (Phase A plan, U3).

It is still not the release candidate defined below, and 1.0.0 stays reserved
for that.
- **Exclusions:** the 0.22.0 exclusions (#147, #142) still apply.
- **Acceptance evidence:** synthetic fixtures only.
- **Open criteria:** every criterion below stays open.
- **Publication:** authorized by the maintainer and completed on 2026-11-02.
  The release PR [#243](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/243)
  merged as `68cbdbe`. Tag `v0.23.0` and the GitHub release triggered publish run
  41533545298, which uploaded the wheel and the sdist. The PyPI wheel's SHA-256
  `546c5e1164b85ad060caa2f2cb636b226fec8dc622c85c00f416c6d8fa498e54` matches the
  reviewed local build. A clean install reports 0.23.0. Publication does not
  satisfy any open criterion below.

## Interim release 0.22.0 — maintainer scope decision (2026-10-08)

The maintainer decided to publish **0.22.0** before the release candidate is
complete. Teams already use GovKit for spec-driven development, and this release
gives them everything merged since 0.21.1. It is **not** the release candidate
defined in this record, and 1.0.0 stays reserved for it.

Explicitly excluded from 0.22.0:

- **Protected enforcement evidence** (#147). Enforcement relies on teams following
  their pipeline deployment policy. GovKit does not claim that a label or path
  filter cannot skip required controls; that remains unknown.
- **Consenting-team pilot observations** (#142).

Consequences:

- The legacy deprecation notice stays dormant (it activates at 1.0.0), and the
  removal clock does not start.
- The changelog's "Scope of this release" section states both exclusions.
- Every open criterion below stays open; this decision does not satisfy any of
  them.


PR [#211](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/211)
merged as `09c97d8d9e2739f6e3b11c56a4dc0f27abdb534d`, tree-identical to its final
head `feefc0ccb8aa676483874eac5ba6ab400552ac57`.
All six final-head checks passed in
[Tests run 36257282887](https://github.com/Accelerated-Innovation/governed-ai-delivery/actions/runs/36257282887):
Python 3.11/3.12 fast suites, the e2e/toolchain tier, the Linux wheel job and both
Windows deep-path wheel jobs. This verifies the source build labeled `0.21.1`;
it does not establish that a published package with that version contains these changes.
New commits require their own applicable checks before release.

Qodo's completed run `1275981` reviews implementation
`d2bf4c3a76711ba1d78fa05fa7973cca6c9e3c1d`. Its decision-record finding has attribution
`implemented` after remediation `916327a`; this is not a completed review of the
final head. Local pre-PR review retains the recorded repository
authorization blocker under the support/no-retry handoff.

PR #205's intermittent defect-pilot comparison failure remains unexplained.
PR #206 fixes the separately reproduced inherited-`CI` test gap and preserves
exact report and file-integrity assertions with better diagnostics. Its successful
CI run and the prior macOS/Linux repetitions do not prove the original flake fixed.
Any recurrence needs the report diff or changed-file diagnostic, exact commit,
interpreter and run reference; do not weaken evidence hashes or hide it with a retry.

## Release checklist evidence

“Verified” below means the stated automated/local scope, not live adoption or
provider authentication. The implementation plan owns the checkboxes.

| Plan criterion | Evidence and current limit |
|---|---|
| I00–I13 exit criteria | Open: the [execution ledger](declarative-governance-implementation-plan.md#11-execution-ledger-and-handoff) records delivered increments; I10 now has an authorized private consumer bootstrap with passing offline CI; protected enforcement and I13 retirement/team observations remain incomplete. |
| Included feature acceptance reconciled and satisfied | Open: [#147](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/147) and epic [#142](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/142) retain their unchecked criteria. [#149](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/149)'s last criterion, the retirement boundary, is satisfied by [PR #221](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/221) and checked in the plan. Updating the issue's own checkbox and closing it are left to the maintainer. |
| Legacy compatibility and customization preservation | Verified for frozen selections and representative real L3/L4/L5 installs: [migration tests](../tests/test_migration.py), [wheel migration pilot](../tests/wheel_migration_smoke.py), historical native-lock replay and [migration/rollback guidance](../docs/LEGACY_MIGRATION.md). Unsupported legacy inputs require reconciliation. |
| Independent capability/workflow combinations across agents | Verified by [workflow tests](../tests/test_workflows.py), [pack tests](../tests/test_capability_packs.py), [three-agent pack wheel pilot](../tests/wheel_pack_smoke.py) and [request wheel pilot](../tests/wheel_workflow_smoke.py). This is fixture coverage, not a claim about every custom pack combination. |
| Useful brownfield setup without full calibration | Automated adoption/source-preservation scenarios pass in [discovery tests](../tests/test_discovery.py) and [onboarding tests](../tests/test_capability_onboarding.py); usefulness in actual familiar/unfamiliar repositories still needs consenting-team observations. |
| Independent controls and actual-diff bypass prevention | The [actual-change tests](../tests/test_change_conformance.py) cover required controls, sensitive/out-of-scope changes and real failing evaluations. Deployment/path-filter/reviewer enforcement remains open in #147. |
| Four-dimensional maintenance with honest freshness | Verified by [maintenance tests](../tests/test_maintenance.py), [inventory tests](../tests/test_maintenance_inventory.py), [freshness regressions](../tests/test_migration_freshness.py) and [runtime-only maintenance pilot](../tests/wheel_maintenance_assessment_smoke.py). Unavailable provider facts remain unknown. |
| Provider limits, provenance and reporting privacy | Verified by [provider evidence tests](../tests/test_pipeline_evidence.py), [posture tests](../tests/test_posture.py), [change posture tests](../tests/test_change_posture.py) and [aggregation tests](../tests/test_posture_aggregate.py). Imported exports are not authenticated evidence. |
| Clean wheel and required CI/toolchain checks | Verified for the baseline/run above. Windows coverage is the bounded deep-path install/entrypoint/pack-loading scenario; generated-provider writes require supported POSIX filesystem operations and are not certified on Windows. |
| Pilot findings, migration/rollback and deprecation records | Migration/rollback guidance and verified reported defects are recorded. The maintainer-approved [deprecation policy](../docs/LEGACY_MIGRATION.md#deprecation-and-retirement-policy) is announced in the README and CHANGELOG with a tested one-time notice ([legacy deprecation tests](../tests/test_legacy_deprecation.py)), integrated through [PR #221](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/221). Actual adoption observations remain open; the [pilot protocol](../docs/ADOPTION_PILOT.md) is not collected evidence. |
| Real shipped commands and skill references | Verified by [tutorial inventory tests](../tests/test_onboarding_inventory.py), [executable onboarding tests](../tests/test_capability_onboarding.py), [native wheel checks](../tests/wheel_native_skills_smoke.py) and the current documentation reconciliation. These checks do not validate every arbitrary prose claim. |
| Reviewable release candidate | Open until the preceding incomplete criteria have evidence or an explicit recorded scope decision. Merging and publication require their own authorization. |

## Inputs that close the remaining work

| Input owner | Required record | Acceptance it supports |
|---|---|---|
| Repository/platform maintainer | Chosen GitHub/Azure consumer, protected caller and policy revision, accepted request/base/head identity, pinned runtime and pack inputs, actual run references, required-status/reviewer settings, and trigger/path coverage. Include passing and failing cases showing required security, architecture, evaluation and approval controls cannot be omitted by a label or path filter. Preserve unsupported events and unauthenticated observations as unknown. Follow [provider evidence](../docs/PROVIDER_EVIDENCE.md). | #147's remaining enforcement criterion; relevant #142 scenarios. |
| Consenting pilot team | Team-reviewed aggregate observations for the applicable existing-service/MCP/LLM and workflow scenarios, with comparison method, setup versus recurring effort, useful/noisy findings, missing responses and uncertainty. Follow the [voluntary protocol](../docs/ADOPTION_PILOT.md); synthetic fixtures and review counts do not substitute for this record. | #142 adoption/usefulness acceptance and I13 feedback. |
| Release maintainer | **Supplied 2026-10-07:** warnings start in 1.0.0. Every legacy input stays supported and optional throughout 1.x. The earliest removal is 2.0.0, at least six months and two warning-carrying minor releases after 1.0.0, and only after the marker-only profile equivalents tracked in [#220](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/220) ship. Announced in the README and CHANGELOG. Later deletion is a separate change. | #149's remaining compatibility criterion and I13 retirement policy. |

The maintainer has selected a private consumer repository, and its offline
bootstrap PR has a passing hosted response-contract check. That selection does
not establish participant consent, protected enforcement or a release boundary.
Keep private repository coordinates and evidence in its private pilot record.
Use appropriately restricted evidence references rather than copying credentials,
source, prompts, tickets or individual work records here.
A caller-supplied all-true provider JSON does not close the enforcement criterion.

## Scope and next action

PR #211 is integrated with all six final-head checks passing, accepting
[ADR 0018](decisions/0018-trusted-git-observation-budgets.md) for implementation.
I10d1 centralizes and validates internal capture limits before Git I/O, preserving
default records. Current configuration still rejects the setting; production
callers keep their defaults and the consumer blocker remains.

I10d2 must implement and verify all observer/admission/replay boundaries together
before enabling a nondefault accepted policy. The private bootstrap was last
verified open with its offline baseline passing and is untouched by I10d1.
Independently review/merge the consumer bootstrap;
then select its policy and protected caller. Live bypass trials and consenting
team observations follow the reviewed setup. The offline response-contract cases
and direct-function feasibility trial do not supply that evidence.

The maintainer set the legacy warning/removal policy on 2026-10-07. It merged
through [PR #221](https://github.com/Accelerated-Innovation/governed-ai-delivery/pull/221) as `c5c6aa9`, tree-identical to final head `69d2917`.
All six checks passed at the final head ([Tests run 37687342030](https://github.com/Accelerated-Innovation/governed-ai-delivery/actions/runs/37687342030)) and on merged
`main` ([Tests run 37690285432](https://github.com/Accelerated-Innovation/governed-ai-delivery/actions/runs/37690285432)). The notice is dormant until the 1.0.0 version
bump. Profile equivalents for the marker-only features are tracked separately in
[#220](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/220)
and are a prerequisite for 2.0.0, not for 1.0.0. Keep the original parity flake
visible. Review new evidence against the exact remaining
criteria and update the plan and issues together; never infer acceptance from an
issue or PR being closed.

The adjacent Langfuse/evidence-authoring issues and undefined FeaturePeers work
are not silently added to this release. Their scope can be selected explicitly,
and FeaturePeers needs a definition before architecture or a pack is proposed.
