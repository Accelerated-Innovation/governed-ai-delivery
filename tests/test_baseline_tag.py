"""The current baseline is the nearest `baseline/*` tag, read from Git (B3, #309).

These tests use a real repository. GovKit creates no tag: each test makes its own.
"""

import pytest

from cli import baseline_tag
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
