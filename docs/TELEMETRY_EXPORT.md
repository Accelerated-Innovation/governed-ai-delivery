# Telemetry export

`govkit telemetry build` writes saved evidence reports as OpenTelemetry files: one file of events and one of metrics, in the OTLP JSON Lines format. An OpenTelemetry Collector that you run reads the files and sends them to your backend.

GovKit sends nothing. The command opens no connection, needs no OpenTelemetry package and reads no clock.

```bash
pytest --junitxml=junit.xml
govkit evidence --target . --record
govkit evidence --target . --feature 07_invoice_approval --json > ../report.json
govkit telemetry build --target . --report ../report.json \
  --logs-output ../evidence-logs.jsonl \
  --metrics-output ../evidence-metrics.jsonl
```

```
Telemetry export: 1 feature(s), 9 event(s), 0 left out.
GovKit sent nothing. A Collector you run reads the files.
```

Give `--report` once for each feature. Each output must be a new file outside the target. An existing file is never replaced, and a new file inside the target would make the recorded results stale. An output path that passes through a symbolic link is refused; on macOS that includes `/tmp` and `/var`, so give the resolved path.

## Exit status

| Status | Meaning |
|---|---|
| 0 | Both files were written |
| 1 | No report had recorded results. Nothing was written |
| 2 | The export could not start: an unusable report, two reports for one feature, one event too large for a line, or an output that cannot be created |

When the logs file is written and the metrics file then fails, the logs file stays and the message names it. GovKit deletes no file; remove it before you try again.

## The events

The logs file holds one log record for each feature and one for each scenario or criterion. Each has an event name.

| Event name | One for each | Body |
|---|---|---|
| `govkit.evidence.feature` | Feature | The feature name, its outcome and its counts, such as `2 passed, 2 failed, 0 error, 1 skipped, 2 missing, 1 owed of 4 scenarios and 4 criteria` |
| `govkit.evidence.result` | Scenario or criterion | Its title and its outcome |

The time of every event is when the results were recorded (`provenance.recorded_at` in the report). Two builds from the same report are identical.

The severity is `INFO` for a pass, `WARN` for skipped, missing, owed or inconclusive, and `ERROR` for failed or error.

| Attribute | On | Value |
|---|---|---|
| `govkit.feature.name`, `test.suite.name` | Both | The feature directory's name |
| `govkit.provenance.state` | Both | `current`, `stale` and the other states of the evidence record |
| `vcs.ref.head.revision` | Both | The recorded commit |
| `govkit.feature.outcome` | Feature | `PASS`, `FAIL`, `INCONCLUSIVE` or `ERROR` |
| `test.suite.run.status` | Feature | `success` for `PASS`, `failure` for `FAIL`, absent otherwise |
| `govkit.feature.content_digest` | Feature | The digest of `acceptance.feature` |
| `govkit.summary.<count>` | Feature | The eight counts of the report's summary |
| `govkit.requirement.id`, `govkit.requirement.revision_digest` | Result | The identifier and revision the Product Definition Graph uses |
| `govkit.result.kind` | Result | `test` or `evaluation` |
| `govkit.result.outcome` | Result | `passed`, `failed`, `error`, `skipped`, `missing` or `owed` |
| `govkit.result.title`, `govkit.result.note` | Result | The scenario or criterion title, and the note GovKit wrote, when there is one |
| `test.case.name`, `test.case.result.status` | Scenario | The requirement identifier; `pass` or `fail`, absent for another outcome |
| `govkit.result.binding`, `govkit.result.test_count` | Scenario | How tests were matched, and how many |
| `gen_ai.evaluation.name`, `gen_ai.evaluation.score.label` | Criterion | The criterion's name; `pass` or `fail`, absent for another outcome |
| `gen_ai.evaluation.score.value` | Criterion | The measured value, when the criterion has exactly one measurement |
| `govkit.measurement.count`, `.unit`, `.metric`, `.sample_size` | Criterion | The number of measurements, and the one measurement's unit, metric name and sample size |
| `govkit.result.execution_class` | Criterion | `free`, `paid` or `human` |

## The metrics

The metrics file holds two gauges. Their time is the same recorded time.

| Metric | Unit | Attributes | Value |
|---|---|---|---|
| `govkit.evidence.features` | `{feature}` | `govkit.feature.name`, `govkit.feature.outcome`, `govkit.provenance.state` | 1 |
| `govkit.evidence.results` | `{result}` | `govkit.feature.name`, `govkit.result.outcome`, `govkit.provenance.state` | The number of results with that outcome. All six outcomes are written, zero included |

A scenario, a criterion and a commit are never metric attributes. Backends bill metrics by the number of attribute combinations, and these would grow without limit. Scores are on the events for the same reason.

## What leaves the repository

- **In the files:** feature names, requirement identifiers, digests, outcomes, counts, scores, the recorded commit, and the text GovKit shows a person: the title of each scenario or criterion, and its note.
- **Never in the files:** test names, class names, file paths, tags, result-file digests and the working tree digest. The report holds no failure message from a test, so none is exported. The report's own summary line is not copied either: when results are stale it names the result file that changed.

Titles are text your team wrote. Read the files before you send them somewhere new.

## What is left out

A report with no evidence record has no recorded time, and is left out with the reason `not-recorded`. Run the tests and `govkit evidence --record`, then write the report again.

A report whose results are no longer current is exported. Its events and data points carry `govkit.provenance.state` with the value `stale`, so a dashboard can leave them out.

## Reading the files with a Collector

`governance/examples/telemetry/collector.yaml` is a configuration for the Collector's `otlp_json_file` receiver. It reads the two files and prints what it received. Replace the `debug` exporter with the exporter for your backend.

- The receiver is in the Collector's contrib distribution, not the core one.
- Set `start_at: beginning`. The default reads only lines added after the Collector starts.
- Set `include_file_name: false`, or the receiver adds a `log.file.name` attribute to every record.
- Logs and metrics need a file each. The OTLP file format allows one kind of data in a file.
- A large export has several lines in each file. The receiver reads a line of at most 1 MiB unless you configure it, so GovKit keeps every line under 512 KiB. Each line is a complete OTLP document.

## What follows the conventions, and what does not

The attribute names were checked against the OpenTelemetry semantic conventions on 2026-11-30, version 1.45.0, and each file names that version as its schema.

- `test.*` and `gen_ai.evaluation.*` are in development there, and `vcs.*` is a release candidate. They can change, and this export will follow.
- The conventions define no metric for test results. Both metrics and every `govkit.*` name are GovKit's own.
- `gen_ai.evaluation.*` is used for every criterion, including one that measures something other than a model's output, such as latency.
- `test.case.name` holds the requirement identifier. A scenario can be bound to several tests, and test names are not exported.

## What was tried, and what was not

- On 2026-11-30 the Collector contrib image 0.166.0 read both bundled example files with no network, and wrote out what it received. Apart from the added `log.file.name`, it equalled what GovKit wrote: 9 events and 2 metrics.
- The same day it read an export of 120 copies of the example feature, 3 lines of events and 1 of metrics, and printed all 1080 events and 840 data points.
- No backend was tried. A backend can still refuse or reshape an attribute.
- The OTLP file format and the `otlp_json_file` receiver are not stable yet. Check their documentation when a Collector refuses a file.
- Nothing checks the files against the semantic conventions by machine.

## What an export is not

It is a copy of the report in another format. It is not evidence that a test ran, and a passing event is not a gate, review or approval. See [the evidence report](EVIDENCE_REPORT.md).
