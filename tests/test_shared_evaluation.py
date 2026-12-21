"""AIPOS → GovKit → PDG. Keep the fixture bytes portable and the two gates independent."""

import hashlib
import json
import textwrap

import pytest
import yaml
from jsonschema import Draft202012Validator

from cli import (
    baseline_drift,
    definition_change,
    evidence_report,
    feature_artifacts,
    feature_verdict,
    paths,
    validate,
)
from cli.schema_validation import validate_document
from tests.test_evidence_report import _criteria, _measured, _passing_project, _report

FIXTURES = paths.GOVERNANCE_DIR / "fixtures/evaluation-v2"
EXPECTED = json.loads((FIXTURES / "expected.json").read_text())
SCHEMA = paths.GOVERNANCE_DIR / "backend/schemas/eval_criteria.schema.json"


def fixture(case):
    return (FIXTURES / f"{case}.yaml").read_bytes()


def mixed():
    return yaml.safe_load(fixture("mixed"))


def check(tmp_path, data):
    folder = tmp_path / "features" / "cancel-order"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "eval_criteria.yaml").write_bytes(data)
    checks = feature_artifacts.checks(
        tmp_path, folder.name, ["gherkin-delivery", "llm-evaluation"], "api"
    )
    return {key: run(None).state.value for key, _, run in checks if "eval-criteria" in key}


@pytest.mark.parametrize("case", EXPECTED["cases"])
def test_pinned_handoff(tmp_path, case):
    raw = fixture(case)
    expected = EXPECTED["cases"][case]
    assert hashlib.sha256(raw).hexdigest() == expected["sha256"]
    schema = json.loads(SCHEMA.read_text())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(yaml.safe_load(raw))
    state = check(tmp_path, raw)
    path = tmp_path / "features/cancel-order"
    index = baseline_drift.index("cancel-order", None, raw)
    if expected["ready"]:
        assert set(value.lower() for value in state.values()) == {"pass"}
        assert index == {key: ("evaluation", expected["sha256"]) for key in expected["ids"]}
        assert validate.check_eval_criteria(path, schema=SCHEMA)[0] == validate.CheckStatus.PASS
    else:
        assert state["feature:eval-criteria"].lower() == "fail"
        assert index is None
    assert (path / "eval_criteria.yaml").read_bytes() == raw


@pytest.mark.parametrize(
    "problem",
    [
        "duplicate",
        "duplicate-id",
        "unknown",
        "target",
        "unit",
        "strict",
        "range",
        "lists",
        "missing",
        "mode",
    ],
)
def test_invalid_ready_documents_do_not_pass_or_index(tmp_path, problem):
    doc = mixed()
    one, two = doc["criteria"]
    if problem == "duplicate":
        two["name"] = one["name"]
    elif problem == "duplicate-id":
        two["id"] = one["id"]
    elif problem == "unknown":
        two["method"] = "TBD"
    elif problem == "target":
        two.pop("target")
    elif problem == "unit":
        two["target"]["unit"] = "milliseconds"
    elif problem == "strict":
        two["target"].update(metric="latency", comparator="<", value=3, unit="seconds")
    elif problem == "range":
        two["target"].update(comparator="between", value_high=0.4)
    elif problem == "lists":
        doc["llm_evaluation"] = {"criteria": []}
    elif problem == "missing":
        doc["criteria"] = []
    elif problem == "mode":
        doc["mode"] = "deterministic"
    raw = yaml.safe_dump(doc).encode()
    assert check(tmp_path, raw)["feature:eval-criteria"].lower() == "fail"
    assert baseline_drift.index("cancel-order", None, raw) is None


@pytest.mark.parametrize("legacy", [True, False])
def test_legacy_llm_criteria_are_parsed_in_both_locations(tmp_path, legacy):
    items = [
        {"name": "latency", "eval_class": "custom", "threshold": 0.8, "fail_on": "below_threshold"}
    ]
    doc = {"version": 1, "mode": "llm", "criteria": items}
    if not legacy:
        doc["llm_evaluation"] = {"criteria": doc.pop("criteria")}
    path = tmp_path / "eval_criteria.yaml"
    path.write_text(json.dumps(doc))
    assert validate.check_l5_eval_criteria(tmp_path)[0] == validate.CheckStatus.PASS
    path.write_text(
        "version: 1\nmode: 'llm'\nllm_evaluation:\n  criteria: []\n  eval_class: custom\n"
    )
    assert validate.check_l5_eval_criteria(tmp_path)[0] == validate.CheckStatus.FAIL


@pytest.mark.parametrize(
    "first,second,gate,outcome",
    [
        (0, 0.95, "blocking", "PASS"),
        (1, 0.95, "blocking", "FAIL"),
        (0, 0.94, "blocking", "FAIL"),
        (0, None, "blocking", "INCONCLUSIVE"),
        (0, 0.94, "advisory", "PASS"),
        (0, None, "advisory", "PASS"),
        (1, 0.94, "advisory", "FAIL"),
    ],
)
def test_independent_evidence(tmp_path, first, second, gate, outcome):
    from tests.test_evidence_report import FEATURE

    project = _passing_project(tmp_path)
    doc = mixed()
    doc["feature"] = FEATURE
    doc["criteria"][1]["gate"] = gate
    _criteria(project, text=yaml.safe_dump(doc))
    measurements = []
    for item, value in zip(doc["criteria"], [first, second], strict=True):
        if value is not None:
            measurements.append(
                {
                    "requirement_id": FEATURE + "#evaluation:" + item["name"],
                    "value": value,
                    "metric": item["target"]["metric"],
                    "unit": item["target"]["unit"],
                }
            )
    _measured(project, *measurements)
    report = _report(project)
    validate_document(report, "evidence-report")
    assert report["outcome"] == outcome
    result = report["results"][-1]
    assert result["gate"] == gate
    assert result["outcome"] == (
        "owed" if second is None else "failed" if second < 0.95 else "passed"
    )
    assert (feature_verdict.decide(report, [])["state"] == "done") == (outcome == "PASS")


def test_pin_includes_the_schema_and_validator():
    assert EXPECTED["revision"] == "evaluation-v2.1"
    for name, path in [
        ("schema", SCHEMA),
        ("validator", paths.REPO_ROOT / "cli/evaluation_contract.py"),
    ]:
        assert hashlib.sha256(path.read_bytes()).hexdigest() == EXPECTED[name + "_sha256"]
    assert (
        paths.EXTENSION_PACKS_DIR
        / "architecture-contracts/governance/backend/schemas/eval_criteria.schema.json"
    ).read_bytes() == SCHEMA.read_bytes()


def test_gate_changes_need_a_new_revision_and_review():
    path = "features/cancel-order/eval_criteria.yaml"
    original = fixture("mixed")
    altered = original.replace(b"gate: blocking", b"gate: advisory", 1)
    findings = definition_change.assess({path: original}, {path: altered}, [path]).findings
    assert [(f.code, f.requirement) for f in findings] == [
        ("criterion-altered", EXPECTED["cases"]["mixed"]["ids"][0])
    ]
    assert baseline_drift.index("cancel-order", None, original) != baseline_drift.index(
        "cancel-order", None, altered
    )


def test_legacy_aliases_are_not_an_empty_success_or_an_implicit_conversion(tmp_path):
    raw = b"mode: llm\nevaluation_criteria: &x [{id: E1}]\nllm_evaluation: {criteria: *x}\n"
    for data in (raw, b"evaluation_criteria: [{id: E1}]"):
        assert check(tmp_path, data)["feature:eval-criteria"].lower() == "fail"
        assert evidence_report.criteria_in(data, "cancel-order") is None


def test_invalid_units_cannot_satisfy_a_blocking_check(tmp_path):
    from tests.test_evidence_report import FEATURE

    project = _passing_project(tmp_path)
    _criteria(project, text=fixture("probabilistic").decode())
    _measured(
        project,
        {
            "requirement_id": FEATURE + "#evaluation:explanation-grounding",
            "value": 0.95,
            "metric": "groundedness",
            "unit": "percent",
        },
    )
    report = _report(project)
    assert report["outcome"] == "ERROR"
    assert report["results"][-1]["outcome"] == "error"


def _ci_script(provider, gate):
    path = paths.REPO_ROOT / "ci" / provider / f"{gate}-gate.yml"
    body = path.read_text().split("python -I - <<'")[1]
    end, script = body.split("'\n", 1)
    return textwrap.dedent(script.split(end + "\n", 1)[0]).rstrip()


@pytest.mark.parametrize("provider", ["azure", "github"])
def test_provider_gates_validate_the_reviewed_file_and_select_llm_features(
    tmp_path, provider, monkeypatch, capsys
):
    quality, detect = [_ci_script(provider, gate) for gate in ("quality", "eval")]
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    installed = tmp_path / SCHEMA.relative_to(paths.REPO_ROOT)
    installed.parent.mkdir(parents=True)
    installed.write_bytes(SCHEMA.read_bytes())
    for case in ("mixed", "probabilistic", "deterministic", "starter_backend"):
        directory = tmp_path / "features" / case
        directory.mkdir(parents=True)
        (directory / "eval_criteria.yaml").write_bytes(
            fixture("draft" if case.startswith("starter") else case)
        )
    exec(quality, {})
    exec(detect, {})
    assert "LLM features: mixed,probabilistic" in capsys.readouterr().out
    path = tmp_path / "features/mixed/eval_criteria.yaml"
    path.write_bytes(fixture("draft"))
    for script in (quality, detect):
        with pytest.raises(SystemExit):
            exec(script, {})
    path.write_bytes(fixture("mixed").replace(b"id: E2", b"id: E1"))
    with pytest.raises(SystemExit, match="duplicate"):
        exec(quality, {})


def test_freshly_installed_v2_schema_needs_no_external_validator(tmp_path, monkeypatch):
    directory = tmp_path / "features/cancel-order"
    directory.mkdir(parents=True)
    (directory / "eval_criteria.yaml").write_bytes(fixture("mixed"))
    installed = tmp_path / SCHEMA.relative_to(paths.REPO_ROOT)
    installed.parent.mkdir(parents=True)
    installed.write_bytes(SCHEMA.read_bytes())
    monkeypatch.setenv("PATH", "")
    assert validate.check_eval_criteria(directory)[0] == validate.CheckStatus.PASS


@pytest.mark.parametrize("version", ["2", 3, None])
def test_wrong_versions_cannot_avoid_the_shared_contract(tmp_path, version):
    doc = mixed()
    doc["version"] = version
    doc["criteria"].clear()
    raw = yaml.safe_dump(doc).encode()
    assert check(tmp_path, raw)["feature:eval-criteria"].lower() == "fail"
    assert evidence_report.criteria_in(raw, "cancel-order") is None


def test_the_data_schema_retains_its_independent_version_rules(tmp_path):
    data = paths.REPO_ROOT / "features/starter_data/eval_criteria.yaml"
    directory = tmp_path / "features/warehouse"
    directory.mkdir(parents=True)
    (directory / "eval_criteria.yaml").write_bytes(
        data.read_bytes().replace(b"version: 1", b"version: 2")
    )
    checks = feature_artifacts.checks(tmp_path, directory.name, ["gherkin-delivery"], "data")
    (outcome,) = [run(None) for key, _, run in checks if key == "feature:eval-criteria"]
    assert outcome.state.value.lower() == "pass"
