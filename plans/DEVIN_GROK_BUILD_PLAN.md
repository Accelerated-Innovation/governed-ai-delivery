# GovKit agent support and migration roadmap

## Milestone 1 — Grok Build and Devin

The [Milestone 1 implementation plan](MILESTONE_1_DEVIN_GROK_BUILD_PLAN.md) is the **source of truth** for scope, work order, decisions, verification and status for [#386](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/386) and [#385](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/385). Update that file as implementation proceeds. The [architecture review](GOVKIT_ARCHITECTURE_REVIEW_385_386.md) records the supporting evidence.

## Milestone 2 — Legacy retirement

Replace the preset adapter's Level 4/5 selection with direct pack declarations before removing the legacy assets it reads. Preserve existing locks and verify the resulting selections independently. The migration proposal below is separate from Milestone 1.

### Separate work to complete migration

The current [migration guide](../docs/LEGACY_MIGRATION.md) describes a reversible adoption step. Existing `govkit upgrade` keeps a marker-only install on the legacy path. A successful full preset migration still retains the marker, existing native guidance and legacy checks. I verified that a normal upgrade then refuses the mixed state on both Level 4 and Level 5. Do not instruct users to remove the marker by hand.

**Proposed outcome.** A previously migrated project can reach a verified profile-only state, upgrade to a later distribution and preview removal without losing team edits or weakening governance. Track this separately from the two agent enhancements and coordinate with [#220](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/220).

1. **Reuse migration preview and apply.** Keep Level 3 on application governance unless the team explicitly opts into additional capabilities. Map Level 4 to `spec-driven` and Level 5 to `genai`. Preserve agent, project type, stack, CI, calibration, authority, extensions and custom checks. Keep a change of agent as a separate reviewed operation.
2. **Preview finalization.** Propose a distinct `migrate finalize` operation, initially read-only. Compare the marker, migration source and receipt, approved profile, lock and actual files. Classify each retained item as provably managed, team-owned or unresolved. Show any missing replacement checks, authority decisions or CI evidence. Unresolved obligations block completion. Give users of `upgrade` a precise next action for the detected state.
3. **Apply only a reviewed transition.** Recompute the preview and require its digest before writes. Reuse existing protected writes and rollback. Preserve team files and edits outside managed blocks. Establish independent profile provenance, resolution, pinned resources and truthful installation history. Archive legacy recovery evidence outside the active metadata paths only after verifying the replacement. Recover safely from an interrupted transition.
4. **Prove the end state.** Test old flat and directory markers, an already migrated project, edited guidance, stale approval, an interrupted write and rollback. Require successful pack verification, retained controls, repeatable refresh and a subsequent version upgrade without consulting a marker. Check removal preview preserves team files. Cover Level 3 as a minimal profile with its applicable pack refresh, avoiding a forced increase in scope.

Keep current users supported under the [published policy](../docs/LEGACY_MIGRATION.md#deprecation-and-retirement-policy). Deprecation warnings start at 1.0.0. Retirement requires the documented timing and replacement conditions. No schedule change is proposed here.
