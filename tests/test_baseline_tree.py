"""`govkit baseline check`: does each feature's definition equal its baseline? (B3, #309)

These tests use a real repository. Nothing here opens a connection or reads a graph.
"""

import os
from pathlib import Path

import pytest

from cli import baseline_drift, baseline_tree
from tests.test_verification_run import FEATURE, _commit, _git, repo  # noqa: F401

BASELINE = "baseline/2026-12-01"
BY_AMOUNT = f"{FEATURE}#scenario:approval-routing-by-amount"


@pytest.fixture
def tagged(repo) -> Path:  # noqa: F811
    _git(repo, "tag", BASELINE)
    return repo


def _definition(repo) -> Path:  # noqa: F811
    return repo / "features" / FEATURE / "acceptance.feature"


def _edit(repo, old="Given ", new="Given exactly ", count=1) -> None:  # noqa: F811
    path = _definition(repo)
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, count), encoding="utf-8")


def _run(monkeypatch, capsys, repo, *arguments):  # noqa: F811
    from cli import govkit

    monkeypatch.setattr(
        "sys.argv", ["govkit", "baseline", "check", "--target", str(repo), *arguments]
    )
    with pytest.raises(SystemExit) as stopped:
        govkit.main()
    captured = capsys.readouterr()
    return stopped.value.code, captured.out, captured.err


class TestCheck:
    def test_a_tree_that_equals_its_baseline_is_equal(self, tagged):
        baseline, assessment = baseline_tree.check(tagged)
        assert baseline.tag == BASELINE and baseline.stated is False
        assert assessment.equal and assessment.features == (FEATURE,)

    def test_an_uncommitted_edit_is_drift(self, tagged):
        _edit(tagged)
        _, assessment = baseline_tree.check(tagged)
        assert [d.code for d in assessment.differences] == ["revised"]

    def test_a_committed_edit_after_the_tag_is_drift(self, tagged):
        _edit(tagged)
        _commit(tagged, "edit a scenario")
        _, assessment = baseline_tree.check(tagged)
        assert assessment.drifted == (FEATURE,)

    def test_a_new_tag_on_the_edited_commit_ends_the_drift(self, tagged):
        _edit(tagged)
        _commit(tagged, "edit a scenario")
        _git(tagged, "tag", "baseline/2026-12-09")
        baseline, assessment = baseline_tree.check(tagged)
        assert baseline.tag == "baseline/2026-12-09" and assessment.equal

    def test_a_feature_added_after_the_baseline_is_all_added(self, tagged):
        new = tagged / "features" / "08_new"
        new.mkdir()
        new.joinpath("acceptance.feature").write_text(
            "Feature: New\n\n  Scenario: One\n    Given a thing\n", encoding="utf-8"
        )
        _, assessment = baseline_tree.check(tagged)
        assert assessment.features == (FEATURE, "08_new")
        assert [(d.code, d.requirement_id) for d in assessment.differences] == [
            ("added", "08_new#scenario:one")
        ]

    def test_a_feature_removed_after_the_baseline_is_all_removed(self, tagged):
        import shutil

        shutil.rmtree(tagged / "features" / FEATURE)
        _, assessment = baseline_tree.check(tagged)
        assert assessment.features == (FEATURE,)
        assert {d.code for d in assessment.differences} == {"removed"}

    def test_starter_and_hidden_directories_are_not_features(self, tagged):
        for name in ("starter_hello_world_api", ".cache"):
            (tagged / "features" / name).mkdir()
            (tagged / "features" / name / "acceptance.feature").write_text(
                "Feature: s\n\n  Scenario: s\n    Given s\n", encoding="utf-8"
            )
        _commit(tagged, "starters")
        _, assessment = baseline_tree.check(tagged)
        assert assessment.features == (FEATURE,)

    def test_a_named_feature_narrows_the_check(self, tagged):
        _edit(tagged)
        new = tagged / "features" / "08_new"
        new.mkdir()
        new.joinpath("acceptance.feature").write_text(
            "Feature: New\n\n  Scenario: One\n    Given a thing\n", encoding="utf-8"
        )
        _, assessment = baseline_tree.check(tagged, features=["08_new"])
        assert assessment.features == ("08_new",) and assessment.drifted == ("08_new",)

    def test_a_feature_that_is_nowhere_cannot_be_checked(self, tagged):
        with pytest.raises(baseline_tree.CheckError) as wrong:
            baseline_tree.check(tagged, features=["no_such"])
        assert "no_such" in str(wrong.value) and FEATURE in str(wrong.value)

    def test_a_definition_behind_a_link_is_unreadable_and_is_not_followed(self, tagged, tmp_path):
        outside = tmp_path / "outside.feature"
        outside.write_bytes(_definition(tagged).read_bytes())
        _definition(tagged).unlink()
        _definition(tagged).symlink_to(outside)
        _, assessment = baseline_tree.check(tagged)
        assert [d.code for d in assessment.differences] == [baseline_drift.UNREADABLE]

    def test_a_feature_directory_that_is_a_link_is_unreadable(self, tagged, tmp_path):
        import shutil

        moved = tmp_path / "moved"
        shutil.move(tagged / "features" / FEATURE, moved)
        (tagged / "features" / FEATURE).symlink_to(moved, target_is_directory=True)
        _, assessment = baseline_tree.check(tagged)
        assert [d.code for d in assessment.differences] == [baseline_drift.UNREADABLE]

    def test_a_definition_over_the_limit_is_unreadable(self, tagged):
        _definition(tagged).write_bytes(b"#" * (baseline_tree.MAX_BYTES + 1))
        _, assessment = baseline_tree.check(tagged)
        assert [d.code for d in assessment.differences] == [baseline_drift.UNREADABLE]

    def test_a_definition_that_grows_past_the_limit_while_read_is_unreadable(
        self, tagged, monkeypatch
    ):
        """The size seen before the read does not bound the read."""
        monkeypatch.setattr(baseline_tree, "MAX_BYTES", 64)
        real = baseline_tree.os.fstat

        def small(descriptor):
            values = list(real(descriptor))
            values[6] = 1  # st_size, as it was before the file grew
            return os.stat_result(values)

        monkeypatch.setattr(baseline_tree.os, "fstat", small)
        _, assessment = baseline_tree.check(tagged)
        assert [d.code for d in assessment.differences] == [baseline_drift.UNREADABLE]

    def test_a_link_put_in_place_after_the_file_was_looked_at_is_not_followed(
        self, tagged, tmp_path, monkeypatch
    ):
        """The file is opened without following a link, and the open file is what is checked."""
        outside = tmp_path / "outside.feature"
        outside.write_bytes(_definition(tagged).read_bytes())
        real = baseline_tree.os.lstat
        seen = []

        def swapped(path):
            status = real(path)
            if str(path).endswith("acceptance.feature") and not seen:
                seen.append(path)
                _definition(tagged).unlink()
                _definition(tagged).symlink_to(outside)
            return status

        monkeypatch.setattr(baseline_tree.os, "lstat", swapped)
        _, assessment = baseline_tree.check(tagged)
        assert [d.code for d in assessment.differences] == [baseline_drift.UNREADABLE]

    def test_without_no_follow_the_open_file_is_compared_with_the_path(
        self, tagged, tmp_path, monkeypatch
    ):
        """Where the platform cannot refuse a link at open, the second look is the guard.

        The link leads to a file with the same bytes, so only that look can
        tell: without it the feature would read as equal.
        """
        monkeypatch.delattr(baseline_tree.os, "O_NOFOLLOW", raising=False)
        outside = tmp_path / "outside.feature"
        outside.write_bytes(_definition(tagged).read_bytes())
        real = baseline_tree.os.lstat
        seen = []

        def swapped(path):
            status = real(path)
            if str(path).endswith("acceptance.feature") and not seen:
                seen.append(path)
                _definition(tagged).unlink()
                _definition(tagged).symlink_to(outside)
            return status

        monkeypatch.setattr(baseline_tree.os, "lstat", swapped)
        _, assessment = baseline_tree.check(tagged)
        assert [d.code for d in assessment.differences] == [baseline_drift.UNREADABLE]

    def test_a_definition_that_is_a_directory_leaves_no_open_file(self, tagged, monkeypatch):
        _definition(tagged).unlink()
        _definition(tagged).mkdir()
        opened, closed = [], []
        real_open, real_close = baseline_tree.os.open, baseline_tree.os.close
        monkeypatch.setattr(
            baseline_tree.os,
            "open",
            lambda *a, **k: opened.append(real_open(*a, **k)) or opened[-1],
        )
        monkeypatch.setattr(baseline_tree.os, "close", lambda d: closed.append(d) or real_close(d))
        _, assessment = baseline_tree.check(tagged)
        assert [d.code for d in assessment.differences] == [baseline_drift.UNREADABLE]
        for descriptor in opened:
            with pytest.raises(OSError):
                os.fstat(descriptor)

    def test_a_features_path_that_is_a_file_cannot_be_checked(self, tagged):
        import shutil

        shutil.rmtree(tagged / "features")
        (tagged / "features").write_text("not a directory", encoding="utf-8")
        with pytest.raises(baseline_tree.CheckError, match="features"):
            baseline_tree.check(tagged)

    def test_a_stated_baseline_is_compared_in_place_of_the_nearest(self, tagged):
        _edit(tagged)
        _commit(tagged, "edit a scenario")
        _git(tagged, "tag", "baseline/2026-12-09")
        baseline, assessment = baseline_tree.check(tagged, stated=BASELINE)
        assert baseline.stated and assessment.drifted == (FEATURE,)

    def test_no_baseline_is_an_error(self, repo):  # noqa: F811
        with pytest.raises(baseline_tree.CheckError) as none:
            baseline_tree.check(repo)
        assert "baseline/" in str(none.value)

    def test_a_target_below_the_repository_root_checks_its_own_features(self, tagged):
        service = tagged / "services" / "billing"
        (service / "features" / "01_bill").mkdir(parents=True)
        (service / "features" / "01_bill" / "acceptance.feature").write_text(
            "Feature: Bill\n\n  Scenario: One\n    Given a bill\n", encoding="utf-8"
        )
        _commit(tagged, "a service")
        _git(tagged, "tag", "baseline/2026-12-09")
        _, assessment = baseline_tree.check(service)
        assert assessment.features == ("01_bill",) and assessment.equal

    def test_checking_writes_nothing(self, tagged):
        _edit(tagged)
        before = (_git(tagged, "status", "--porcelain"), _git(tagged, "for-each-ref"))
        baseline_tree.check(tagged)
        assert (_git(tagged, "status", "--porcelain"), _git(tagged, "for-each-ref")) == before

    def test_under_version_1_a_changed_background_is_not_drift(self, tagged):
        path = tagged / "features" / "09_shared" / "acceptance.feature"
        path.parent.mkdir()
        path.write_text(
            "Feature: Shared\n\n  Background:\n    Given a start\n\n"
            "  Scenario: One\n    Given a thing\n",
            encoding="utf-8",
        )
        _commit(tagged, "a feature with a Background")
        _git(tagged, "tag", "baseline/2026-12-09")
        path.write_text(
            path.read_text(encoding="utf-8").replace("Given a start", "Given another start"),
            encoding="utf-8",
        )
        assert baseline_tree.check(tagged, digest_version=1)[1].equal
        assert baseline_tree.check(tagged, digest_version=2)[1].drifted == ("09_shared",)


class TestCommand:
    def test_equal_exits_0(self, tagged, monkeypatch, capsys):
        code, out, err = _run(monkeypatch, capsys, tagged)
        assert code == 0 and err == ""
        assert out.strip().startswith(f"Baseline {BASELINE} (commit ")
        assert "1 feature(s) compared, none differs." in out

    def test_drift_exits_1_and_names_the_identifier(self, tagged, monkeypatch, capsys):
        _edit(tagged)
        code, out, _ = _run(monkeypatch, capsys, tagged)
        assert code == 1
        assert f"{FEATURE}: 1 revised" in out and "revised  " in out
        assert "new baseline" in out and "exactly" not in out

    def test_no_baseline_exits_2_and_says_there_is_none(self, repo, monkeypatch, capsys):  # noqa: F811
        code, out, err = _run(monkeypatch, capsys, repo)
        assert code == 2 and out == ""
        assert "no baseline/* tag" in err

    def test_a_stated_baseline_is_used(self, tagged, monkeypatch, capsys):
        code, out, _ = _run(monkeypatch, capsys, tagged, "--baseline", "baseline-1")
        assert code == 0 and "Baseline baseline-1 " in out

    def test_a_stated_name_that_is_not_a_tag_exits_2(self, tagged, monkeypatch, capsys):
        code, _, err = _run(monkeypatch, capsys, tagged, "--baseline", "main")
        assert code == 2 and "no tag named" in err

    def test_a_named_feature_narrows_it(self, tagged, monkeypatch, capsys):
        code, out, _ = _run(monkeypatch, capsys, tagged, "--feature", FEATURE)
        assert code == 0 and "1 feature(s) compared" in out

    def test_an_unknown_feature_exits_2(self, tagged, monkeypatch, capsys):
        code, _, err = _run(monkeypatch, capsys, tagged, "--feature", "no_such")
        assert code == 2 and "no_such" in err

    def test_a_target_that_does_not_exist_exits_2(self, tmp_path, monkeypatch, capsys):
        code, _, err = _run(monkeypatch, capsys, tmp_path / "absent")
        assert code == 2 and "does not exist" in err

    def test_a_directory_that_is_not_a_repository_exits_2(self, tmp_path, monkeypatch, capsys):
        code, _, _ = _run(monkeypatch, capsys, tmp_path)
        assert code == 2

    def test_the_digest_contract_version_is_an_option(self, tagged, monkeypatch, capsys):
        _edit(tagged)
        code, out, _ = _run(monkeypatch, capsys, tagged, "--digest-contract", "1")
        assert code == 1 and "revision digest contract version 1" in out

    def test_a_version_that_does_not_exist_exits_2(self, tagged, monkeypatch, capsys):
        code, _, _ = _run(monkeypatch, capsys, tagged, "--digest-contract", "3")
        assert code == 2

    def test_it_needs_no_marker_and_no_graph_setting(self, tagged, monkeypatch, capsys):
        for name in ("GOVKIT_PDG_URL", "GOVKIT_PDG_TOKEN", "GOVKIT_PDG_SERVICE_TOKEN"):
            monkeypatch.delenv(name, raising=False)
        assert not (tagged / ".govkit").exists()
        code, _, _ = _run(monkeypatch, capsys, tagged)
        assert code == 0 and not (tagged / ".govkit").exists()


def test_the_command_opens_no_connection():
    """Offline by construction: neither module imports a network client."""
    import ast

    from cli import baseline_tag, cmd_baseline

    for module in (baseline_tree, baseline_drift, baseline_tag, cmd_baseline):
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        names = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        } | {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        for banned in ("urllib", "http", "socket", "pdg_client", "verification_push"):
            assert not any(n and n.split(".")[0] == banned for n in names), (module, banned)
