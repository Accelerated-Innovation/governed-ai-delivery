"""The current baseline is the nearest `baseline/*` tag, read from Git (B3, #309).

These tests use a real repository. GovKit creates no tag: each test makes its own.
"""

import pytest

from cli import baseline_tag, tree_identity
from tests.test_tree_identity import _commit, _git, repo  # noqa: F401


def test_the_nearest_ancestor_tag_is_the_baseline(repo):  # noqa: F811
    _git(repo, "tag", "baseline/2026-11-01")
    second = _commit(repo, "b.txt")
    _git(repo, "tag", "baseline/2026-12-01")
    _commit(repo, "c.txt")
    found = baseline_tag.resolve(repo)
    assert (found.tag, found.commit, found.stated) == ("baseline/2026-12-01", second, False)


def test_a_tag_on_the_judged_commit_itself_is_the_baseline(repo):  # noqa: F811
    _git(repo, "tag", "baseline/1")
    assert baseline_tag.resolve(repo).tag == "baseline/1"


def test_the_order_is_gits_and_not_the_names(repo):  # noqa: F811
    """A name that sorts later is not a later baseline."""
    _git(repo, "tag", "baseline/zz-first")
    _commit(repo, "b.txt")
    _git(repo, "tag", "baseline/aa-second")
    assert baseline_tag.resolve(repo).tag == "baseline/aa-second"


def test_a_tag_ahead_of_the_judged_commit_is_not_its_baseline(repo):  # noqa: F811
    _git(repo, "tag", "baseline/1")
    _commit(repo, "b.txt")
    _git(repo, "tag", "baseline/2")
    _git(repo, "checkout", "-q", "HEAD~1")
    assert baseline_tag.resolve(repo).tag == "baseline/1"


def test_no_baseline_tag_is_an_error_and_not_an_empty_answer(repo):  # noqa: F811
    _git(repo, "tag", "v1")
    with pytest.raises(baseline_tag.BaselineError) as none:
        baseline_tag.resolve(repo)
    assert none.value.code == baseline_tag.NO_BASELINE
    assert "baseline/" in str(none.value)


def test_two_tags_on_the_nearest_commit_are_not_chosen_between(repo):  # noqa: F811
    _git(repo, "tag", "baseline/a")
    _git(repo, "tag", "baseline/b")
    with pytest.raises(baseline_tag.BaselineError) as several:
        baseline_tag.resolve(repo)
    assert several.value.code == baseline_tag.SEVERAL_BASELINES
    assert "baseline/a" in str(several.value) and "baseline/b" in str(several.value)
    assert "--baseline" in str(several.value)


def test_tags_on_two_sides_of_a_merge_are_not_chosen_between(repo):  # noqa: F811
    _git(repo, "checkout", "-q", "-b", "side")
    _commit(repo, "side.txt")
    _git(repo, "tag", "baseline/side")
    _git(repo, "checkout", "-q", "main")
    _commit(repo, "main.txt")
    _git(repo, "tag", "baseline/main")
    _git(repo, "merge", "-q", "--no-ff", "-m", "merge", "side")
    with pytest.raises(baseline_tag.BaselineError) as several:
        baseline_tag.resolve(repo)
    assert several.value.code == baseline_tag.SEVERAL_BASELINES


def test_a_stated_tag_overrides_the_nearest(repo):  # noqa: F811
    first = _git(repo, "rev-parse", "HEAD")
    _git(repo, "tag", "baseline/1")
    _commit(repo, "b.txt")
    _git(repo, "tag", "baseline/2")
    found = baseline_tag.resolve(repo, "baseline/1")
    assert (found.tag, found.commit, found.stated) == ("baseline/1", first, True)


def test_a_stated_tag_settles_two_on_one_commit(repo):  # noqa: F811
    _git(repo, "tag", "baseline/a")
    _git(repo, "tag", "baseline/b")
    assert baseline_tag.resolve(repo, "baseline/b").tag == "baseline/b"


@pytest.mark.parametrize("stated", ["baseline/none", "main", "HEAD", "baseline/1~1", "-x"])
def test_a_stated_name_that_is_not_a_tag_is_an_error(repo, stated):  # noqa: F811
    _git(repo, "tag", "baseline/1")
    with pytest.raises(baseline_tag.BaselineError) as wrong:
        baseline_tag.resolve(repo, stated)
    assert wrong.value.code == baseline_tag.NOT_A_TAG


def test_a_directory_that_is_not_a_repository_is_an_error(tmp_path):
    with pytest.raises(baseline_tag.BaselineError) as wrong:
        baseline_tag.resolve(tmp_path)
    assert wrong.value.code == baseline_tag.UNAVAILABLE


def test_resolving_writes_nothing(repo):  # noqa: F811
    _git(repo, "tag", "baseline/1")
    before = _git(repo, "for-each-ref")
    baseline_tag.resolve(repo)
    assert _git(repo, "for-each-ref") == before
    assert _git(repo, "status", "--porcelain") == ""


def test_the_codes_are_a_closed_set():
    assert baseline_tag.CODES == (
        "no-baseline",
        "several-baselines",
        "not-a-tag",
        "unavailable",
    )


def test_a_tag_that_names_no_commit_is_left_out(repo):  # noqa: F811
    _git(repo, "tag", "baseline/1")
    _git(repo, "tag", "baseline/a-tree", "HEAD^{tree}")
    assert baseline_tag.resolve(repo).tag == "baseline/1"


def test_an_annotated_tag_is_a_baseline(repo):  # noqa: F811
    first = _git(repo, "rev-parse", "HEAD")
    _git(repo, "tag", "-a", "-m", "cut", "baseline/1")
    _git(repo, "tag", "-a", "-m", "again", "baseline/nested", "baseline/1")
    _commit(repo, "b.txt")
    found = tree_identity.tags_reaching(repo, "baseline/")
    assert found == {"baseline/1": first, "baseline/nested": first}


def test_the_listed_object_is_used_and_the_tag_name_is_not_read_again(repo, monkeypatch):  # noqa: F811
    """A tag moved after it was listed must not change the commit that passed the filter."""
    first = _git(repo, "rev-parse", "HEAD")
    _git(repo, "tag", "baseline/1")

    def moved(*_):
        raise AssertionError("the tag name was read a second time")

    monkeypatch.setattr(tree_identity, "tag_commit", moved)
    assert tree_identity.tags_reaching(repo, "baseline/") == {"baseline/1": first}


def test_a_git_failure_while_reading_a_tag_is_not_a_missing_tag(repo, monkeypatch):  # noqa: F811
    """A nearer tag that Git cannot read must not leave an older one as the baseline."""
    _git(repo, "tag", "baseline/1")
    _commit(repo, "b.txt")
    _git(repo, "tag", "-a", "-m", "new", "baseline/2")
    real = tree_identity._git

    def one_step(directory, *args):
        """A Git that lists a tag of a tag one step deep, then fails to follow it."""
        if args[0] == "cat-file" or any(a.endswith("^{}") for a in args):
            raise tree_identity.Unavailable("`git` failed")
        answer = real(directory, *args)
        if args[0] != "for-each-ref":
            return answer
        lines = []
        for line in answer.decode().splitlines():
            reference, kind, name, *_ = line.split(" ")
            lines.append(f"{reference} tag {name} tag {name}" if kind == "tag" else line)
        return "\n".join(lines).encode()

    monkeypatch.setattr(tree_identity, "_git", one_step)
    with pytest.raises(baseline_tag.BaselineError) as stopped:
        baseline_tag.resolve(repo)
    assert stopped.value.code == baseline_tag.UNAVAILABLE


def test_a_shallow_clone_without_the_tag_says_it_is_shallow(repo, tmp_path):  # noqa: F811
    _git(repo, "tag", "baseline/1")
    _commit(repo, "b.txt")
    clone = tmp_path / "shallow"
    _git(tmp_path, "clone", "-q", "--depth", "1", repo.as_uri(), str(clone))
    with pytest.raises(baseline_tag.BaselineError) as none:
        baseline_tag.resolve(clone)
    assert none.value.code == baseline_tag.NO_BASELINE
    assert "shallow" in str(none.value)


def test_a_shallow_clone_that_holds_the_tag_off_its_history_cannot_say_no_baseline(
    repo, tmp_path  # noqa: F811
):
    _git(repo, "tag", "baseline/1")
    _commit(repo, "b.txt")
    clone = tmp_path / "shallow"
    _git(tmp_path, "clone", "-q", "--depth", "1", repo.as_uri(), str(clone))
    assert baseline_tag.hidden_by_shallow(clone) is None  # the tag was not fetched
    _git(clone, "fetch", "-q", "--depth", "1", "origin", "tag", "baseline/1")
    hidden = baseline_tag.hidden_by_shallow(clone)
    assert hidden.code == baseline_tag.UNAVAILABLE and "shallow" in str(hidden)
    assert "baseline/1" in str(hidden) and "--baseline" in str(hidden)
    assert baseline_tag.hidden_by_shallow(repo) is None  # a full clone


def test_a_full_clone_without_a_tag_does_not_mention_shallow(repo):  # noqa: F811
    with pytest.raises(baseline_tag.BaselineError) as none:
        baseline_tag.resolve(repo)
    assert "shallow" not in str(none.value)
