# Verification run example

`verification-run.json` is what `govkit verification-run build` writes for the feature in `../evidence-report/`, with that example's result files and record.

Its baseline is the feature's own `acceptance.feature` and `eval_criteria.yaml`: the feature equals its baseline. The document shows five results that are sent and three left out as `no-result`, with no drift. `build` exits 0 for it.

`verification-run-drift.json` is the same build against another baseline, `acceptance.baseline.feature`, which lacks one scenario and holds another with different text. The feature has drifted: `drift` lists one `added` and one `revised` scenario, the feature is left out whole as `definition-changed`, `request` is null and `build` exits 3.

The feature file has no `Background`, so its digests are the same under both versions of the graph's revision digest contract, and the graph could not tell which version this run was built under. The document states version 2, the default. The version is not part of `request`.

The two evaluation results carry their measured scores, so the request needs a graph on verification run contract version 2 and the document states `contract_version` 2. `scores_left_out` is empty: each criterion has one measurement the graph accepts.

Only `request` would be sent to the Product Definition Graph. `tests/test_verification_run.py` rebuilds both files from their inputs and compares them; `tests/wheel_evidence_smoke.py` validates them from a clean wheel.

The repository, run reference, addresses, commit and time identify nothing outside this example.
