"""Reviewed text added to installed rules after the captured 0.26.0 release.

The parity tests remove exactly this text, then compare every other byte with
the release capture.
"""

FIRST_BASELINE = b"""One exception: no tag is printed and `.govkit/profile.yaml` contains
`publishing: true`. The project then reports its results, and they cannot be
counted until a first baseline exists. If the clone may lack tags, ask the
person to run `git fetch --tags`, then run the command above again before you
decide which case applies. If there is still no tag and planning added or
changed a feature's `acceptance.feature` or `eval_criteria.yaml`, tell the
person that no baseline tag was found, and that once these definitions are
reviewed and merged, a person needs to tag the first one. Do not tag it
yourself, and skip the rest of this section.

"""


def without_first_baseline(content: bytes) -> bytes:
    """Remove the first-baseline paragraph, which every baseline section must hold once."""
    if b"## Baseline tag (skip" not in content:
        return content
    assert content.count(FIRST_BASELINE) == 1
    return content.replace(FIRST_BASELINE, b"")
