"""Contract for the next presets. Exercise their inputs before switching apply."""

from dataclasses import replace
from pathlib import PurePosixPath

import pytest

from cli import apply_preset
from cli.pack_loading import bundled_catalog, load_pack
from cli.pack_resolution import resolve_packs
from cli.profiles import parse_profile
from cli.version import GOVKIT_VERSION
from tests.preset_reference import expectations
from tests.test_capability_packs import make_pack, profile

REFERENCE = expectations()
BASE = {
    "application-governance",
    "architecture-contracts",
    "gherkin-delivery",
    "agent-governance",
    "delivery-assurance",
}
SHARED = {
    "completeness",
    "gherkin-syntax",
    "nfrs-no-tbd",
    "nfrs-sections",
    "eval-criteria",
    "eval-prediction",
    "gherkin-nfr-coverage",
}
EXTRA = {
    "llm-nfrs",
    "l5-eval-criteria",
    "l5-preflight-sections",
    "agent-topology-exists",
    "agent-topology-sections",
}
INPUTS = dict(
    repository="orders", agent="codex", project_type="api", stack="python-fastapi", ci="github"
)


@pytest.fixture(scope="module")
def catalog():
    return bundled_catalog()


def test_genai_retains_the_entire_spec_driven_selection(catalog):
    options = dict(
        repository="orders",
        agent="claude-code",
        project_type="api",
        stack="python-fastapi",
        ci="github",
        catalog=catalog,
    )
    base = apply_preset.preview_preset("spec-driven", **options)
    genai = apply_preset.preview_preset("genai", **options)
    assert set(base.capabilities) < set(genai.capabilities)
    assert set(genai.capabilities) - set(base.capabilities) == {
        "llm-evaluation",
        "genai-operations",
        "llm-application",
    }
    assert set(base.required_checks) < set(genai.required_checks)
    assert set(base.skills) <= set(genai.skills)
    assert set(base.gates) <= set(genai.gates)
    assert "llm-exact-match" not in genai.required_checks


@pytest.fixture(scope="module")
def providers(tmp_path_factory, catalog):
    """Only stand in for pack identities that Increment 2 still needs to supply."""
    root = tmp_path_factory.mktemp("proposed")
    missing = ("agent-governance", "delivery-assurance", "genai-operations", "pdg-integration")
    return catalog + tuple(load_pack(make_pack(root / name, name)) for name in missing)


@pytest.fixture(scope="module")
def proposed(providers):
    # Simulate a later revision. Keep the published pack available to pinned profiles.
    old = next(p for p in providers if p.id == "llm-evaluation")
    assert [(c.id, c.required) for c in old.checks] == [("llm-exact-match", True)]
    optional = replace(
        old, version="1.1.0", digest="f" * 64, checks=(replace(old.checks[0], required=False),)
    )
    return (*providers, optional)


def test_missing_providers_block_install_and_the_old_evaluator_still_requires_review(
    catalog, providers
):
    incomplete = apply_preset.preview_preset("genai", catalog=catalog, pdg=True, **INPUTS)
    assert incomplete.missing_providers == {
        "agent-governance",
        "delivery-assurance",
        "genai-operations",
        "pdg-integration",
    }
    assert not incomplete.resolution.ready and incomplete.requires_review
    old = apply_preset.preview_preset("genai", catalog=providers, **INPUTS)
    assert old.resolution.ready
    assert "llm-exact-match" in old.required_checks
    assert old.requires_review


@pytest.mark.parametrize("case", [key for key in REFERENCE if "|4|" in key])
def test_matrix_against_observed_installs(case, proposed):
    agent, kind, _, ci, stack = case.split("|")
    opts = dict(
        repository="orders",
        agent=agent,
        project_type=kind,
        ci=ci,
        stack=None if stack == "-" else stack,
        catalog=proposed,
    )
    base = apply_preset.preview_preset("spec-driven", **opts)
    assert base.capabilities == BASE
    release = REFERENCE[case]

    def matches(preview, observed, checks):
        assert preview.resolution.ready, preview.resolution.decisions
        assert not preview.requires_review
        assert {p.id for p in preview.resolution.packs} == preview.capabilities
        assert preview.starter == observed["starter"]["name"]
        assert preview.gates == set(release["gates"]) | set(observed["gates"])
        assert preview.rules == release["rules"].keys() | observed["rules"].keys()
        assert {PurePosixPath(p).parent.name for p in observed["skills"]} <= preview.skills
        assert set(observed["checks"]) == checks
        assert preview.advisory_checks == {"feature:eval-prediction"}
        assert preview.required_checks == {
            "feature:" + name for name in checks - {"eval-prediction"}
        }

    matches(base, release, SHARED)
    if kind == "data":
        with pytest.raises(ValueError, match="project type"):
            apply_preset.preview_preset("genai", **opts)
        return
    genai = apply_preset.preview_preset("genai", **opts)
    matches(genai, REFERENCE[case.replace("|4|", "|5|")], SHARED | EXTRA)
    additions = {"llm-evaluation", "genai-operations"}
    if kind in {"api", "cli"}:
        additions.add("llm-application")
    assert genai.capabilities == base.capabilities | additions
    assert base.required_checks < genai.required_checks
    assert base.gates <= genai.gates
    assert base.rules <= genai.rules
    assert base.skills <= genai.skills


def test_legacy_replacements_are_real_and_bounded():
    dropped_gates, dropped_rules = {}, {}
    for case, observed in REFERENCE.items():
        if "|5|" not in case:
            continue
        base = REFERENCE[case.replace("|5|", "|4|")]
        if gates := set(base["gates"]) - set(observed["gates"]):
            dropped_gates[case] = gates
        if rules := base["rules"].keys() - observed["rules"].keys():
            dropped_rules[case] = rules
    assert len(dropped_gates) == 6
    for case, gates in dropped_gates.items():
        assert "|ui-nextjs|" in case
        assert gates == {f"ci/{case.split('|')[3]}/l3-ui-nextjs-quality-gate.yml"}
    assert len(dropped_rules) == 10
    for case, rules in dropped_rules.items():
        assert case.startswith("copilot|cli|")
        assert rules == {
            f".github/instructions/govkit/{rule}.instructions.md"
            for rule in ("services", "adapters", "security", "ports")
        }


@pytest.mark.parametrize("preset", ["spec-driven", "genai"])
@pytest.mark.parametrize("ci", ["github", "azure"])
@pytest.mark.parametrize(
    "publish,authority,templates",
    [
        (False, False, set()),
        (True, False, {"baseline", "verification-run"}),
        (False, True, {"pdg-authority-gate"}),
        (True, True, {"baseline", "verification-run", "pdg-authority-gate"}),
    ],
)
def test_independent_pdg_choices(preset, ci, publish, authority, templates, proposed):
    options = {**INPUTS, "catalog": proposed, "ci": ci}
    plain = apply_preset.preview_preset(preset, **options)
    result = apply_preset.preview_preset(preset, **options, pdg=publish, pdg_authority=authority)
    assert result.resolution.ready
    assert not result.requires_review
    assert result.gates == plain.gates | {f"ci/{ci}/{name}.yml" for name in templates}
    assert [p.id for p in result.resolution.packs].count("pdg-integration") == int(bool(templates))
    doc = result.profile.document
    assert doc["authority"]["source"] == ("pdg" if authority else "none")
    assert doc["integrations"]["pdg"] == {"publishing": publish}
    assert "level" not in doc
    repeat = apply_preset.preview_preset(preset, **options, current=result.profile)
    assert repeat == result
    both = apply_preset.preview_preset(
        preset, **options, current=result.profile, pdg=not publish, pdg_authority=not authority
    )
    assert both.requires_review == (not (publish and authority))
    assert both.profile.document["authority"]["source"] == "pdg"
    assert both.profile.document["integrations"]["pdg"]["publishing"] is True


def test_versioned_policy_review_and_profile_preservation(proposed):
    preview = apply_preset.preview_preset
    options = {**INPUTS, "catalog": proposed}
    base = preview("spec-driven", **options)
    model = preview("genai", **options)
    for candidate in (base, model):
        doc = candidate.profile.document
        assert doc["source"]["reference"] == f"govkit:preset/{candidate.revision}"
        assert doc["policy"]["source"]["reference"] == f"govkit:policy/{candidate.revision}"
        assert set(doc["policy"]["required_capabilities"]) == candidate.capabilities
        assert "required_checks" not in doc["policy"]
        assert not candidate.requires_review
    assert base.revision == "spec-driven@1" and model.revision == "genai@1"
    assert model.starter_policy.startswith(base.starter_policy)
    assert "GenAI preflight" in model.starter_policy
    assert preview("genai", **options, explicit=False).requires_review
    assert preview("genai", **options, conflicts=("existing governed file",)).requires_review
    current = preview("genai", **options, agent_architecture=True)
    assert current.capabilities - model.capabilities == {"skill-oriented-agent-architecture"}
    retained = preview("spec-driven", **options, current=current.profile)
    assert retained.requires_review
    assert retained.capabilities == current.capabilities
    assert retained.gates == current.gates
    assert retained.skills == current.skills
    assert retained.rules == current.rules
    assert retained.starter == current.starter


def test_independent_custom_profile_and_explicit_evaluation(proposed):
    accepted = profile(["llm-evaluation"], checks=["llm-exact-match"])
    original = accepted.document
    result = resolve_packs(accepted, proposed, govkit_version=GOVKIT_VERSION)
    assert result.ready
    assert [p.id for p in result.packs] == ["llm-evaluation"]
    assert result.required_checks == ("llm-exact-match",)
    candidate = apply_preset.preview_preset(
        "genai", **{**INPUTS, "repository": "service"}, catalog=proposed, current=accepted
    )
    assert candidate.requires_review
    assert candidate.resolution.ready
    assert "llm-exact-match" in candidate.required_checks
    assert candidate.profile.document["policy"] == original["policy"]
    assert candidate.profile.document["source"] == original["source"]
    assert accepted.document == original
    assert "pdg" not in accepted.document["integrations"]
    assert "authority" not in accepted.document


def test_preserve_custom_selections_pins_and_required_checks(proposed, providers):
    pack = next(p for p in providers if p.id == "llm-evaluation")
    pin = dict(id=pack.id, version=pack.version, digest=pack.digest, source=pack.source_kind)
    accepted = profile(["loop-engineering", "llm-evaluation"], agent="claude-code", pins=[pin])
    options = {**INPUTS, "agent": "claude-code", "repository": "service", "current": accepted}
    candidate = apply_preset.preview_preset("genai", catalog=proposed, **options)
    assert candidate.resolution.ready
    assert candidate.profile.document["packs"] == [pin]
    assert pack in candidate.resolution.packs
    assert {"loop-engineering", "llm-evaluation"} <= candidate.capabilities
    assert "llm-exact-match" in candidate.required_checks
    failing = apply_preset.preview_preset(
        "genai", catalog=tuple(p for p in proposed if p != pack), **options
    )
    assert not failing.resolution.ready
    assert failing.resolution.decisions[0].code == "unavailable-pin"
    unpinned = profile(["llm-evaluation"], agent="claude-code")
    prior = resolve_packs(unpinned, providers, govkit_version=GOVKIT_VERSION)
    assert prior.required_checks == ("llm-exact-match",)
    with pytest.raises(ValueError, match="llm-exact-match"):
        apply_preset.preview_preset(
            "genai",
            catalog=proposed,
            **{**options, "current": unpinned},
            prior_required_checks=prior.required_checks,
        )


def test_marker_authority_never_implies_publishing_or_silently_disappears(proposed):
    options = {**INPUTS, "catalog": proposed}
    model = apply_preset.preview_preset("genai", **options, marker_authority="pdg")
    assert model.requires_review
    assert "ci/github/pdg-authority-gate.yml" in model.gates
    assert "ci/github/baseline.yml" not in model.gates
    with pytest.raises(ValueError, match="authority"):
        apply_preset.preview_preset(
            "genai", **options, current=model.profile, marker_authority="none"
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"ci": "gitlab"},
        {"ci": None},
        {"agent": "../foo"},
        {"stack": None},
        {"stack": "python-dbt"},
        {"stack": "missing"},
        {"project_type": "other"},
        {"project_type": "ui-react"},
        {"project_type": "ui-angular", "stack": None, "agent_architecture": True},
        {"pdg": "false"},
        {"pdg_authority": 1},
        {"marker_authority": "unknown"},
    ],
)
def test_bad_inputs_never_write(changes, tmp_path, monkeypatch, catalog):
    monkeypatch.chdir(tmp_path)
    for name in ("spec-driven", "genai"):
        with pytest.raises(ValueError):
            apply_preset.preview_preset(name, catalog=catalog, **{**INPUTS, **changes})
    assert not list(tmp_path.iterdir())


def test_review_conflicting_choices_and_reject_unsafe_profile_settings(proposed):
    current = apply_preset.preview_preset(
        "spec-driven", catalog=proposed, pdg_authority=True, **INPUTS
    ).profile
    with pytest.raises(ValueError, match="conflicting profile"):
        apply_preset.preview_preset(
            "genai", current=current, catalog=proposed, **{**INPUTS, "ci": "azure"}
        )
    with pytest.raises(ValueError, match="only supported"):
        parse_profile(current.document)
    for key in ("ci", "capabilities"):
        doc = current.document
        if key == "ci":
            doc["integrations"].pop("ci")
        else:
            doc["capabilities"] = []
        with pytest.raises(ValueError, match="PDG settings require"):
            parse_profile(doc, preview_pdg=True)
    for invalid in ({"token": "example"}, {"publishing": "true"}):
        doc = current.document
        doc["integrations"]["pdg"] = invalid
        with pytest.raises(ValueError, match="Invalid profile"):
            parse_profile(doc, preview_pdg=True)
    doc = current.document
    doc["authority"]["source"] = "workflow"
    with pytest.raises(ValueError, match="Invalid profile"):
        parse_profile(doc, preview_pdg=True)


def test_offline_preview_does_not_infer_pdg_from_workflows_or_features(
    tmp_path, monkeypatch, proposed
):
    def offline(*args, **kwargs):
        pytest.fail("No network during preview")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("socket.getaddrinfo", offline)
    monkeypatch.setattr("socket.socket.connect", offline)
    monkeypatch.setattr("socket.socket.connect_ex", offline)
    for path in (".github/workflows/baseline.yml", "features/sample/eval_criteria.yaml"):
        project_file = tmp_path / path
        project_file.parent.mkdir(parents=True)
        project_file.write_text("existing")
    before = set(tmp_path.rglob("*"))
    for name in ("spec-driven", "genai"):
        for publish, authority in [(False, False), (True, False), (False, True), (True, True)]:
            result = apply_preset.preview_preset(
                name, **INPUTS, catalog=proposed, pdg=publish, pdg_authority=authority
            )
            assert ("pdg-integration" in result.capabilities) == (publish or authority)
    assert set(tmp_path.rglob("*")) == before
    assert all(path.read_text() == "existing" for path in before if path.is_file())
