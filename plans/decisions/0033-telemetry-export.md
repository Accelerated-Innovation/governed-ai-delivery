# ADR 0033: Evidence reports are exported as OTLP files, offline

Status: Proposed with the PR for #293. Merging that PR accepts the contract below.

## Context

The evidence report is the canonical record of what a feature's tests and evaluations found (ADRs 0022 to 0024). Decision 16 of the loop-ready gates plan makes every other form a projection of it, decision 17 says nothing is transmitted automatically, and decision 21 asks for an optional OpenTelemetry projection: one event for each result, metrics at feature level, and no scenario name as a metric label.

The maintainer decided on 2026-11-30:

- Write an OTLP file first. Sending with the OpenTelemetry SDK can follow in another PR.
- Events hold codes, and also titles and messages. Metrics hold codes only.
- Prove the files against a local OpenTelemetry Collector.

## Decision

1. **A new command, `govkit telemetry build`.** It reads saved evidence reports and writes two new files outside the target: events as OTLP logs and gauges as OTLP metrics, each one JSON object on one line.
2. **No connection and no dependency.** The files are written with the standard library. A Collector the project runs reads them. GovKit does not read the OpenTelemetry environment variables, because it sends nothing.
3. **The input is a saved report.** The command does not build a report or read the target's results. A report is validated against the bundled schema before it is used, and an unusable one stops the run.
4. **The time is the record's.** Every event and data point is timed by `provenance.recorded_at`. A report with no record is left out with the reason `not-recorded`. The clock is never read, so a rebuilt export is identical.
5. **Stale results are exported and marked.** `govkit.provenance.state` is on every event and data point. Leaving stale results out would hide that a feature has none that are current.
6. **Events are an allowlist.** `EVENT_ATTRIBUTES` names every attribute. Titles and notes are included. Test names, class names, paths, tags and file digests are not. The feature event's text is built from the report's counts; the report's own summary line is not copied, because it names a result file when results are stale.
7. **Metrics are at feature level.** Two gauges, with the feature name, an outcome and the provenance state. A requirement identifier, a commit and a score are never metric attributes.
8. **Names.** Attributes follow the semantic conventions where one exists (`test.*`, `vcs.ref.head.revision`, `gen_ai.evaluation.*`), version 1.45.0. Event names, metric names and the remaining attributes are under `govkit.`.
9. **Lines are bounded.** Events and data points are spread over lines of at most 512 KiB, each a complete OTLP document. The Collector's file receiver reads a line of at most 1 MiB by default, and a longer one fails without an error from GovKit.
10. **Exit status.** 0 when the files were written, 1 when no report had recorded results, 2 when the export could not start.

## Alternatives considered

- **Send with the OpenTelemetry SDK.** It adds a dependency to keep current and a second place where GovKit transmits. Deferred, not refused.
- **An option on `govkit evidence --feature`.** The report command writes nothing today, and the export would not be reviewable apart from it.
- **One file for both signals.** The OTLP file format allows one kind of data in a file.
- **Codes only on events.** Safer, but an event with no title is hard to read in a backend. The maintainer chose titles and messages.
- **Leave stale results out.** A dashboard would then show nothing for a feature whose results went stale, which reads as no data and not as a problem.
- **The current time as the event time.** Two exports of one report would differ, and the time would say when the file was written, not when the tests ran.

## Consequences

- Event names, metric names, attribute names, `CODES` and the exit statuses are a public contract: add, never rename. A change in the semantic conventions that renames an attribute is a visible change here.
- The conventions used are not stable. The guide states their status and the date they were read.
- An export is not evidence. A file can be written from an edited report; the run that counts is CI on a clean checkout.
- No test shows that a Collector or a backend accepts the files. One Collector version was tried by hand.
