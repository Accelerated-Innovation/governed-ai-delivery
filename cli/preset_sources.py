# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""What a preset's own references name: text and capabilities this release ships.

A preset profile cites `govkit:preset/<revision>` and `govkit:policy/<revision>`. They
are not files in the project, so request planning reads their content from here. The
content of a published revision does not change; a change needs a new revision.
"""

from __future__ import annotations

from .schema_validation import canonical_json

REVISION = 1
BASE = (
    "application-governance",
    "architecture-contracts",
    "gherkin-delivery",
    "agent-governance",
    "delivery-assurance",
)
MODEL = ("llm-evaluation", "genai-operations")
MODEL_SERVICE = ("llm-application",)  # Added for an API or CLI project.
POLICY = (
    "Review behavior, Gherkin scenarios, non-functional requirements and architecture "
    "before implementation. Plan the work, test it and record evidence. Obtain team "
    "approval for decisions. Forecasts are advisory. CI templates stay inactive. "
    "No external checks, publishing or credentials are enabled by default."
)
MODEL_POLICY = " Review GenAI preflight and model evaluation evidence where applicable."
_PRESETS = {
    "spec-driven": (BASE, (), POLICY),
    "genai": (BASE + MODEL, MODEL_SERVICE, POLICY + MODEL_POLICY),
}


def revision(name: str) -> str:
    return f"{name}@{REVISION}"


def preset_reference(revision: str) -> str:
    return f"govkit:preset/{revision}"


def policy_reference(revision: str) -> str:
    return f"govkit:policy/{revision}"


def _contents() -> dict[str, bytes]:
    contents = {}
    for name, (capabilities, service, policy) in _PRESETS.items():
        current = revision(name)
        definition = {
            "preset": current,
            "capabilities": list(capabilities),
            "service_capabilities": list(service),
        }
        contents[preset_reference(current)] = canonical_json(definition).encode()
        contents[policy_reference(current)] = policy.encode()
    return contents


_CONTENTS = _contents()


def bundled_source(profile, reference: str) -> bytes | None:
    """The bytes behind one of the profile's own bundled sources, or None.

    Only the profile's source and its policy source are answered: a request or a
    contract cannot name a preset to satisfy its own obligation. A revision this
    release does not ship is None too, and stays unavailable.
    """
    document = profile.document
    own = {document["source"]["reference"], document["policy"]["source"]["reference"]}
    return _CONTENTS.get(reference) if reference in own else None
