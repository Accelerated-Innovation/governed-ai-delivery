# Copyright 2026 Accelerated Innovation
# Licensed under the Apache License, Version 2.0.
"""Local caller discovery. Never execute workflow code or contact CI providers."""

from __future__ import annotations

import posixpath
import re
import stat

import yaml

from .pipeline_layout import DESTINATIONS
from .unapply_state import Unsafe

_YAML = (".yaml", ".yml")
_GOVKIT = re.compile(r"(?<![\w])govkit(?:\b|_)", re.I)
_PDG = re.compile(
    r"\bpdg[-_ ](?:authority|report|publish)|\bgovkit_pdg_|/verification-run\.yml", re.I
)


def _callers(view):
    # Do not scan ci/github or ci/azure as callers. They hold inactive templates.
    for name in view.children(""):
        if name.lower().startswith("azure-pipelines") and name.lower().endswith(_YAML):
            yield name
    for folder in (".github/workflows", ".azure", ".azure-pipelines", "pipelines"):
        pending = [folder]
        while pending:
            parent = pending.pop()
            for name in view.children(parent):
                if name in (".git", ".govkit"):
                    continue
                path = f"{parent}/{name}"
                info = view.info(path)
                if info and stat.S_ISDIR(info.st_mode):
                    if folder != ".github/workflows":
                        pending.append(path)
                elif name.lower().endswith(_YAML):
                    yield path
    for path in DESTINATIONS.values():
        if view.info(path):
            yield path


def _values(content):
    """Inspect YAML values, ignoring comments and display names. Do not expand aliases."""
    node = yaml.compose(content, Loader=yaml.BaseLoader)
    pending, visited = [("", node)], set()
    while pending:
        key, node = pending.pop()
        if node is None or id(node) in visited:
            continue
        visited.add(id(node))
        if isinstance(node, yaml.MappingNode):
            pending.extend(
                (k.value, v) for k, v in node.value if k.value not in ("name", "displayName")
            )
        elif isinstance(node, yaml.SequenceNode):
            pending.extend((key, v) for v in node.value)
        else:
            for line in node.value.splitlines():
                if not line.strip().startswith("#"):
                    yield key, line


def _local_yaml(caller, key, value):
    """Follow literal local includes only. Never fetch repositories or evaluate variables."""
    if any(c in value for c in ("@", "$", "{{", "\\")):
        return ()
    if key == "uses" and value.startswith("./"):
        local = posixpath.normpath(value)
        if local == ".":
            return ("action.yml", "action.yaml")
        if local.endswith(_YAML):
            return (local,)
        return (local + "/action.yml", local + "/action.yaml")
    if key == "template" and value.endswith(_YAML):
        local = posixpath.join(posixpath.dirname(caller), value)
        return (posixpath.normpath(local.lstrip("/")),)
    return ()


def removal_dependencies(view, operations, *, active):
    """Use the same set of at-risk gates for review and verification."""
    gates = {
        op["path"]
        for op in operations
        if op["path"].startswith(("ci/github/", "ci/azure/"))
        and op["path"].endswith(".yml")
        and (active or op["kind"] == "template" and op["action"] == "remove")
    }
    if active or gates:
        yield from dependencies(view, gates, active=active)


def dependencies(view, gates, *, active):
    """Identify the caller and the relevant gate without printing source lines."""
    pending = sorted(_callers(view), reverse=True)
    seen = set()
    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        data = view.read(path)
        if data is None:
            raise Unsafe(path, "Pipeline changed during inspection. Preview again.")
        try:
            references = set()
            for key, value in _values(data):
                for included in _local_yaml(path, key, value):
                    if included not in gates and view.info(included):
                        pending.append(included)
                normalized = value.replace("\\", "/")
                for gate in gates:
                    if re.search(
                        r"(?:^|[/\s'\"=])"
                        + re.escape(gate.rsplit("/", 1)[-1])
                        + r"(?:$|[@\s'\"?#])",
                        normalized,
                        re.I,
                    ):
                        references.add(gate)
                if active:
                    if _PDG.search(value):
                        references.add("PDG reporting or authority")
                    if _GOVKIT.search(value):
                        references.add("GovKit")
            if active and path in DESTINATIONS.values():
                references.add("generated GovKit integration")
            if references:
                yield {"path": path, "references": sorted(references)}
        except (yaml.YAMLError, UnicodeError, RecursionError) as exc:
            raise Unsafe(
                path, "Cannot verify this pipeline. Check the YAML and preview again."
            ) from exc
