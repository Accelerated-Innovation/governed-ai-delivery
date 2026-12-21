"""Exercise the standalone skill's actual examples, independent of agent behavior."""

import json
import re
import shlex
from pathlib import Path

import pytest
import yaml

from cli.agent_layout import AGENT_LAYOUTS
from cli.govkit import main
from cli.pack_loading import bundled_catalog
from tests.test_pack_store import snapshot

SKILL = Path(__file__).resolve().parents[1] / "cli/bootstrap/govkit-setup/SKILL.md"


def test_setup_identity_is_independent_of_any_pack():
    metadata = yaml.safe_load(SKILL.read_text(encoding="utf-8").split("---", 2)[1])
    assert metadata["name"] == SKILL.parent.name == "govkit-setup"
    assert metadata["description"]
    assert not any(
        skill.install_as == SKILL.parent.name for pack in bundled_catalog() for skill in pack.skills
    )


def test_skill_hands_full_bundle_to_apply_after_preview(tmp_path, monkeypatch, capsys):
    text = SKILL.read_text(encoding="utf-8")
    (command,) = re.findall(r"```bash\n(govkit apply .*?)\n```", text)
    preview = shlex.split(command)
    assert preview[-1] == "--detect"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", preview)
    main()
    output = capsys.readouterr().out
    assert "No files written" in output
    assert not list(tmp_path.iterdir())
    digest = re.search(r"Preview digest: ([a-f0-9]{64})", output)[1]
    monkeypatch.setattr("sys.argv", [*preview[:-1], "--expected-digest", digest])
    main()
    assert not (tmp_path / ".govkit/marker.json").exists()
    assert (tmp_path / ".govkit/pack-lock.json").exists()


@pytest.fixture
def recipe(monkeypatch, capsys):
    text = SKILL.read_text(encoding="utf-8")
    (example,) = re.findall(r"```yaml\n(.*?)\n```", text, re.S)
    blocks = re.findall(r"```sh\n(.*?)\n```", text, re.S)
    commands = [shlex.split(line) for block in blocks for line in block.splitlines()]
    assert [args[1] for args in commands] == [
        "discover",
        "profile",
        "pack",
        "profile",
        "pack",
        "pack",
    ]

    def run(index, proposal, expected=0):
        argv = [str(proposal) if arg == "$PROFILE" else arg for arg in commands[index]]
        monkeypatch.setattr("sys.argv", argv)
        try:
            main()
            code = 0
        except SystemExit as exc:
            code = exc.code
        output = capsys.readouterr()
        assert code == expected, output
        return json.loads(output.out)

    return yaml.safe_load(example), run


@pytest.mark.parametrize("agent", AGENT_LAYOUTS)
@pytest.mark.parametrize("existing", [False, True], ids=["greenfield", "brownfield"])
def test_review_then_apply_example(tmp_path, monkeypatch, recipe, agent, existing):
    profile, run = recipe
    target = tmp_path / "repo/apps/orders api"
    target.mkdir(parents=True)
    sibling = tmp_path / "repo/apps/web"
    sibling.mkdir()
    (sibling / "README.md").write_text("Separate project")
    monkeypatch.chdir(target)
    proposal = tmp_path / "review copy.yaml"
    profile["integrations"]["agent"] = agent
    if existing:
        (target / "app.py").write_text("print('hello')")
        (target / "CONTRIBUTING.md").write_text("Preserve API compatibility.")
        for source in (profile["source"], profile["policy"]["source"]):
            source["reference"] = "CONTRIBUTING.md"
    proposal.write_text(yaml.safe_dump(profile))
    before = snapshot(tmp_path / "repo")
    assert run(0, proposal)["install_ready"] is False
    metadata, packs = run(1, proposal), run(2, proposal)
    assert snapshot(tmp_path / "repo") == before  # Decline here, nothing to undo.
    assert not (target / ".govkit").exists()
    if not existing:
        (target / "GOVKIT_POLICY.md").write_text("Agree acceptance criteria before coding.")
    assert (run(1, proposal), run(2, proposal)) == (metadata, packs)
    assert run(3, proposal)["applied"]
    assert not (target / ".govkit/pack-lock.json").exists()
    assert run(4, proposal)["applied"]
    assert run(5, proposal)["ready"]
    skills = target / AGENT_LAYOUTS[agent].skills_dir
    assert {p.name for p in skills.iterdir()} == {
        "govkit-application-governance",
        "govkit-request-planning",
    }
    assert before.items() <= snapshot(tmp_path / "repo").items()
    assert not (target / ".govkit/marker.json").exists()
    assert not (target / ".github/workflows").exists()


def test_unavailable_check_and_external_replacement_stop_the_recipe(tmp_path, monkeypatch, recipe):
    profile, run = recipe
    target = tmp_path / "existing"
    target.mkdir()
    monkeypatch.chdir(target)
    (target / "GOVKIT_POLICY.md").write_text("Keep the mandatory checks.")
    proposal = tmp_path / "proposal.yaml"
    proposal.write_text(yaml.safe_dump(profile))
    run(3, proposal)
    before = snapshot(target)
    profile["policy"]["required_checks"] = [{"id": "team-review"}]
    proposal.write_text(yaml.safe_dump(profile))
    assert any(op["action"] == "protected" for op in run(1, proposal, 1)["operations"])
    assert run(2, proposal, 1)["resolution"]["decisions"]
    assert snapshot(target) == before
