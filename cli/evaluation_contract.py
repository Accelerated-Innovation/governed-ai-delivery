# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Offline v2 rules shared with AIPOS. Callers supply the trusted schema and parsed YAML."""

from jsonschema import Draft202012Validator


def validate_shared(document: dict, schema: dict, *, require_ready: bool = True) -> None:
    if not isinstance(document, dict) or document.get("version") != 2:
        raise ValueError("expected evaluation contract version 2")
    error = next(Draft202012Validator(schema).iter_errors(document), None)
    if error:
        if error.path and error.path[-1] == "comparator":
            raise ValueError(
                f"{error.json_path}: unsupported comparison (use >=, <=, == or between)"
            )
        raise ValueError(f"{error.json_path}: {error.message}")
    names, references = set(), set()
    for item in document["criteria"]:
        name = item["name"]
        if name in names:
            raise ValueError(f"duplicate criterion name {name!r}")
        names.add(name)
        if "id" in item:
            if item["id"] in references:
                raise ValueError(f"duplicate criterion id {item['id']!r}")
            references.add(item["id"])
        target = item.get("target", {})
        if target.get("comparator") == "between" and target["value_high"] < target["value"]:
            raise ValueError(f"{name}: value_high must be at least value")
    if require_ready and document["status"] != "ready":
        raise ValueError(
            "draft criteria cannot be executed. Resolve the owned open questions first"
        )
