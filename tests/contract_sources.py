"""Where this repository holds the contract documents and planning templates.

They live in the `architecture-contracts` pack folder (ADR 0048) and install
to the same relative paths in a project. Tests that read a bundled source by
its project path join it to `CONTRACTS`.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACTS = REPO_ROOT / "extensions" / "architecture-contracts"
