# Verification run example

`verification-run.json` is what `govkit verification-run build` writes for the feature in `../evidence-report/`, with that example's result files and record.

Its baseline is the feature's own `acceptance.feature` and `eval_criteria.yaml`: the feature equals its baseline. The document shows five results that are sent and three left out as `no-result`, with no drift. `build` exits 0 for it.

`verification-run-drift.json` is the same build against another baseline, `acceptance.baseline.feature`, which lacks one scenario and holds another with different text. The feature has drifted: `drift` lists one `added` and one `revised` scenario, the feature is left out whole as `definition-changed`, `request` is null and `build` exits 3.

The feature file has no `Background`, so its digests are the same under both versions of the graph's revision digest contract, and the graph could not tell which version this run was built under. The document states version 2, the default, and so does `request`: the graph compares it with the version its baseline was indexed under.

`request.definition` states all eight requirements of the feature, the five with a result and the three without. A request that states its definition needs a graph on verification run contract version 3, so the document states `contract_version` 3. The two evaluation results carry their measured scores. `scores_left_out` is empty: each criterion has one measurement the graph accepts.

`verification-run-agent-runs.json` is the first build again with `--run-record` naming the `loop-engineering` pack's example record, `extensions/loop-engineering/examples/run-record.json`. The results are the same. `request.agent_runs` holds one self-reported agent run of two rounds for the feature, `agent_runs_left_out` is empty and `summary.agent_runs` counts them. `build` exits 0 for it.

Only `request` would be sent to the Product Definition Graph. `tests/test_verification_run.py` rebuilds all three files from their inputs and compares them; `tests/wheel_evidence_smoke.py` validates them from a clean wheel.

The repository, run reference, addresses, commit and time identify nothing outside this example.
