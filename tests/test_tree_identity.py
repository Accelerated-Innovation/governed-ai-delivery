"""The identity of a working tree: the commit and a digest of everything Git sees.

Results count only for the tree that produced them, so the digest must change
when a file Git sees changes, and must not change when a result file is written.
These tests use a real repository.
"""

import os
import subprocess
from pathlib import Path

import pytest

from cli import tree_identity as ti


def _git(repo: Path, *args: str) -> str:
    # A hook or shell may export these; they would redirect the command.
    inherited = {k: v for k, v in os.environ.items() if k not in ti._LOCATION_VARIABLES}
    environment = dict(
        inherited,
        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
    )  # fmt: skip
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
        env=environment,
    ).stdout.strip()  # fmt: skip


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    (root / "app.py").write_text("print('one')\n", encoding="utf-8")
    (root / ".gitignore").write_text("ignored/\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "first")
    return root


def test_identity_names_the_commit(repo):
    assert ti.observe(repo).commit == _git(repo, "rev-parse", "HEAD")


def test_the_same_tree_has_the_same_digest(repo):
    assert ti.observe(repo) == ti.observe(repo)


def test_a_clean_tree_is_reported_clean(repo):
    assert ti.observe(repo).clean is True


@pytest.mark.parametrize(
    "change",
    ["modify", "stage", "untracked", "delete", "mode", "untracked-content"],
)
def test_a_change_git_sees_changes_the_digest(repo, change):
    (repo / "notes.txt").write_text("a\n", encoding="utf-8")
    before = ti.observe(repo)
    if change == "modify":
        (repo / "app.py").write_text("print('two')\n", encoding="utf-8")
    elif change == "stage":
        (repo / "app.py").write_text("print('two')\n", encoding="utf-8")
        before = ti.observe(repo)
        _git(repo, "add", "app.py")
        (repo / "app.py").write_text("print('three')\n", encoding="utf-8")
    elif change == "untracked":
        (repo / "new.py").write_text("x = 1\n", encoding="utf-8")
    elif change == "delete":
        (repo / "app.py").unlink()
    elif change == "mode":
        (repo / "app.py").chmod(0o755)
    else:
        (repo / "notes.txt").write_text("b\n", encoding="utf-8")
    after = ti.observe(repo)
    assert after.tree_digest != before.tree_digest
    assert after.clean is False


def test_a_new_commit_changes_the_commit_and_the_digest(repo):
    before = ti.observe(repo)
    (repo / "app.py").write_text("print('two')\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "second")
    after = ti.observe(repo)
    assert after.commit != before.commit
    assert after.tree_digest != before.tree_digest


def test_reverting_an_edit_restores_the_digest(repo):
    before = ti.observe(repo)
    (repo / "app.py").write_text("print('two')\n", encoding="utf-8")
    (repo / "app.py").write_text("print('one')\n", encoding="utf-8")
    assert ti.observe(repo).tree_digest == before.tree_digest


def test_an_ignored_file_does_not_change_the_digest(repo):
    before = ti.observe(repo)
    (repo / "ignored").mkdir()
    (repo / "ignored" / "cache.bin").write_text("x", encoding="utf-8")
    assert ti.observe(repo).tree_digest == before.tree_digest


def test_an_excluded_path_does_not_change_the_digest(repo):
    """Writing the result files must not make their own results stale."""
    before = ti.observe(repo, exclude=("junit.xml", "reports/eval.json"))
    (repo / "junit.xml").write_text("<testsuite/>", encoding="utf-8")
    (repo / "reports").mkdir()
    (repo / "reports" / "eval.json").write_text("{}", encoding="utf-8")
    after = ti.observe(repo, exclude=("junit.xml", "reports/eval.json"))
    assert after.tree_digest == before.tree_digest
    assert ti.observe(repo).tree_digest != before.tree_digest


def test_a_tracked_excluded_path_does_not_change_the_digest_when_edited(repo):
    (repo / "junit.xml").write_text("<testsuite/>", encoding="utf-8")
    _git(repo, "add", "junit.xml")
    _git(repo, "commit", "-q", "-m", "tracked result")
    before = ti.observe(repo, exclude=("junit.xml",))
    (repo / "junit.xml").write_text("<testsuite tests='1'/>", encoding="utf-8")
    assert ti.observe(repo, exclude=("junit.xml",)).tree_digest == before.tree_digest


def test_a_target_below_the_repository_root_sees_the_whole_repository(repo):
    """A change in a shared directory outside the target still makes results stale."""
    service = repo / "services" / "api"
    service.mkdir(parents=True)
    (service / "main.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "service")
    before = ti.observe(service, exclude=("junit.xml",))
    (service / "junit.xml").write_text("<testsuite/>", encoding="utf-8")
    assert ti.observe(service, exclude=("junit.xml",)).tree_digest == before.tree_digest
    (repo / "app.py").write_text("print('two')\n", encoding="utf-8")
    assert ti.observe(service, exclude=("junit.xml",)).tree_digest != before.tree_digest


def test_observing_writes_nothing(repo):
    def snapshot():
        return {
            p.relative_to(repo).as_posix(): (p.stat().st_mtime_ns, p.stat().st_size)
            for p in repo.rglob("*")
            if p.is_file()
        }

    (repo / "app.py").write_text("print('two')\n", encoding="utf-8")
    before = snapshot()
    ti.observe(repo)
    assert snapshot() == before


def test_a_directory_that_is_not_a_repository_is_unavailable(tmp_path):
    with pytest.raises(ti.Unavailable):
        ti.observe(tmp_path)


def test_a_repository_with_no_commit_is_unavailable(tmp_path):
    _git(tmp_path, "init", "-q")
    with pytest.raises(ti.Unavailable):
        ti.observe(tmp_path)


def test_a_missing_git_is_unavailable(repo, monkeypatch):
    monkeypatch.setenv("PATH", "")
    with pytest.raises(ti.Unavailable):
        ti.observe(repo)


@pytest.fixture
def with_submodule(repo, tmp_path):
    library = tmp_path / "library"
    library.mkdir()
    _git(library, "init", "-q", "-b", "main")
    (library / "lib.py").write_text("v = 1\n", encoding="utf-8")
    _git(library, "add", "-A")
    _git(library, "commit", "-q", "-m", "lib one")
    _git(repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(library), "lib")
    _git(repo, "commit", "-q", "-m", "add lib")
    return repo


class TestSubmodules:
    """A dependency checked out inside the repository is part of what was tested."""

    def test_an_edit_inside_a_submodule_changes_the_digest(self, with_submodule):
        before = ti.observe(with_submodule)
        (with_submodule / "lib" / "lib.py").write_text("v = 2\n", encoding="utf-8")
        after = ti.observe(with_submodule)
        assert after.tree_digest != before.tree_digest
        assert after.clean is False

    def test_an_untracked_file_inside_a_submodule_changes_the_digest(self, with_submodule):
        before = ti.observe(with_submodule)
        (with_submodule / "lib" / "new.py").write_text("x = 1\n", encoding="utf-8")
        assert ti.observe(with_submodule).tree_digest != before.tree_digest

    def test_each_submodule_commit_has_its_own_digest(self, with_submodule):
        """The parent reports "modified" for any commit other than the recorded one,
        so the commit itself has to be part of the identity."""
        lib = with_submodule / "lib"
        digests = [ti.observe(with_submodule).tree_digest]
        for value in (2, 3):
            (lib / "lib.py").write_text(f"v = {value}\n", encoding="utf-8")
            _git(lib, "commit", "-q", "-am", f"lib {value}")
            digests.append(ti.observe(with_submodule).tree_digest)
        assert len(set(digests)) == 3

    def test_an_unchanged_submodule_is_clean_and_stable(self, with_submodule):
        first = ti.observe(with_submodule)
        assert first.clean is True
        assert ti.observe(with_submodule) == first

    def test_a_submodule_that_is_not_checked_out_is_still_identified(
        self, with_submodule, tmp_path
    ):
        clone = tmp_path / "clone"
        _git(tmp_path, "clone", "-q", str(with_submodule), str(clone))
        assert ti.observe(clone) == ti.observe(clone)


def test_inherited_git_location_variables_are_not_used(repo, tmp_path, monkeypatch):
    """A hook exports GIT_DIR and GIT_INDEX_FILE; they must not redirect the observation."""
    expected = ti.observe(repo)
    other = tmp_path / "other"
    other.mkdir()
    _git(other, "init", "-q", "-b", "main")
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(other))
    monkeypatch.setenv("GIT_INDEX_FILE", str(other / ".git" / "index"))
    assert ti.observe(repo) == expected


def test_an_index_that_changes_during_the_observation_is_unavailable(repo, monkeypatch):
    real = ti._git
    calls = {"stage": 0}

    def staged_meanwhile(directory, *args):
        output = real(directory, *args)
        if args[:2] == ("ls-files", "--stage"):
            calls["stage"] += 1
            if calls["stage"] == 2:
                return output + b"changed"
        return output

    monkeypatch.setattr(ti, "_git", staged_meanwhile)
    with pytest.raises(ti.Unavailable) as error:
        ti.observe(repo)
    assert "changed while" in str(error.value)


def test_an_excluded_path_inside_a_submodule_stays_excluded(with_submodule):
    """A result file written inside a submodule must not make its own results stale."""
    exclude = ("lib/junit.xml",)
    before = ti.observe(with_submodule, exclude=exclude)
    (with_submodule / "lib" / "junit.xml").write_text("<testsuite/>", encoding="utf-8")
    assert ti.observe(with_submodule, exclude=exclude).tree_digest == before.tree_digest
    (with_submodule / "lib" / "other.xml").write_text("<x/>", encoding="utf-8")
    assert ti.observe(with_submodule, exclude=exclude).tree_digest != before.tree_digest


class TestBaselineTag:
    def test_a_tag_names_its_commit(self, repo):
        _git(repo, "tag", "v1")
        _git(repo, "tag", "-a", "v2", "-m", "annotated")
        head = _git(repo, "rev-parse", "HEAD")
        assert ti.tag_commit(repo, "v1") == ti.tag_commit(repo, "v2") == head

    @pytest.mark.parametrize("name", ["main", "HEAD", "", "-x", "v 1", "nope"])
    def test_anything_else_is_not_a_tag(self, repo, name):
        with pytest.raises(ti.Unavailable):
            ti.tag_commit(repo, name)

    @pytest.mark.parametrize("name", ["v1^{}", "v1~1", "v1^0", "v1@{0}", "v1:app.py", "v1.."])
    def test_revision_syntax_through_a_tag_is_not_a_tag(self, repo, name):
        (repo / "app.py").write_text("print('two')\n", encoding="utf-8")
        _git(repo, "commit", "-q", "-am", "second")
        _git(repo, "tag", "-a", "v1", "-m", "annotated")
        with pytest.raises(ti.Unavailable):
            ti.tag_commit(repo, name)

    def test_a_branch_with_the_tags_name_is_not_read(self, repo):
        _git(repo, "branch", "v3")
        with pytest.raises(ti.Unavailable):
            ti.tag_commit(repo, "v3")

    def test_a_file_is_read_as_the_commit_holds_it(self, repo):
        first = _git(repo, "rev-parse", "HEAD")
        (repo / "app.py").write_text("print('two')\n", encoding="utf-8")
        _git(repo, "commit", "-q", "-am", "second")
        assert ti.file_at(repo, first, "app.py", 100) == b"print('one')\n"
        assert ti.file_at(repo, first, "missing.py", 100) is None

    def test_a_path_is_relative_to_the_target(self, repo):
        (repo / "sub").mkdir()
        (repo / "sub" / "a.txt").write_text("a", encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "sub")
        head = _git(repo, "rev-parse", "HEAD")
        assert ti.file_at(repo / "sub", head, "a.txt", 100) == b"a"
        assert ti.file_at(repo / "sub", head, "app.py", 100) is None

    def test_a_link_a_directory_and_a_large_file_are_refused(self, repo):
        (repo / "link.py").symlink_to("app.py")
        (repo / "dir").mkdir()
        (repo / "dir" / "a.txt").write_text("a", encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "more")
        head = _git(repo, "rev-parse", "HEAD")
        for path, limit in (("link.py", 100), ("dir", 100), ("app.py", 3)):
            with pytest.raises(ti.Unavailable):
                ti.file_at(repo, head, path, limit)


def _commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", name)
    return _git(repo, "rev-parse", "HEAD")


class TestTagsReaching:
    """The tags under a prefix whose commit the judged commit descends from (B3, #309)."""

    def test_tags_on_ancestors_are_listed_by_their_short_name(self, repo):
        first = _git(repo, "rev-parse", "HEAD")
        _git(repo, "tag", "baseline/1")
        second = _commit(repo, "b.txt")
        _git(repo, "tag", "-a", "baseline/2", "-m", "annotated")
        _commit(repo, "c.txt")
        assert ti.tags_reaching(repo, "baseline/") == {"baseline/1": first, "baseline/2": second}

    def test_a_tag_on_a_commit_that_is_not_an_ancestor_is_left_out(self, repo):
        _git(repo, "tag", "baseline/1")
        _git(repo, "checkout", "-q", "-b", "other")
        _commit(repo, "other.txt")
        _git(repo, "tag", "baseline/other")
        _git(repo, "checkout", "-q", "main")
        _commit(repo, "main.txt")
        _git(repo, "tag", "baseline/ahead")
        _git(repo, "checkout", "-q", "HEAD~1")
        assert set(ti.tags_reaching(repo, "baseline/")) == {"baseline/1"}

    def test_only_tags_under_the_prefix_count(self, repo):
        _git(repo, "tag", "v1")
        _git(repo, "tag", "baselines")
        _git(repo, "tag", "release/baseline/1")
        _git(repo, "branch", "baseline/branch")
        assert ti.tags_reaching(repo, "baseline/") == {}

    def test_a_tag_that_names_no_commit_is_left_out(self, repo):
        tree = _git(repo, "rev-parse", "HEAD^{tree}")
        _git(repo, "tag", "baseline/tree", tree)
        assert ti.tags_reaching(repo, "baseline/") == {}

    def test_a_stated_commit_is_judged_in_place_of_head(self, repo):
        first = _git(repo, "rev-parse", "HEAD")
        _commit(repo, "b.txt")
        _git(repo, "tag", "baseline/2")
        assert ti.tags_reaching(repo, "baseline/", first) == {}

    @pytest.mark.parametrize("commit", ["", "-x", "no-such-branch", "HEAD~99"])
    def test_a_commit_that_does_not_exist_is_unavailable(self, repo, commit):
        with pytest.raises(ti.Unavailable):
            ti.tags_reaching(repo, "baseline/", commit)

    @pytest.mark.parametrize("prefix", ["", "baseline", "-b/", "a b/", "a*/", "../"])
    def test_a_prefix_that_is_not_a_plain_folder_is_unavailable(self, repo, prefix):
        with pytest.raises(ti.Unavailable):
            ti.tags_reaching(repo, prefix)

    def test_a_directory_that_is_not_a_repository_is_unavailable(self, tmp_path):
        with pytest.raises(ti.Unavailable):
            ti.tags_reaching(tmp_path, "baseline/")


class TestNearest:
    def test_of_a_line_of_commits_the_last_is_nearest(self, repo):
        first = _git(repo, "rev-parse", "HEAD")
        second = _commit(repo, "b.txt")
        third = _commit(repo, "c.txt")
        assert ti.nearest(repo, [first, third, second]) == [third]

    def test_one_commit_is_its_own_nearest(self, repo):
        head = _git(repo, "rev-parse", "HEAD")
        assert ti.nearest(repo, [head, head]) == [head]

    def test_commits_on_two_sides_of_a_merge_are_both_nearest(self, repo):
        _git(repo, "checkout", "-q", "-b", "side")
        side = _commit(repo, "side.txt")
        _git(repo, "checkout", "-q", "main")
        main = _commit(repo, "main.txt")
        _git(repo, "merge", "-q", "--no-ff", "-m", "merge", "side")
        assert sorted(ti.nearest(repo, [side, main])) == sorted([side, main])

    def test_no_commit_has_no_nearest(self, repo):
        assert ti.nearest(repo, []) == []

    def test_something_that_is_not_a_commit_hash_is_unavailable(self, repo):
        with pytest.raises(ti.Unavailable):
            ti.nearest(repo, ["HEAD", "--all"])


class TestDirectoriesAt:
    def test_the_directories_a_commit_holds_under_a_path(self, repo):
        for name in ("features/b_two/acceptance.feature", "features/a_one/nfrs.md"):
            (repo / name).parent.mkdir(parents=True)
            (repo / name).write_text("x", encoding="utf-8")
        (repo / "features" / "README.md").write_text("x", encoding="utf-8")
        head = _commit(repo, "marker.txt")
        (repo / "features" / "c_untracked").mkdir()
        assert ti.directories_at(repo, head, "features") == ["a_one", "b_two"]

    def test_a_commit_without_the_path_holds_none(self, repo):
        head = _git(repo, "rev-parse", "HEAD")
        assert ti.directories_at(repo, head, "features") == []

    def test_a_target_below_the_root_reads_its_own_path(self, repo):
        (repo / "svc" / "features" / "one").mkdir(parents=True)
        (repo / "svc" / "features" / "one" / "a.txt").write_text("x", encoding="utf-8")
        head = _commit(repo, "marker.txt")
        assert ti.directories_at(repo / "svc", head, "features") == ["one"]
        assert ti.directories_at(repo, head, "features") == []
