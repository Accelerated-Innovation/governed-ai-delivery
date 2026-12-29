# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""govkit seal-contract — complete a behavior contract and print its digest (#382).

Exit codes: 0 sealed, 1 refused (the file is unchanged and no digest is
printed), 2 could not start. The logic is in `contract_seal.py`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import contract_seal, paths
from .cmd_validate_contract import _checkouts


def _read(path: Path) -> dict:
    try:
        contract = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as broken:  # ValueError covers bad JSON and bad UTF-8
        print(f"cannot read the contract {path}: {broken}", file=sys.stderr)
        sys.exit(2)
    if not isinstance(contract, dict):
        print(f"{path} is not a contract: it holds no JSON object", file=sys.stderr)
        sys.exit(2)
    return contract


def _declares_sources(contract: dict) -> bool:
    sources = contract.get("sources")
    return isinstance(sources, list) and all(isinstance(source, dict) for source in sources)


def cmd_seal_contract(args: argparse.Namespace) -> None:
    path = Path(args.contract).resolve()
    contract = _read(path)
    # `_checkouts` reads the sources before their shape has been checked. When
    # they have none, no checkout matters: the shape is what gets refused.
    declared = contract if _declares_sources(contract) else {}
    sealed = contract_seal.seal(contract, _checkouts(args, declared, Path(args.target).resolve()))

    if sealed.refusals:
        for refusal in sealed.refusals:
            print(f"REFUSED  {refusal}", file=sys.stderr)
        print("\nNot sealed. The contract file is unchanged.", file=sys.stderr)
        sys.exit(1)

    if sealed.filled:
        text = json.dumps(sealed.contract, indent=2, ensure_ascii=False) + "\n"
        path.write_text(text, encoding="utf-8", newline="\n")
    print(f"filled {sealed.filled} content digest(s) in {path}")
    print(
        "This is not an approval. Whether the contract authorizes work is the decision service's answer."
    )
    print(f"digest: {sealed.digest}")


def register(subparsers) -> None:
    """Register the `seal-contract` subcommand and its arguments."""
    p = subparsers.add_parser(
        "seal-contract",
        help="Fill a behavior contract's content digests and print the digest an approval binds",
    )
    p.add_argument("--target", required=True, help=paths.TARGET_HELP)
    p.add_argument("--contract", required=True, help="Path to the contract JSON to complete")
    p.add_argument(
        "--source",
        action="append",
        metavar="KEY=PATH",
        default=[],
        help="Checkout for a declared source, repeatable. Required when the contract "
        "spans more than one source; a single-source contract defaults to --target.",
    )
    p.set_defaults(func=cmd_seal_contract)
