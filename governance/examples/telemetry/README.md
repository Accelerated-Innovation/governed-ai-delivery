# Telemetry export example

`logs.jsonl` and `metrics.jsonl` are what `govkit telemetry build` writes for
`../evidence-report/evidence-report.json`:

```sh
govkit telemetry build --report governance/examples/evidence-report/evidence-report.json \
  --logs-output /work/evidence-logs.jsonl --metrics-output /work/evidence-metrics.jsonl
```

A test keeps the two files equal to the real output. `collector.yaml` is a
Collector configuration that reads them. See `docs/TELEMETRY_EXPORT.md`.
