"""Reviewed text added to installed rules after the captured 0.26.0 release.

The parity tests remove exactly this text, then compare every other byte with
the release capture.
"""

from cli.headers import compute_block_body_hash, extract_block_body, parse_block_hash

FIRST_BASELINE = b"""One exception: no tag is printed and `.govkit/profile.yaml` contains
`publishing: true`. The project then reports its results, and they cannot be
counted until a first baseline exists. If the clone may lack tags, ask the
person to run `git fetch --tags`, then run the command above again before you
decide which case applies. If the fetch fails, say that you cannot tell
whether a baseline exists, and do not ask for a first one. If there is still
no tag and planning added or changed a feature's `acceptance.feature` or
`eval_criteria.yaml`, tell the person that no baseline tag was found, and
that once these definitions are reviewed and merged, a person needs to tag
the first one. Do not tag it yourself, and skip the rest of this section.

"""


def without_first_baseline(content: bytes) -> bytes:
    """Remove the first-baseline paragraph, which every baseline section must hold once."""
    if b"## Baseline tag (skip" not in content:
        return content
    assert content.count(FIRST_BASELINE) == 1
    return content.replace(FIRST_BASELINE, b"")


def with_current_block_hash(content: bytes) -> bytes:
    """Replace only the digest a managed block records, keeping every other byte."""
    text = content.decode()
    recorded, body = parse_block_hash(text), extract_block_body(text)
    assert recorded is not None and body is not None and text.count(recorded) == 1
    return text.replace(recorded, compute_block_body_hash(body)).encode()
