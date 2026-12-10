"""A published artifact may be named by a relative path with `..` (#317).

`govkit verification-run build --output ../run.json` was refused although the
file was new and outside the target. A `..` is accepted only where reading it
as text and following it on disk give the same directory, so a path through a
link is still refused.
"""

from __future__ import annotations

import json
import os
import sys

import pytest

from cli.artifact_publication import publish_assessment
from cli.schema_validation import DocumentError

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX directory handles")


@pytest.fixture
def target(tmp_path, monkeypatch):
    found = tmp_path.resolve() / "work" / "target"
    found.mkdir(parents=True)
    monkeypatch.chdir(found)
    return found


def test_a_relative_path_beside_the_target_is_written(target):
    publish_assessment({"a": 1}, target, "../run.json")
    assert json.loads((target.parent / "run.json").read_text(encoding="utf-8")) == {"a": 1}


def test_a_parent_segment_inside_an_absolute_path_is_written(target):
    (target.parent / "out").mkdir()
    publish_assessment({"a": 1}, target, target.parent / "out" / ".." / "run.json")
    assert (target.parent / "run.json").is_file()


def test_a_parent_segment_that_leads_back_into_the_target_is_refused(target):
    (target / "sub").mkdir()
    with pytest.raises(DocumentError, match="outside"):
        publish_assessment({"a": 1}, target, "../target/sub/../run.json")
    assert not (target / "run.json").exists()


def test_an_existing_file_is_still_never_replaced(target):
    (target.parent / "run.json").write_text("keep", encoding="utf-8")
    with pytest.raises((OSError, ValueError)):
        publish_assessment({"a": 1}, target, "../run.json")
    assert (target.parent / "run.json").read_text(encoding="utf-8") == "keep"


def test_a_parent_segment_after_a_link_is_refused(target):
    # `linked/..` is the link's parent as text and the real directory's parent
    # on disk. The two differ, so nothing is written to either.
    elsewhere = target.parent.parent / "elsewhere" / "deep"
    elsewhere.mkdir(parents=True)
    (target.parent / "linked").symlink_to(elsewhere, target_is_directory=True)
    with pytest.raises((OSError, ValueError)):
        publish_assessment({"a": 1}, target, "../linked/../run.json")
    assert not (target.parent / "run.json").exists()
    assert not (elsewhere.parent / "run.json").exists()


def test_a_path_through_a_link_is_still_refused(target):
    elsewhere = target.parent / "elsewhere"
    elsewhere.mkdir()
    (target.parent / "linked").symlink_to(elsewhere, target_is_directory=True)
    with pytest.raises((OSError, ValueError)):
        publish_assessment({"a": 1}, target, "../linked/run.json")
    assert not os.listdir(elsewhere)


def test_a_link_that_a_parent_segment_cancels_is_refused(target):
    # `linked` points at a sibling, so `linked/..` is the same directory read
    # either way. The path still passes through a link, and is refused.
    elsewhere = target.parent / "elsewhere"
    elsewhere.mkdir()
    (target.parent / "linked").symlink_to(elsewhere, target_is_directory=True)
    with pytest.raises(DocumentError, match="link"):
        publish_assessment({"a": 1}, target, "../linked/../run.json")
    assert not (target.parent / "run.json").exists()


def test_a_missing_directory_is_not_called_a_link(target):
    with pytest.raises(DocumentError) as refused:
        publish_assessment({"a": 1}, target, "../missing/../gone/run.json")
    assert "link" not in str(refused.value)
    assert "does not exist" in str(refused.value)


def test_a_parent_segment_after_a_file_is_refused(target):
    # `not-a-directory/..` cannot be followed on disk, whatever it reads as.
    (target.parent / "not-a-directory").write_text("a file", encoding="utf-8")
    with pytest.raises(DocumentError, match="not a directory"):
        publish_assessment({"a": 1}, target, "../not-a-directory/../run.json")
    assert not (target.parent / "run.json").exists()
