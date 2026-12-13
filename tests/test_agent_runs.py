# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""The self-reported run record, read for a verification run (#305)."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path

import pytest

from cli import agent_runs, paths

PACK = paths.EXTENSION_PACKS_DIR / "loop-engineering"
FEATURE = "07_invoice_approval"


def _example(name: str = "run-record.json") -> dict:
    return json.loads((PACK / "examples" / name).read_text(encoding="utf-8"))


def _written(tmp_path: Path, record, name: str = "record.json") -> Path:
    path = tmp_path / name
    path.write_text(record if isinstance(record, str) else json.dumps(record), encoding="utf-8")
    return path


def _answer(feature: str, state: str = "continue", reasons=("result-failed",)) -> dict:
    return {"feature": feature, "state": state, "reasons": list(reasons)}


def _record(features=("f",), rounds=None, **changes) -> dict:
    record = {
        "schema_version": 1,
        "kind": "loop-engineering.run-record",
        "self_reported": True,
        "loop": "feature",
        "agent": "claude-code",
        "features": list(features),
        "rounds": rounds
        if rounds is not None
        else [{"round": 1, "answers": [_answer(f, "done", ()) for f in features]}],
        "stopped": True,
        "stop": "done",
    }
    record.update(changes)
    return record


class TestLoad:
    @pytest.mark.parametrize("name", ["run-record.json", "run-record-pull-request.json"])
    def test_the_packs_examples_are_read(self, tmp_path, name):
        assert agent_runs.load(_written(tmp_path, _example(name))) == _example(name)

    def test_a_missing_record_is_an_error_and_never_empty(self, tmp_path):
        with pytest.raises(agent_runs.RecordError, match="cannot be read"):
            agent_runs.load(tmp_path / "absent.json")

    def test_a_record_that_is_not_json_is_an_error(self, tmp_path):
        with pytest.raises(agent_runs.RecordError):
            agent_runs.load(_written(tmp_path, "{not json"))

    def test_a_record_outside_the_schema_is_an_error(self, tmp_path):
        record = _example()
        record["note"] = "the agent got stuck on the login test"
        with pytest.raises(agent_runs.RecordError, match="run record schema") as refused:
            agent_runs.load(_written(tmp_path, record))
        assert "login" not in str(refused.value)

    def test_a_refusal_names_where_and_repeats_no_value(self, tmp_path):
        record = _example()
        record["rounds"][0]["answers"][0]["reasons"] = ["Tests failed, see the log"]
        with pytest.raises(agent_runs.RecordError) as refused:
            agent_runs.load(_written(tmp_path, record))
        assert "/rounds/0/answers/0/reasons/0" in str(refused.value)
        assert "see the log" not in str(refused.value)

    @pytest.mark.parametrize("key", ["started_at", "updated_at"])
    def test_a_time_that_is_not_a_time_is_an_error(self, tmp_path, key):
        record = _example()
        record[key] = "yesterday afternoon"
        with pytest.raises(agent_runs.RecordError, match=key) as refused:
            agent_runs.load(_written(tmp_path, record))
        assert "yesterday" not in str(refused.value)

    def test_a_record_behind_a_link_is_not_read(self, tmp_path):
        real = _written(tmp_path, _example())
        link = tmp_path / "link.json"
        try:
            os.symlink(real, link)
        except (OSError, NotImplementedError):
            pytest.skip("links are not available here")
        with pytest.raises(agent_runs.RecordError, match="link"):
            agent_runs.load(link)

    def test_a_named_pipe_is_not_waited_on(self, tmp_path):
        pipe = tmp_path / "pipe.json"
        try:
            os.mkfifo(pipe)
        except (AttributeError, OSError):
            pytest.skip("named pipes are not available here")
        with pytest.raises(agent_runs.RecordError, match="not a file"):
            agent_runs.load(pipe)

    def test_the_file_that_was_opened_is_the_one_checked(self, tmp_path, monkeypatch):
        # A path that passes a check before the open may be another file by then.
        real = _written(tmp_path, _example())
        opened = []
        original = os.open

        def watching(path, flags, *rest, **more):
            opened.append(flags)
            return original(path, flags, *rest, **more)

        monkeypatch.setattr(os, "open", watching)
        agent_runs.load(real)
        (flags,) = opened
        for name in ("O_NOFOLLOW", "O_NONBLOCK"):
            if hasattr(os, name):
                assert flags & getattr(os, name), name

    def test_a_directory_is_not_a_record(self, tmp_path):
        with pytest.raises(agent_runs.RecordError):
            agent_runs.load(tmp_path)

    def test_a_record_over_the_limit_is_not_read(self, tmp_path):
        path = _written(tmp_path, " " * (agent_runs.MAX_RECORD_BYTES + 1))
        with pytest.raises(agent_runs.RecordError, match="limit"):
            agent_runs.load(path)


class TestProject:
    def test_a_feature_record_becomes_one_agent_run(self):
        sent, left = agent_runs.project([_example()], {FEATURE})
        assert left == []
        assert sent == [
            {
                "feature_id": FEATURE,
                "kind": "feature",
                "agent": "claude-code",
                "started_at": "2026-11-28T14:02:00Z",
                "ended_at": "2026-11-28T14:19:00Z",
                "rounds": [
                    {"round": 1, "state": "continue", "reasons": ["result-failed"]},
                    {"round": 2, "state": "done", "reasons": []},
                ],
                "stop": "done",
                "self_reported": True,
            }
        ]

    def test_only_keys_the_graph_accepts_are_built(self):
        sent, _ = agent_runs.project([_example("run-record-pull-request.json")], {FEATURE})
        allowed = {"feature_id", "kind", "agent", "started_at", "ended_at", "rounds", "stop"}
        assert set(sent[0]) <= allowed | {"self_reported"}
        assert all(set(entry) == {"round", "state", "reasons"} for entry in sent[0]["rounds"])

    def test_a_pull_request_record_keeps_the_rounds_that_answered_the_feature(self):
        sent, _ = agent_runs.project([_example("run-record-pull-request.json")], {FEATURE})
        assert sent[0]["kind"] == "pull-request" and sent[0]["stop"] == "check-passed"
        # Round 2 read the check and judged no feature.
        assert sent[0]["rounds"] == [{"round": 1, "state": "done", "reasons": []}]
        assert "started_at" not in sent[0] and "ended_at" not in sent[0]

    def test_a_record_naming_several_features_is_one_agent_run_each(self):
        rounds = [
            {"round": 1, "answers": [_answer("g"), _answer("f", "done", ())]},
            {"round": 2, "answers": [_answer("g", "done", ())]},
        ]
        sent, left = agent_runs.project([_record(("g", "f"), rounds)], {"f", "g"})
        assert left == []
        assert [(run["feature_id"], len(run["rounds"])) for run in sent] == [("g", 2), ("f", 1)]

    def test_a_feature_the_run_does_not_send_is_left_out(self):
        sent, left = agent_runs.project([_record(("f", "g"))], {"f"})
        assert [run["feature_id"] for run in sent] == ["f"]
        assert left == [{"feature": "g", "kind": "feature", "reason": agent_runs.FEATURE_NOT_SENT}]

    def test_a_record_that_has_not_stopped_is_left_out(self):
        # The graph takes a stop code and no empty one.
        record = _record(stopped=False, stop=None)
        sent, left = agent_runs.project([record], {"f"})
        assert sent == []
        assert [entry["reason"] for entry in left] == [agent_runs.NOT_STOPPED]

    def test_an_agent_name_the_graph_would_refuse_is_left_out(self):
        # The record's schema allows a leading digit and the graph's pattern does not.
        sent, left = agent_runs.project([_record(agent="9-agent")], {"f"})
        assert sent == []
        assert [entry["reason"] for entry in left] == [agent_runs.AGENT_NOT_ACCEPTED]

    def test_a_round_number_used_twice_for_a_feature_is_left_out(self):
        rounds = [{"round": 1, "answers": [_answer("f")]}, {"round": 1, "answers": [_answer("f")]}]
        sent, left = agent_runs.project([_record(rounds=rounds)], {"f"})
        assert sent == []
        assert [entry["reason"] for entry in left] == [agent_runs.ROUND_REPEATED]

    def test_two_answers_for_one_feature_in_one_round_are_left_out(self):
        rounds = [{"round": 1, "answers": [_answer("f"), _answer("f", "done", ())]}]
        _, left = agent_runs.project([_record(rounds=rounds)], {"f"})
        assert [entry["reason"] for entry in left] == [agent_runs.ROUND_REPEATED]

    def test_a_feature_the_record_never_answered_has_no_rounds(self):
        sent, _ = agent_runs.project([_record(rounds=[])], {"f"})
        assert sent[0]["rounds"] == []

    def test_two_records_for_one_feature_are_both_sent_in_the_order_given(self):
        feature, pull = _example(), _example("run-record-pull-request.json")
        sent, _ = agent_runs.project([feature, pull], {FEATURE})
        assert [run["kind"] for run in sent] == ["feature", "pull-request"]

    def test_the_records_are_not_changed(self):
        record = _example()
        before = copy.deepcopy(record)
        agent_runs.project([record], {FEATURE})
        assert record == before

    def test_nothing_sent_leaves_every_feature_out(self):
        sent, left = agent_runs.project([_example()], set())
        assert sent == [] and [entry["reason"] for entry in left] == [agent_runs.FEATURE_NOT_SENT]


class TestBounds:
    def test_more_agent_runs_than_the_graph_accepts_stop_the_run(self):
        names = [f"f{n}" for n in range(26)]
        records = [_record(names), _record(names, loop="pull-request", pushes=0, stop="check-passed")]
        with pytest.raises(agent_runs.RecordError, match="52 agent runs.*at most 50"):
            agent_runs.project(records, set(names))

    def test_exactly_the_bound_is_built(self):
        names = [f"f{n}" for n in range(25)]
        records = [_record(names), _record(names, loop="pull-request", pushes=0, stop="check-passed")]
        sent, _ = agent_runs.project(records, set(names))
        assert len(sent) == agent_runs.AGENT_RUN_BUDGET

    def test_more_rounds_in_all_than_the_graph_accepts_stop_the_run(self):
        names = [f"f{n}" for n in range(6)]
        rounds = [
            {"round": n, "answers": [_answer(name) for name in names]} for n in range(1, 835)
        ]
        with pytest.raises(agent_runs.RecordError, match="5004 rounds.*at most 5000"):
            agent_runs.project([_record(names, rounds)], set(names))

    def test_agent_runs_left_out_do_not_count_toward_a_bound(self):
        names = [f"f{n}" for n in range(26)]
        records = [_record(names), _record(names, loop="pull-request", pushes=0, stop="check-passed")]
        sent, left = agent_runs.project(records, set(names[:25]))
        assert len(sent) == 50 and len(left) == 2


    def test_more_records_than_are_read_in_one_build_stop_the_run(self):
        records = [_record()] * (agent_runs.RECORD_BUDGET + 1)
        with pytest.raises(agent_runs.RecordError, match="51 run records.*at most 50"):
            agent_runs.project(records, set())

    def test_every_accepted_set_of_records_fits_the_document(self):
        # Each record names at most 50 features, so what is left out has a bound
        # the document's schema can state, and leaving out never stops a build.
        names = [f"f{n}" for n in range(50)]
        records = [_record(names)] * agent_runs.RECORD_BUDGET
        sent, left = agent_runs.project(records, set())
        assert sent == [] and len(left) == agent_runs.LEFT_OUT_BUDGET == 2500
        schema = json.loads(
            (paths.GOVERNANCE_DIR / "schemas" / "verification-run.schema.json").read_text(
                encoding="utf-8"
            )
        )
        assert schema["properties"]["agent_runs_left_out"]["maxItems"] == 2500


class TestContract:
    def _schema(self) -> dict:
        return json.loads(
            (PACK / "schemas" / "run-record.schema.json").read_text(encoding="utf-8")
        )

    def test_the_bounds_are_the_records_own_where_the_record_has_one(self):
        schema = self._schema()
        assert schema["properties"]["rounds"]["maxItems"] == agent_runs.ROUND_BUDGET
        assert schema["$defs"]["answer"]["properties"]["reasons"]["maxItems"] == (
            agent_runs.REASON_BUDGET
        )
        assert schema["properties"]["features"]["maxItems"] == agent_runs.AGENT_RUN_BUDGET

    def test_every_code_the_record_can_hold_is_one_the_graph_accepts(self):
        defs = self._schema()["$defs"]
        codes = (
            defs["reason"]["enum"]
            + defs["feature_stop"]["enum"]
            + defs["pull_request_stop"]["enum"]
        )
        assert all(agent_runs.CODE.fullmatch(code) for code in codes)
        assert set(defs["state"]["enum"]) == set(agent_runs.STATES)
        assert set(self._schema()["properties"]["loop"]["enum"]) == set(agent_runs.KINDS)

    def test_the_reasons_for_leaving_out_are_a_closed_set(self):
        assert agent_runs.CODES == (
            agent_runs.FEATURE_NOT_SENT,
            agent_runs.NOT_STOPPED,
            agent_runs.AGENT_NOT_ACCEPTED,
            agent_runs.ROUND_REPEATED,
        )
        assert len(set(agent_runs.CODES)) == len(agent_runs.CODES)
