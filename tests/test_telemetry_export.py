"""`govkit telemetry build` (L10): saved evidence reports as OTLP JSON files.

These tests pin the projection, what it may carry and what the command writes.
They do not show that a Collector accepts the files; `docs/TELEMETRY_EXPORT.md`
states what was tried by hand.
"""

import copy
import json
import socket
from pathlib import Path

import pytest
import yaml

from cli import evidence_report, paths, telemetry_export
from cli.govkit import main
from cli.schema_validation import canonical_json, validate_document

EXAMPLES = paths.GOVERNANCE_DIR / "examples"
REPORT = EXAMPLES / "evidence-report" / "evidence-report.json"
BUNDLED = EXAMPLES / "telemetry"


def _report() -> dict:
    return json.loads(REPORT.read_text(encoding="utf-8"))


def _records(export) -> list[dict]:
    return [
        record
        for line in export.logs
        for record in line["resourceLogs"][0]["scopeLogs"][0]["logRecords"]
    ]


def _metrics(export) -> dict:
    (line,) = export.metrics
    scope = line["resourceMetrics"][0]["scopeMetrics"][0]
    return {metric["name"]: metric for metric in scope["metrics"]}


def _plain(attributes: list[dict]) -> dict:
    return {item["key"]: next(iter(item["value"].values())) for item in attributes}


def _run(monkeypatch, capsys, *arguments) -> tuple[int, str, str]:
    monkeypatch.setattr("sys.argv", ["govkit", "telemetry", "build", *map(str, arguments)])
    with pytest.raises(SystemExit) as stopped:
        main()
    captured = capsys.readouterr()
    return stopped.value.code, captured.out, captured.err


class TestTheProjection:
    def test_one_event_for_the_feature_and_one_for_each_result(self):
        report = _report()
        export = telemetry_export.project([report])
        names = [record["eventName"] for record in _records(export)]
        assert names == [telemetry_export.EVENT_FEATURE] + [telemetry_export.EVENT_RESULT] * len(
            report["results"]
        )
        assert export.events == len(names) and export.features == ("07_invoice_approval",)
        ids = [_plain(r["attributes"]).get("govkit.requirement.id") for r in _records(export)[1:]]
        assert ids == [result["requirement_id"] for result in report["results"]]

    def test_an_event_is_timed_by_the_record_and_never_by_the_clock(self):
        export = telemetry_export.project([_report()])
        # 2026-11-24T12:00:00Z, in nanoseconds, as a decimal string.
        for record in _records(export):
            assert record["timeUnixNano"] == record["observedTimeUnixNano"] == "1795521600000000000"
        assert telemetry_export.project([_report()]) == export
        assert "datetime.now" not in Path(telemetry_export.__file__).read_text()

    def test_the_severity_follows_the_outcome(self):
        records = _records(telemetry_export.project([_report()]))
        seen = {}
        for record in records[1:]:
            outcome = _plain(record["attributes"])["govkit.result.outcome"]
            seen[outcome] = (record["severityNumber"], record["severityText"])
        assert seen == {
            "passed": (9, "INFO"),
            "skipped": (13, "WARN"),
            "missing": (13, "WARN"),
            "owed": (13, "WARN"),
            "failed": (17, "ERROR"),
        }
        assert (records[0]["severityNumber"], records[0]["severityText"]) == (17, "ERROR")
        assert set(telemetry_export._RESULT_SEVERITY) == set(evidence_report.STATES)

    def test_a_scenario_carries_the_test_conventions(self):
        records = _records(telemetry_export.project([_report()]))
        passed, skipped = _plain(records[1]["attributes"]), _plain(records[2]["attributes"])
        assert passed["test.suite.name"] == "07_invoice_approval"
        assert passed["test.case.name"] == "07_invoice_approval#scenario:approval-routing-by-amount"
        assert passed["test.case.result.status"] == "pass"
        assert passed["govkit.result.test_count"] == "2" and passed["govkit.result.binding"] == "id"
        assert passed["vcs.ref.head.revision"] == "c" * 40
        # The conventions define pass and fail only.
        assert "test.case.result.status" not in skipped
        assert records[1]["body"] == {
            "stringValue": "Invoice amount decides the approval path: passed"
        }

    def test_a_criterion_carries_its_score(self):
        records = _records(telemetry_export.project([_report()]))
        by_id = {_plain(r["attributes"])["govkit.requirement.id"]: r for r in records[1:]}
        scored = by_id["07_invoice_approval#evaluation:routing-explanation-faithfulness"]
        values = _plain(scored["attributes"])
        assert values["gen_ai.evaluation.name"] == "routing-explanation-faithfulness"
        assert values["gen_ai.evaluation.score.value"] == 0.91
        assert values["gen_ai.evaluation.score.label"] == "pass"
        assert values["govkit.measurement.unit"] == "ratio"
        assert values["govkit.measurement.sample_size"] == "50"
        owed = _plain(by_id["07_invoice_approval#evaluation:explanation-tone-review"]["attributes"])
        assert owed["govkit.result.execution_class"] == "human"
        assert owed["govkit.measurement.count"] == "0"
        assert "gen_ai.evaluation.score.value" not in owed
        assert "gen_ai.evaluation.score.label" not in owed

    def test_several_measurements_are_not_one_score(self):
        report = _report()
        result = next(r for r in report["results"] if r.get("measurements"))
        result["measurements"] = result["measurements"] * 2
        records = _records(telemetry_export.project([report]))
        values = next(
            _plain(r["attributes"])
            for r in records[1:]
            if _plain(r["attributes"])["govkit.requirement.id"] == result["requirement_id"]
        )
        assert values["govkit.measurement.count"] == "2"
        assert "gen_ai.evaluation.score.value" not in values

    def test_the_metrics_are_at_feature_level(self):
        report = _report()
        metrics = _metrics(telemetry_export.project([report]))
        assert set(metrics) == set(telemetry_export.METRICS)
        features = metrics[telemetry_export.METRIC_FEATURES]
        assert features["unit"] == "{feature}"
        (point,) = features["gauge"]["dataPoints"]
        assert point["asInt"] == "1"
        assert _plain(point["attributes"])["govkit.feature.outcome"] == "FAIL"
        results = metrics[telemetry_export.METRIC_RESULTS]
        assert results["unit"] == "{result}"
        counted = {
            _plain(point["attributes"])["govkit.result.outcome"]: int(point["asInt"])
            for point in results["gauge"]["dataPoints"]
        }
        assert counted == {state: report["summary"][state] for state in evidence_report.STATES}

    def test_a_scenario_is_never_a_metric_label(self):
        export = telemetry_export.project([_report()])
        for metric in _metrics(export).values():
            for point in metric["gauge"]["dataPoints"]:
                assert set(_plain(point["attributes"])) <= telemetry_export.METRIC_ATTRIBUTES
        text = canonical_json(export.metrics[0])
        assert "scenario:" not in text and "evaluation:" not in text
        assert "c" * 40 not in text

    def test_an_event_carries_only_the_stated_attributes(self):
        report = _report()
        report["results"][0]["note"] = "a note GovKit wrote"
        export = telemetry_export.project([report])
        for record in _records(export):
            assert set(_plain(record["attributes"])) <= telemetry_export.EVENT_ATTRIBUTES
            assert set(record) == {
                "timeUnixNano",
                "observedTimeUnixNano",
                "severityNumber",
                "severityText",
                "eventName",
                "body",
                "attributes",
            }
        assert _plain(_records(export)[1]["attributes"])["govkit.result.note"] == (
            "a note GovKit wrote"
        )

    def test_no_test_name_path_or_tag_leaves(self):
        report = _report()
        text = canonical_json(telemetry_export.project([report]).logs[0])
        for result in report["results"]:
            for test in result.get("tests", []):
                assert test["name"] not in text and test["classname"] not in text
            for tag in result["tags"]:
                assert f'"{tag}"' not in text
        for source in report["sources"]:
            assert source["path"] not in text and source["content_digest"] not in text
        assert report["feature"]["definition"] not in text
        assert report["provenance"]["tree_digest"] not in text

    def test_the_feature_summary_is_built_from_the_counts(self):
        """The report's own summary line can name a result file's path when results are stale."""
        report = _report()
        report["provenance"]["state"] = "stale"
        report["detail"] = "the results are stale: build/reports/results.xml changed. As found: x"
        export = telemetry_export.project([report])
        body = _records(export)[0]["body"]["stringValue"]
        assert body == (
            "07_invoice_approval: FAIL. 2 passed, 2 failed, 0 error, 1 skipped, 2 missing, "
            "1 owed of 4 scenarios and 4 criteria"
        )
        assert "build/reports" not in canonical_json(export.logs[0])
        source = Path(telemetry_export.__file__).read_text(encoding="utf-8")
        assert '["detail"]' not in source

    def test_the_form_is_otlp_json(self):
        export = telemetry_export.project([_report()])
        scope = export.logs[0]["resourceLogs"][0]["scopeLogs"][0]
        assert scope["schemaUrl"] == telemetry_export.SCHEMA_URL
        assert scope["scope"] == {"name": telemetry_export.SCOPE}
        resource = export.logs[0]["resourceLogs"][0]["resource"]
        assert _plain(resource["attributes"]) == {"service.name": "govkit"}
        # 64-bit integers are decimal strings, and an enum is a number.
        record = _records(export)[0]
        assert isinstance(record["timeUnixNano"], str) and isinstance(record["severityNumber"], int)
        values = {item["key"]: item["value"] for item in record["attributes"]}
        assert values["govkit.summary.failed"] == {"intValue": "2"}
        assert telemetry_export._value(True) == {"boolValue": True}
        assert telemetry_export._value(0.5) == {"doubleValue": 0.5}

    def test_the_public_names_are_fixed(self):
        assert telemetry_export.EVENTS == ("govkit.evidence.feature", "govkit.evidence.result")
        assert telemetry_export.METRICS == ("govkit.evidence.features", "govkit.evidence.results")
        assert telemetry_export.CODES == ("not-recorded",)
        assert (
            telemetry_export.EXIT_BUILT,
            telemetry_export.EXIT_NOTHING,
            telemetry_export.EXIT_REFUSED,
        ) == (0, 1, 2)


class TestWhatIsLeftOut:
    def test_a_report_with_no_record_has_no_time_and_is_left_out(self):
        recorded, unrecorded = _report(), _report()
        unrecorded["feature"]["name"] = "08_other"
        unrecorded["provenance"] |= {
            "state": "unrecorded",
            "commit": None,
            "tree_digest": None,
            "recorded_at": None,
        }
        export = telemetry_export.project([unrecorded, recorded])
        assert export.features == ("07_invoice_approval",)
        assert export.left_out == (("08_other", telemetry_export.NOT_RECORDED),)
        assert "08_other" not in canonical_json(export.logs[0])
        assert "left out: 08_other (not-recorded)" in telemetry_export.render(export)

    def test_nothing_recorded_is_nothing_to_write(self):
        report = _report()
        report["provenance"]["recorded_at"] = None
        export = telemetry_export.project([report])
        assert export.logs == () and export.metrics == ()
        assert telemetry_export.exit_code(export) == telemetry_export.EXIT_NOTHING
        assert "Nothing was written." in telemetry_export.render(export)

    def test_stale_results_are_sent_and_say_so(self):
        report = _report()
        report["provenance"]["state"] = "stale"
        export = telemetry_export.project([report])
        for record in _records(export):
            assert _plain(record["attributes"])["govkit.provenance.state"] == "stale"
        for metric in _metrics(export).values():
            for point in metric["gauge"]["dataPoints"]:
                assert _plain(point["attributes"])["govkit.provenance.state"] == "stale"

    def test_two_reports_for_one_feature_are_refused(self):
        with pytest.raises(telemetry_export.ExportError, match="more than one report"):
            telemetry_export.project([_report(), _report()])

    def test_no_report_and_too_many_are_refused(self):
        with pytest.raises(telemetry_export.ExportError):
            telemetry_export.project([])
        with pytest.raises(telemetry_export.ExportError, match="more than 500"):
            telemetry_export.project([_report()] * (telemetry_export.MAX_REPORTS + 1))

    @pytest.mark.parametrize("value", ["yesterday", "2026-11-24T12:00:00", "1960-01-01T00:00:00Z"])
    def test_a_recorded_time_that_is_not_one_is_refused(self, value):
        report = _report()
        report["provenance"]["recorded_at"] = value
        with pytest.raises(telemetry_export.ExportError):
            telemetry_export.project([report])

    def test_reports_are_ordered_by_feature(self):
        first, second = _report(), _report()
        second["feature"]["name"] = "01_first"
        assert (
            telemetry_export.project([first, second]).features
            == telemetry_export.project([second, first]).features
            == ("01_first", "07_invoice_approval")
        )


class TestLargeExports:
    """A Collector's file receiver reads a line of at most 1 MiB unless it is configured."""

    def _many(self, count: int) -> list[dict]:
        reports = []
        for number in range(count):
            report = _report()
            report["feature"]["name"] = f"{number:03d}_feature"
            reports.append(report)
        return reports

    def test_every_line_stays_under_the_limit(self):
        export = telemetry_export.project(self._many(120))
        assert len(export.logs) > 1 and len(export.metrics) >= 1
        for line in (*export.logs, *export.metrics):
            assert len(canonical_json(line)) + 1 <= telemetry_export.LINE_MAX_BYTES
        assert telemetry_export.LINE_MAX_BYTES < 1024 * 1024

    def test_no_event_or_data_point_is_lost_or_repeated(self):
        reports = self._many(120)
        export = telemetry_export.project(reports)
        assert len(_records(export)) == export.events == 120 * 9
        ids = [
            (_plain(r["attributes"])["govkit.feature.name"],
             _plain(r["attributes"]).get("govkit.requirement.id"))
            for r in _records(export)
        ]  # fmt: skip
        assert len(set(ids)) == len(ids)
        points = [
            point
            for line in export.metrics
            for metric in line["resourceMetrics"][0]["scopeMetrics"][0]["metrics"]
            for point in metric["gauge"]["dataPoints"]
        ]
        assert len(points) == 120 * 7

    def test_one_feature_with_many_results_is_split_too(self):
        report = _report()
        report["results"] = report["results"] * 200
        export = telemetry_export.project([report])
        assert len(export.logs) > 1
        assert len(_records(export)) == 1 + len(report["results"])

    def test_one_event_larger_than_a_line_is_refused(self):
        report = _report()
        report["results"][0]["note"] = "n" * (telemetry_export.LINE_MAX_BYTES + 1)
        with pytest.raises(telemetry_export.ExportError, match="too large for one line"):
            telemetry_export.project([report])

    def test_the_command_writes_one_line_for_each_document(self, tmp_path, monkeypatch, capsys):
        target, out = tmp_path / "project", tmp_path / "out"
        target.mkdir(), out.mkdir()
        arguments = ["--target", target]
        for number, report in enumerate(self._many(120)):
            saved = out / f"report-{number}.json"
            saved.write_text(json.dumps(report), encoding="utf-8")
            arguments += ["--report", saved]
        logs, metrics = out / "logs.jsonl", out / "metrics.jsonl"
        code, _, _ = _run(
            monkeypatch, capsys, *arguments, "--logs-output", logs, "--metrics-output", metrics
        )
        assert code == 0
        lines = logs.read_text(encoding="utf-8").splitlines()
        assert len(lines) > 1
        for line in lines:
            assert list(json.loads(line)) == ["resourceLogs"]
            assert len(line.encode()) < 1024 * 1024

    def test_too_many_reports_are_refused_before_one_is_read(self, tmp_path, monkeypatch, capsys):
        arguments = ["--target", tmp_path]
        for number in range(telemetry_export.MAX_REPORTS + 1):
            arguments += ["--report", tmp_path / f"missing-{number}.json"]
        code, _, said = _run(
            monkeypatch, capsys, *arguments,
            "--logs-output", tmp_path / "l.jsonl", "--metrics-output", tmp_path / "m.jsonl",
        )  # fmt: skip
        assert code == 2 and "more than 500 reports" in said and "missing-0" not in said


class TestReadingAReport:
    def test_the_bundled_report_is_read(self):
        assert telemetry_export.read_report(REPORT) == _report()

    def test_an_unusable_file_is_refused_and_never_read_as_empty(self, tmp_path):
        missing = tmp_path / "missing.json"
        not_json = tmp_path / "not.json"
        not_json.write_text("{", encoding="utf-8")
        other = tmp_path / "other.json"
        other.write_text('{"kind": "something-else"}', encoding="utf-8")
        listed = tmp_path / "list.json"
        listed.write_text("[]", encoding="utf-8")
        link = tmp_path / "link.json"
        link.symlink_to(REPORT)
        for path in (missing, not_json, other, listed, link, tmp_path):
            with pytest.raises(telemetry_export.ExportError):
                telemetry_export.read_report(path)

    def test_a_large_file_is_refused_before_it_is_read(self, tmp_path):
        large = tmp_path / "large.json"
        large.write_bytes(b" " * (telemetry_export.MAX_REPORT_BYTES + 1))
        with pytest.raises(telemetry_export.ExportError, match="larger than 5 MiB"):
            telemetry_export.read_report(large)

    def test_an_error_names_the_file_and_not_its_directory(self, tmp_path):
        with pytest.raises(telemetry_export.ExportError) as refused:
            telemetry_export.read_report(tmp_path / "missing.json")
        assert "missing.json" in str(refused.value) and str(tmp_path) not in str(refused.value)


class TestTheCommand:
    def test_it_writes_one_line_of_each_signal_outside_the_target(
        self, tmp_path, monkeypatch, capsys
    ):
        target, out = tmp_path / "project", tmp_path / "out"
        target.mkdir(), out.mkdir()
        logs, metrics = out / "logs.jsonl", out / "metrics.jsonl"
        code, printed, said = _run(
            monkeypatch, capsys, "--target", target, "--report", REPORT,
            "--logs-output", logs, "--metrics-output", metrics,
        )  # fmt: skip
        assert code == 0 and printed == ""
        assert "1 feature(s), 9 event(s), 0 left out" in said
        assert "GovKit sent nothing." in said
        for path, key in ((logs, "resourceLogs"), (metrics, "resourceMetrics")):
            text = path.read_text(encoding="utf-8")
            # JSON Lines: one object on one line, ended by a line feed.
            assert text.endswith("\n") and text.count("\n") == 1
            assert list(json.loads(text)) == [key]
        assert not list(target.iterdir())

    def test_the_bundled_example_is_the_real_output(self, tmp_path, monkeypatch, capsys):
        target = tmp_path / "project"
        target.mkdir()
        logs, metrics = tmp_path / "logs.jsonl", tmp_path / "metrics.jsonl"
        code, _, _ = _run(
            monkeypatch, capsys, "--target", target, "--report", REPORT,
            "--logs-output", logs, "--metrics-output", metrics,
        )  # fmt: skip
        assert code == 0
        assert logs.read_bytes() == (BUNDLED / "logs.jsonl").read_bytes()
        assert metrics.read_bytes() == (BUNDLED / "metrics.jsonl").read_bytes()
        validate_document(_report(), evidence_report.SCHEMA)

    def test_an_output_inside_the_target_is_refused(self, tmp_path, monkeypatch, capsys):
        target = tmp_path / "project"
        target.mkdir()
        code, _, said = _run(
            monkeypatch, capsys, "--target", target, "--report", REPORT,
            "--logs-output", target / "logs.jsonl", "--metrics-output", tmp_path / "m.jsonl",
        )  # fmt: skip
        assert code == 2 and "outside the target" in said
        assert not list(target.iterdir()) and not (tmp_path / "m.jsonl").exists()

    def test_an_existing_file_is_never_replaced_and_nothing_is_left_half_written(
        self, tmp_path, monkeypatch, capsys
    ):
        target = tmp_path / "project"
        target.mkdir()
        logs, metrics = tmp_path / "logs.jsonl", tmp_path / "metrics.jsonl"
        metrics.write_text("kept", encoding="utf-8")
        code, _, said = _run(
            monkeypatch, capsys, "--target", target, "--report", REPORT,
            "--logs-output", logs, "--metrics-output", metrics,
        )  # fmt: skip
        assert code == 2 and "never replaced" in said
        assert metrics.read_text(encoding="utf-8") == "kept"
        # Both outputs are looked at before either is written.
        assert not logs.exists()

    def test_a_file_this_run_wrote_is_never_deleted(self, tmp_path, monkeypatch, capsys):
        """Removing by name could delete a file someone else put there in the meantime."""
        from cli import cmd_telemetry

        target = tmp_path / "project"
        target.mkdir()
        logs, metrics = tmp_path / "logs.jsonl", tmp_path / "metrics.jsonl"
        real = cmd_telemetry.publish_lines

        def fail_on_metrics(lines, target, output):
            if output.name == "metrics.jsonl":
                raise OSError("disk full")
            real(lines, target, output)

        monkeypatch.setattr(cmd_telemetry, "publish_lines", fail_on_metrics)
        code, _, said = _run(
            monkeypatch, capsys, "--target", target, "--report", REPORT,
            "--logs-output", logs, "--metrics-output", metrics,
        )  # fmt: skip
        assert code == 2
        assert logs.exists() and not metrics.exists()
        assert "logs.jsonl was written and the metrics file was not" in said
        assert "unlink" not in Path(cmd_telemetry.__file__).read_text(encoding="utf-8")

    def test_the_two_outputs_must_differ(self, tmp_path, monkeypatch, capsys):
        same = tmp_path / "one.jsonl"
        code, _, said = _run(
            monkeypatch, capsys, "--target", tmp_path, "--report", REPORT,
            "--logs-output", same, "--metrics-output", same,
        )  # fmt: skip
        assert code == 2 and "two different output files" in said

    def test_an_output_through_a_link_is_said_to_be_one(self, tmp_path, monkeypatch, capsys):
        """`link/../a.jsonl` reads as `a.jsonl` and names another file: say link, not equal."""
        target = tmp_path / "target"
        target.mkdir()
        (tmp_path / "other" / "deep").mkdir(parents=True)
        (tmp_path / "link").symlink_to(tmp_path / "other" / "deep", target_is_directory=True)
        code, _, said = _run(
            monkeypatch, capsys, "--target", target, "--report", REPORT,
            "--logs-output", tmp_path / "link" / ".." / "a.jsonl",
            "--metrics-output", tmp_path / "a.jsonl",
        )  # fmt: skip
        assert code == 2 and "link" in said and "two different output files" not in said
        assert not (tmp_path / "a.jsonl").exists()

    def test_an_output_through_a_link_to_itself_is_refused(self, tmp_path, monkeypatch, capsys):
        """A link that names itself cannot be followed: exit 2, never a traceback."""
        target = tmp_path / "target"
        target.mkdir()
        (tmp_path / "link").symlink_to(tmp_path / "link")
        code, _, said = _run(
            monkeypatch, capsys, "--target", target, "--report", REPORT,
            "--logs-output", tmp_path / "link" / ".." / "a.jsonl",
            "--metrics-output", tmp_path / "b.jsonl",
        )  # fmt: skip
        assert code == 2 and "an output cannot be used" in said
        assert not (tmp_path / "a.jsonl").exists()

    def test_two_spellings_of_one_file_are_one_output(self, tmp_path, monkeypatch, capsys):
        target = tmp_path / "target"
        (tmp_path / "out").mkdir()
        target.mkdir()
        code, _, said = _run(
            monkeypatch, capsys, "--target", target, "--report", REPORT,
            "--logs-output", tmp_path / "out" / ".." / "a.jsonl",
            "--metrics-output", tmp_path / "a.jsonl",
        )  # fmt: skip
        assert code == 2 and "two different output files" in said
        assert not (tmp_path / "a.jsonl").exists()

    def test_nothing_recorded_exits_1_and_writes_nothing(self, tmp_path, monkeypatch, capsys):
        target, out = tmp_path / "project", tmp_path / "out"
        target.mkdir(), out.mkdir()
        report = _report()
        report["provenance"] |= {
            "state": "unrecorded", "commit": None, "tree_digest": None, "recorded_at": None,
        }  # fmt: skip
        saved = out / "report.json"
        saved.write_text(json.dumps(report), encoding="utf-8")
        code, _, said = _run(
            monkeypatch, capsys, "--target", target, "--report", saved,
            "--logs-output", out / "logs.jsonl", "--metrics-output", out / "metrics.jsonl",
        )  # fmt: skip
        assert code == 1 and "left out: 07_invoice_approval (not-recorded)" in said
        assert sorted(path.name for path in out.iterdir()) == ["report.json"]

    def test_an_unusable_report_exits_2(self, tmp_path, monkeypatch, capsys):
        bad = tmp_path / "bad.json"
        bad.write_text("{}", encoding="utf-8")
        code, _, said = _run(
            monkeypatch, capsys, "--target", tmp_path, "--report", bad,
            "--logs-output", tmp_path / "l.jsonl", "--metrics-output", tmp_path / "m.jsonl",
        )  # fmt: skip
        assert code == 2 and "is not an evidence report" in said

    def test_it_opens_no_connection(self, tmp_path, monkeypatch, capsys):
        def refuse(*_, **__):
            raise AssertionError("a connection was opened")

        monkeypatch.setattr(socket, "socket", refuse)
        monkeypatch.setattr(socket, "create_connection", refuse)
        target = tmp_path / "project"
        target.mkdir()
        code, _, _ = _run(
            monkeypatch, capsys, "--target", target, "--report", REPORT,
            "--logs-output", tmp_path / "l.jsonl", "--metrics-output", tmp_path / "m.jsonl",
        )  # fmt: skip
        assert code == 0
        source = Path(telemetry_export.__file__).read_text(encoding="utf-8")
        assert "import urllib" not in source and "import socket" not in source
        assert "os.environ" not in source


class TestTheBundledExample:
    def test_the_collector_configuration_reads_both_files(self):
        config = yaml.safe_load((BUNDLED / "collector.yaml").read_text(encoding="utf-8"))
        assert set(config["receivers"]) == {"otlp_json_file/logs", "otlp_json_file/metrics"}
        for receiver in config["receivers"].values():
            assert receiver["start_at"] == "beginning"
        assert config["service"]["pipelines"]["logs"]["receivers"] == ["otlp_json_file/logs"]
        assert config["service"]["pipelines"]["metrics"]["receivers"] == ["otlp_json_file/metrics"]

    def test_the_example_files_are_what_the_projection_gives(self):
        export = telemetry_export.project([copy.deepcopy(_report())])
        assert (BUNDLED / "logs.jsonl").read_text(encoding="utf-8") == (
            canonical_json(export.logs[0]) + "\n"
        )
        assert (BUNDLED / "metrics.jsonl").read_text(encoding="utf-8") == (
            canonical_json(export.metrics[0]) + "\n"
        )
        assert len(export.logs) == len(export.metrics) == 1
