#!/usr/bin/env python3
# Copyright 2026 Accelerated Innovation
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
"""govkit doctor — read-only governance fit validator.

Reads verified project settings or a legacy marker, runs registered checks,
emits ValidationFindings, and exits non-zero on errors. Designed
to run in CI alongside `govkit validate` (which covers per-feature
compliance; doctor covers governance fit).

Per A9: when --target is omitted, doctor auto-discovers installations
under cwd so monorepos get checked per-app.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

# ---------------------------------------------------------------------------
# Finding model
# ---------------------------------------------------------------------------
from . import development_token
from .agent_layout import AGENT_LAYOUTS
from .fs import read_text_or_none
from .headers import GOVKIT_BLOCK_BEGIN, GOVKIT_BLOCK_END
from .marker import MARKER_DIRNAME, MARKER_FILENAME
from .project_settings import SettingsError, has_profile_state, project_settings
from .project_writer import RECOVERY

Severity = Literal["error", "warning", "info"]


@dataclass
class ValidationFinding:
    """A single doctor finding. `id` is the check id (e.g. "D001") so users
    can grep, suppress, or cite a specific check."""
    id: str
    severity: Severity
    category: str
    message: str
    suggested_action: str
    file: str | None = None


# Registry of checks. Each entry is (id, callable). Callables take
# (target, marker) and return list[ValidationFinding].
# Populated by subsequent chunks (PR4-B+); the skeleton ships empty so the
# pristine-install test verifies "no checks fire" cleanly.
_CHECKS: list[tuple[str, callable]] = []


def _register_check(check_id: str):
    """Decorator to register a check function.

    Each check takes (target: Path, marker: dict) and returns a list of
    ValidationFinding. Checks must not raise — return empty list on
    indeterminate state.
    """
    def decorator(fn):
        _CHECKS.append((check_id, fn))
        return fn
    return decorator


# ---------------------------------------------------------------------------
# Rule-tree resolution (agent-aware)
# ---------------------------------------------------------------------------


def _parse_frontmatter(text: str) -> dict | None:
    """Extract YAML frontmatter from a markdown file. Returns None if absent."""
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    import yaml
    try:
        return yaml.safe_load(text[3:end])
    except yaml.YAMLError:
        return None


def _iter_rule_files(target: Path, rules_dir: Path) -> list[Path]:
    """Find every rule file at or below target/<rules_dir>.

    The scan is recursive: govkit owns a `govkit/` subtree under the rules dir,
    and teams may nest their own rules, so a top-level glob would silently skip
    both. `*.instructions.md` (copilot) is a subset of `*.md`, so glob both then
    dedupe — keeps the helper agent-agnostic.
    """
    full = target / rules_dir
    if not full.is_dir():
        return []
    seen: set[Path] = set()
    out: list[Path] = []
    for p in sorted(full.rglob("*.md")) + sorted(full.rglob("*.instructions.md")):
        if p in seen:
            continue
        seen.add(p)
        out.append(p)
    return out


def _extract_globs(frontmatter: dict, key: str) -> list[str]:
    """Read the glob list/string from a frontmatter dict.

    `paths:` (claude-code) is a list of strings; `applyTo:` (copilot) is a
    single string (or, less commonly, a list).

    Copilot expresses several globs as one comma-separated string, so each
    value is split on commas. Without that, a multi-glob `applyTo` such as
    `**/services/**,**/models/**` is matched as one literal pattern, never
    resolves, and reports D001 against a repo that is perfectly fine.
    """
    value = frontmatter.get(key)
    if value is None:
        return []
    if isinstance(value, str):
        raw = [value]
    elif isinstance(value, list):
        raw = [v for v in value if isinstance(v, str)]
    else:
        return []
    return [part for item in raw for part in _split_glob_list(item)]


def _split_glob_list(value: str) -> list[str]:
    """Split a comma-separated glob string, ignoring commas inside `{...}`.

    Brace alternation is itself comma-separated — `**/*.{py,go,ts}` is one
    glob, not three — so a naive split would shred it into fragments that
    match nothing.
    """
    return [p.strip() for p in _split_top_level_commas(value) if p.strip()]


# Bound the fan-out from nested alternations so a pathological pattern
# cannot turn one glob into thousands of filesystem walks.
_MAX_BRACE_EXPANSIONS = 64


def _split_top_level_commas(value: str) -> list[str]:
    """Split on commas that sit outside any `{...}` group.

    Used for both the comma-separated `applyTo` string and the body of a
    brace group. In the second case it keeps a nested alternation whole:
    the body of `{a,{b,c}}` is `a` and `{b,c}`, not `a`, `{b` and `c}`.
    """
    parts: list[str] = []
    depth = 0
    current: list[str] = []
    for ch in value:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            parts.append("".join(current))
            current = []
            continue
        current.append(ch)
    parts.append("".join(current))
    return parts


def _expand_braces(pattern: str) -> list[str]:
    """Expand `{a,b}` alternation into concrete patterns.

    `pathlib` has no brace support, so `**/*.{py,go}` passed through
    verbatim matches nothing — the rule looks broken against a repo full of
    Python. Expanding to `**/*.py` and `**/*.go` and trying each restores
    the meaning the rule author intended.

    Handles nesting by expanding the leftmost group and recursing. Returns
    `[pattern]` unchanged when there is no alternation, when braces are
    unbalanced, or when expansion would exceed `_MAX_BRACE_EXPANSIONS`.
    """
    start = pattern.find("{")
    if start == -1:
        return [pattern]
    depth = 0
    for i in range(start, len(pattern)):
        if pattern[i] == "{":
            depth += 1
        elif pattern[i] == "}":
            depth -= 1
            if depth == 0:
                head, body, tail = pattern[:start], pattern[start + 1:i], pattern[i + 1:]
                alternatives = _split_top_level_commas(body)
                if len(alternatives) < 2:
                    # `{x}` is not alternation — leave it for the caller's glob.
                    break
                out: list[str] = []
                for alt in alternatives:
                    for expanded in _expand_braces(head + alt + tail):
                        out.append(expanded)
                        if len(out) > _MAX_BRACE_EXPANSIONS:
                            return [pattern]
                return out
    return [pattern]


def _glob_resolves_in(target: Path, glob_pattern: str) -> bool:
    """Does `glob_pattern` match at least one path under `target`?

    Patterns from rule files look like `**/adapters/**`, which Path.glob
    handles natively, or `**/*.{py,go}`, which it does not — brace
    alternation is expanded first. We accept matches on either files or
    directories.
    """
    # Normalize: rule globs use `**/x/**` to mean "x as a directory anywhere".
    # Path.glob requires that pattern syntax (also).
    for candidate in _expand_braces(glob_pattern):
        try:
            for _ in target.glob(candidate):
                return True
        except (ValueError, OSError):
            continue
    return False


# ---------------------------------------------------------------------------
# Checks (D001 onward)
# ---------------------------------------------------------------------------


@_register_check("D001")
def _check_rule_globs_resolve(target: Path, marker: dict) -> list[ValidationFinding]:
    """D001 — every glob in installed rule files must match ≥1 path in the repo.

    Agent-aware: claude-code uses `paths:` lists, copilot uses `applyTo:`
    strings, codex skips (no glob frontmatter; placement IS the rule scope).
    """
    agent = marker.get("agent", "claude-code")
    layout = AGENT_LAYOUTS.get(agent)
    if layout is None or layout.frontmatter_glob_key is None:
        return []
    rules_dir = Path(layout.rules_dir)
    key = layout.frontmatter_glob_key

    findings: list[ValidationFinding] = []
    for rule_file in _iter_rule_files(target, rules_dir):
        text = read_text_or_none(rule_file)
        if text is None:
            continue
        fm = _parse_frontmatter(text)
        if not isinstance(fm, dict):
            continue
        for glob_pattern in _extract_globs(fm, key):
            if _glob_resolves_in(target, glob_pattern):
                continue
            try:
                rel_file = rule_file.relative_to(target)
            except ValueError:
                rel_file = rule_file
            findings.append(ValidationFinding(
                id="D001",
                severity="error",
                category="rule-glob",
                file=str(rel_file).replace("\\", "/"),
                message=f"glob `{glob_pattern}` resolves to 0 files under {target}",
                suggested_action=(
                    f"edit {rel_file} to match a folder that exists in this repo, "
                    "or delete the rule if it doesn't apply"
                ),
            ))
    return findings


@_register_check("D003")
def _check_ci_mismatch(target: Path, marker: dict) -> list[ValidationFinding]:
    """D003 — marker.options.ci disagrees with the CI files actually in the repo.

    Per A7: severity is `warning`, not error. Legitimate repos may have a
    secondary CI alongside the primary (e.g. dependabot.yml in a repo that
    runs builds on Azure Pipelines).
    """
    from .detect import build_profile
    declared = marker.get("options", {}).get("ci")
    if not declared:
        return []
    profile = build_profile(target)
    detected_pair = {"github": "github-actions", "azure": "azure-pipelines"}
    declared_signal = detected_pair.get(declared)
    if declared_signal is None:
        return []
    # Find the other-platform signal present in the repo
    other_signals = [s for s in profile.detected_ci if s != declared_signal]
    if not other_signals:
        return []
    return [ValidationFinding(
        id="D003",
        severity="warning",
        category="ci-mismatch",
        file=None,
        message=(
            f"marker declares ci={declared!r} ({declared_signal}), but this repo "
            f"contains files for: {', '.join(other_signals)}"
        ),
        suggested_action=(
            f"if you intend to use {declared!r}, remove or relocate the "
            f"{other_signals[0]} files; otherwise re-run `govkit apply --ci <platform>` "
            f"with the correct platform"
        ),
    )]


@_register_check("D004")
def _check_ci_ambiguous(target: Path, marker: dict) -> list[ValidationFinding]:
    """D004 — both CI platforms have files present; govkit's gates can't be
    in two places. Symmetrically ambiguous (regardless of marker)."""
    from .detect import build_profile
    profile = build_profile(target)
    if "github-actions" in profile.detected_ci and "azure-pipelines" in profile.detected_ci:
        return [ValidationFinding(
            id="D004",
            severity="warning",
            category="ci-mismatch",
            file=None,
            message=(
                "both `.github/workflows/` and `azure-pipelines.yml` (or .azure/) "
                "exist — govkit's quality gates can't be in two CI systems"
            ),
            suggested_action=(
                "pick one platform and remove the other set, or use the secondary "
                "system for build-only and keep govkit gates on the declared platform"
            ),
        )]
    return []


@_register_check("D005")
def _check_stack_language_mismatch(target: Path, marker: dict) -> list[ValidationFinding]:
    """D005 — marker.stack.id implies a language; detected languages disagree.

    The expected language comes from the bundled overlay's
    skill_context.language (the overlay owns per-stack facts; a guard test
    keeps every bundled overlay declaring one).

    Silent when:
      - marker has no stack block (legacy)
      - stack.id doesn't resolve to a bundled overlay declaring a language
      - no language detected in repo (nothing to disagree with)
      - detected languages include the expected one
    """
    from .overlay import load_overlay

    stack = marker.get("stack")
    if not stack:
        return []
    stack_id = stack.get("id")
    overlay = load_overlay(stack_id) if stack_id else None
    expected_lang = (overlay.skill_context or {}).get("language") if overlay else None
    if not expected_lang:
        return []

    from .detect import build_profile
    profile = build_profile(target)
    if not profile.detected_languages:
        return []
    if expected_lang in profile.detected_languages:
        return []

    return [ValidationFinding(
        id="D005",
        severity="warning",
        category="stack-mismatch",
        file=None,
        message=(
            f"marker stack {stack_id!r} expects {expected_lang!r} but detected "
            f"{', '.join(profile.detected_languages)} in this repo"
        ),
        suggested_action=(
            f"if your repo is {profile.detected_languages[0]}, run "
            f"`govkit stack apply <id>` with the matching stack id "
            "(see `govkit stack list`); otherwise update the repo or accept "
            "the assumption via `govkit calibrate` when it ships"
        ),
    )]


def _scan_baseline_headers(target: Path) -> list[tuple[Path, str, str]]:
    """Find every govkit-managed .md file under target/docs/ and return
    (path, baseline_id, baseline_version) tuples parsed from each header.

    Files without an editable header are skipped — D006 only fires on docs
    that are still govkit-managed.
    """
    from .headers import parse_editable_header
    docs_root = target / "docs"
    if not docs_root.is_dir():
        return []
    out: list[tuple[Path, str, str]] = []
    for md in docs_root.rglob("*.md"):
        text = read_text_or_none(md)
        if text is None:
            continue
        fm = parse_editable_header(text)
        if not fm:
            continue
        baseline = fm.get("baseline", "")
        if "@" not in baseline:
            continue
        ident, _, version = baseline.partition("@")
        out.append((md, ident.strip(), version.strip()))
    return out


@_register_check("D006")
def _check_baseline_staleness(target: Path, marker: dict) -> list[ValidationFinding]:
    """D006 — an installed doc's `baseline: <id>@<version>` header lists a
    version older than the bundled overlay. User should refresh.
    """
    from .overlay import load_overlay

    findings: list[ValidationFinding] = []
    for path, ident, version in _scan_baseline_headers(target):
        # Only check stack-overlay-managed baselines (skip govkit@<ver>
        # baselines which track the govkit version, not an overlay version).
        if ident == "govkit":
            continue
        overlay = load_overlay(ident)
        if overlay is None:
            continue  # the overlay was renamed/removed; not D006's job
        if version == overlay.version:
            continue
        try:
            rel = path.relative_to(target)
        except ValueError:
            rel = path
        findings.append(ValidationFinding(
            id="D006",
            severity="warning",
            category="stack-mismatch",
            file=str(rel).replace("\\", "/"),
            message=(
                f"baseline header is {ident}@{version} but the bundled overlay is "
                f"{ident}@{overlay.version}"
            ),
            suggested_action=(
                f"run `govkit stack apply {ident} --target {target}` to refresh "
                "(edit-protected files will be preserved without --force)"
            ),
        ))
    return findings


# LLM-specific section keywords. Matching any of these in an installed
# architecture doc at level < 5 indicates leakage from L5 content.
_LLM_LEAKAGE_KEYWORDS = (
    "LiteLLM", "LangChain", "LangGraph",
    "DeepEval", "Promptfoo", "RAGAS",
    "NeMo Guardrails", "Guardrails AI",
    "OpenLLMetry", "Langfuse",
)


@_register_check("D007")
def _check_llm_leakage_in_non_l5(target: Path, marker: dict) -> list[ValidationFinding]:
    """D007 — L5-only LLM tooling (LiteLLM, DeepEval, NeMo Guardrails, etc.)
    is named in an installed architecture doc but the install is L<5.
    Indicates the wrong baseline shipped or leakage from L5 templates.
    """
    if marker.get("level") == "5" or "llm-evaluation" in marker.get("capabilities", ()):
        return []
    arch_dir = target / "docs" / "backend" / "architecture"
    if not arch_dir.is_dir():
        return []
    findings: list[ValidationFinding] = []
    for md in sorted(arch_dir.glob("*.md")):
        text = read_text_or_none(md)
        if text is None:
            continue
        hits = [kw for kw in _LLM_LEAKAGE_KEYWORDS if kw in text]
        if not hits:
            continue
        try:
            rel = md.relative_to(target)
        except ValueError:
            rel = md
        findings.append(
            ValidationFinding(
                id="D007",
                severity="warning",
                category="level-leakage",
                file=str(rel).replace("\\", "/"),
                message=(
                    f"Model guidance without llm-evaluation ({', '.join(hits)})"
                    if "capabilities" in marker
                    else f"L5-only keywords found in non-L5 install ({', '.join(hits)})"
                ),
                suggested_action=(
                    "Review the profile and remove unused model guidance or request llm-evaluation."
                    if "capabilities" in marker
                    else "either upgrade to L5 (`govkit apply --level 5`) or remove these "
                    "sections from the installed doc"
                ),
            )
        )
    return findings


def _dep_files_checked() -> str:
    """Human-readable list of the manifests the LLM scan reads.

    Derived from detect._DEP_FILE_PATTERNS rather than restated, so the
    message cannot claim to check files the scan does not — the drift that
    let this finding name four manifests while the repo shipped stacks
    using three others.
    """
    from .detect import _DEP_FILE_PATTERNS
    return " / ".join(_DEP_FILE_PATTERNS)


@_register_check("D008")
def _check_l5_without_llm_deps(target: Path, marker: dict) -> list[ValidationFinding]:
    """D008 — install is L5 (GenAI Operations) but no LLM SDK appears in
    repo dependencies. Likely a mis-configured level.
    """
    if marker.get("level") != "5" and "llm-evaluation" not in marker.get("capabilities", ()):
        return []
    from .detect import _LLM_MARKERS, build_profile
    profile = build_profile(target)
    if profile.detected_llm_signals:
        return []
    selection = "llm-evaluation is selected" if "capabilities" in marker else "level is 5 (GenAI Operations)"
    return [
        ValidationFinding(
            id="D008",
            severity="info",
            category="level-leakage",
            file=None,
            message=(
                f"{selection} but no LLM SDK detected in repo "
                f"(checked {_dep_files_checked()} for "
                f"{len(_LLM_MARKERS)} known SDK markers)"
            ),
            suggested_action=(
                "Confirm whether the project needs a model SDK or uses a shared model gateway."
                if "capabilities" in marker
                else "if this is not actually an LLM service, downgrade with "
                "`govkit apply --level 4`; otherwise add the LLM SDK dependency or "
                "ignore this finding (it is info-only)"
            ),
        )
    ]


_TESTING_FRAMEWORK_KEYWORDS = (
    "pytest", "pytest-bdd",
    "xunit", "nunit", "mstest", "specflow", "reqnroll", "moq", "nsubstitute",
    "junit", "junit5", "mockito", "cucumber",
    "vitest", "jest", "cucumber-js",
    "godog", "testify",
)

_DEP_MANIFESTS = (
    "pyproject.toml", "requirements.txt", "requirements-dev.txt",
    "package.json",
    "pom.xml", "build.gradle", "build.gradle.kts",
    "Directory.Packages.props",
)


def _collect_dep_text(target: Path) -> str:
    """Concatenate every dep-manifest text we find under target's root."""
    chunks: list[str] = []
    for name in _DEP_MANIFESTS:
        for path in list(target.glob(name)) + list(target.rglob(name)):
            if path.is_file():
                chunks.append((read_text_or_none(path) or "").lower())
    for csproj in target.rglob("*.csproj"):
        if csproj.is_file():
            chunks.append((read_text_or_none(csproj) or "").lower())
    return "\n".join(c for c in chunks if c)


@_register_check("D009")
def _check_testing_framework_mismatch(target: Path, marker: dict) -> list[ValidationFinding]:
    """D009 — TESTING.md names a framework that is not present in any
    dep manifest. Helpful for catching stack overlays that don't match
    what the repo actually depends on.

    Silent when:
      - TESTING.md is absent
      - no dep manifest exists at all (nothing to compare against)
      - all named frameworks are present in deps
    """
    testing_md = target / "docs" / "backend" / "architecture" / "TESTING.md"
    if not testing_md.is_file():
        return []
    testing_text = read_text_or_none(testing_md)
    if testing_text is None:
        return []
    testing_text = testing_text.lower()

    dep_text = _collect_dep_text(target)
    if not dep_text.strip():
        return []  # nothing to compare against

    findings: list[ValidationFinding] = []
    for fw in _TESTING_FRAMEWORK_KEYWORDS:
        if fw in testing_text and fw not in dep_text:
            findings.append(ValidationFinding(
                id="D009",
                severity="warning",
                category="testing",
                file="docs/backend/architecture/TESTING.md",
                message=(
                    f"TESTING.md names framework {fw!r} but no dep manifest "
                    "includes it"
                ),
                suggested_action=(
                    f"either add {fw} to your dep manifest, edit TESTING.md to "
                    "match what you actually use, or `govkit stack apply <id>` "
                    "with a stack that matches"
                ),
            ))
    return findings


@_register_check("D010")
def _check_stale_review_required_assumptions(target: Path, marker: dict) -> list[ValidationFinding]:
    """D010 — review_required: true assumptions are still in the marker
    after 30 days without a calibration entry. Reminds the team to run
    `govkit calibrate` (PR 5) — or to manually flip review_required after
    confirming the assumption is correct.
    """
    from datetime import datetime, timedelta, timezone

    applied_at = marker.get("applied_at")
    if not applied_at:
        return []
    try:
        applied_dt = datetime.fromisoformat(applied_at)
    except (ValueError, TypeError):
        return []
    now = datetime.now(timezone.utc)
    if now - applied_dt < timedelta(days=30):
        return []

    findings: list[ValidationFinding] = []
    for assumption in marker.get("assumptions") or []:
        if not assumption.get("review_required"):
            continue
        if assumption.get("calibrated_at"):
            continue
        findings.append(ValidationFinding(
            id="D010",
            severity="warning",
            category="assumption",
            file=None,
            message=(
                f"assumption {assumption.get('id')!r} = "
                f"{assumption.get('value')!r} still marked review_required "
                f"after 30+ days"
            ),
            suggested_action=(
                "run `govkit calibrate` (when it ships) to confirm the "
                "assumption, or set review_required=false directly if the "
                "default is correct for this repo"
            ),
        ))
    return findings


@_register_check("D011")
def _check_marker_references_missing_files(target: Path, marker: dict) -> list[ValidationFinding]:
    """D011 — assumption.files_affected lists a path that no longer exists.

    Indicates the user deleted a govkit-installed file without running
    calibrate or stack-apply, leaving the marker pointing at nothing.
    """
    findings: list[ValidationFinding] = []
    for assumption in marker.get("assumptions") or []:
        for rel_path in assumption.get("files_affected") or []:
            candidate = target / rel_path
            if not candidate.exists():
                findings.append(ValidationFinding(
                    id="D011",
                    severity="error",
                    category="manifest",
                    file=rel_path,
                    message=(
                        f"assumption {assumption.get('id')!r} references "
                        f"{rel_path!r} but that path does not exist in the repo"
                    ),
                    suggested_action=(
                        "either restore the file (`govkit apply` / "
                        "`govkit stack apply`) or remove the assumption from "
                        ".govkit/marker.json"
                    ),
                ))
    return findings


def _classify_extension_message(message: str) -> tuple[str, Severity]:
    """Route a validate_extension message string to (id, severity).

    `cli/extensions.py.validate_extension` returns flat strings; doctor
    translates them into ValidationFindings categorized as D014 (relates_to
    misses, soft) vs D013 (contract-path + structural errors, hard).
    """
    if "relates_to" in message:
        return "D014", "warning"
    return "D013", "error"


@_register_check("D015")
def _check_unexpanded_skill_tokens(target: Path, marker: dict) -> list[ValidationFinding]:
    """D015 — installed skill files must not carry unexpanded {{...}} tokens.

    Skill templating (cli/skill_templating.py) expands `{{docs_area}}` at
    install time and degrades by leaving the token in place when the marker
    type is missing/unknown. A leftover token means the skill cites a docs
    path no agent can follow — surface it rather than let it fail silently
    at skill runtime.
    """
    agent = marker.get("agent", "claude-code")
    layout = AGENT_LAYOUTS.get(agent)
    if layout is None or layout.skills_dir is None:
        return []
    skills_root = target / layout.skills_dir
    if not skills_root.is_dir():
        return []

    findings: list[ValidationFinding] = []
    for skill_file in sorted(skills_root.rglob("*.md")):
        text = read_text_or_none(skill_file)
        if text is None:
            continue
        tokens = sorted(set(re.findall(r"\{\{[a-z_.]+\}\}", text)))
        if not tokens:
            continue
        try:
            rel_file = skill_file.relative_to(target)
        except ValueError:
            rel_file = skill_file
        findings.append(ValidationFinding(
            id="D015",
            severity="warning",
            category="skill-token",
            file=str(rel_file).replace("\\", "/"),
            message=f"unexpanded skill token(s) {', '.join(tokens)} — the marker's "
                    "options.type could not be mapped to a docs area at install time",
            suggested_action=(
                "re-run `govkit apply` with a valid --type (or fix options.type in "
                ".govkit/marker.json and run `govkit upgrade --force`) so skill "
                "templating can resolve the token"
            ),
        ))
    return findings


@_register_check("D013")
def _check_extension_contracts(target: Path, marker: dict) -> list[ValidationFinding]:
    """D013/D014 — extension manifest issues. Delegates to
    cli/extensions.py's validate_extension() and routes each issue to the
    appropriate finding id by message content.

    Note: registered under D013 but emits both D013 and D014 findings.
    """
    from .extensions import discover_extensions, validate_extension

    findings: list[ValidationFinding] = []
    for ext in discover_extensions(target):
        issues = validate_extension(ext, target)
        for issue in issues:
            check_id, severity = _classify_extension_message(issue)
            findings.append(ValidationFinding(
                id=check_id,
                severity=severity,
                category="extension",
                file=f"extensions/{ext.id}/manifest.yaml",
                message=f"extension {ext.id!r}: {issue}",
                suggested_action=(
                    f"edit extensions/{ext.id}/manifest.yaml or the referenced "
                    "files; see plans/GOVERNANCE_ACCELERATOR_PLAN.md "
                    "(Extensions Compatibility) for the contract"
                ),
            ))
    return findings


@_register_check("D016")
def _check_nextjs_api_database_boundary(
    target: Path, marker: dict,
) -> list[ValidationFinding]:
    """D016 — ui-nextjs must not contain direct database-access artifacts."""
    if marker.get("options", {}).get("type") != "ui-nextjs":
        return []

    from .ui_boundary import scan_ui_boundary

    return [
        ValidationFinding(
            id="D016",
            severity="error",
            category="ui-api-boundary",
            file=violation.file,
            message=violation.detail,
            suggested_action=(
                "remove the database artifact and consume the capability through "
                "a typed backend API; this boundary cannot be waived by ADR"
            ),
        )
        for violation in scan_ui_boundary(target)
    ]


@_register_check("D017")
def _check_ui_framework_matches_type(
    target: Path, marker: dict,
) -> list[ValidationFinding]:
    """D017 — surface a declared UI type that conflicts with repo signals."""
    declared = marker.get("options", {}).get("type")
    expected = {
        "ui-nextjs": "nextjs",
        "ui-react": "react-vite",
        "ui-angular": "angular",
    }.get(declared)
    if expected is None:
        return []

    from .detect import build_profile

    detected = set(build_profile(target).detected_frameworks)
    ui_signals = detected & {"nextjs", "react-vite", "angular"}
    if not ui_signals or expected in ui_signals:
        return []
    return [ValidationFinding(
        id="D017",
        severity="warning",
        category="ui-framework-mismatch",
        file="package.json",
        message=(
            f"marker declares type={declared!r}, but repository signals indicate "
            f"{', '.join(sorted(ui_signals))}"
        ),
        suggested_action=(
            f"confirm the intended standalone UI type and re-run `govkit apply "
            f"--type {declared}` only if it matches this application"
        ),
    )]


@_register_check("D018")
def _check_stale_path_scoped_rules(
    target: Path, marker: dict,
) -> list[ValidationFinding]:
    """D018 — a path-scoped rule sits where govkit no longer writes one.

    govkit re-roots codex's layer rules onto the code they govern: onto the
    detected source root (`src/api/AGENTS.md`), or once per service in a
    multi-service repo (`src/orders/api/AGENTS.md`). An install made before
    either change has them at the repo root, and the old copies stay —
    govkit does not delete files in the user's tree.

    They govern nothing there. Codex resolves AGENTS.md upward from the file
    being edited, so `src/api/main.py` reaches `src/api/`, `src/` and the
    repo root, never the root-level `api/` folder. The harm is a stale copy
    that drifts from the live one, not conflicting instructions.

    The question is **"does govkit still write here?"**, answered by asking
    `resolve_path_scoped_dests` — the same function that decides placement —
    rather than by testing for any one layout. Scoping this to the
    multi-service case is what left #83 open after the check first shipped:
    the single-source-root relocation is the same defect and went unreported.

    Reported, never removed. Two reasons, in order of importance: the file
    may be one the team authored, with govkit's block appended below their
    content; and even when it is govkit's own, a stale copy here is inert
    rather than contradictory. `reconcile_legacy_instruction_files` deletes
    because leaving its file makes the agent load governance *twice* — a
    different hazard with a different remedy.

    Silent for claude-code and copilot: their rules are globs matching at
    any depth, so they declare no path-scoped entries at all.
    """
    agent = marker.get("agent")
    if not agent:
        return []
    try:
        from .install_common import resolve_path_scoped_dests
        from .manifest import load_manifest, resolve_variant_files

        if "installed_paths" in marker:
            live_dests = {
                path
                for path in marker["installed_paths"]
                if path.endswith("/AGENTS.md") and not path.startswith(".govkit/")
            }
            files = [
                {"path_scoped": True, "dest": "/".join(path.split("/")[-2:])}
                for path in sorted(live_dests)
            ]
        else:
            manifest = load_manifest(agent)
            options = {**(marker.get("options") or {}), "level": marker.get("level", "3")}
            files, _shared, _governed = resolve_variant_files(manifest, options)
            live_dests = {
                entry["dest"]
                for entry in resolve_path_scoped_dests(files, target)
                if entry.get("path_scoped") and entry.get("dest")
            }
    except (OSError, ValueError, KeyError, SystemExit):
        # Doctor never fails the run over an unreadable manifest; other
        # checks (D010) already speak to a broken install.
        return []

    findings: list[ValidationFinding] = []
    for entry in files:
        if not entry.get("path_scoped"):
            continue
        dest = entry.get("dest")
        # `dest` is the manifest's root-relative destination. When it is
        # still among the live ones, this layout does not relocate the rule
        # and the file at the root is the current copy, not a leftover.
        if not dest or dest in live_dests:
            continue
        live = _live_locations_for(dest, live_dests)
        if not live:
            continue
        stale = target / dest
        body = read_text_or_none(stale)
        # No govkit block means govkit never wrote here — it is simply the
        # team's file, and none of govkit's business.
        if body is None or GOVKIT_BLOCK_BEGIN not in body:
            continue
        live_list = ", ".join(live)
        team_authored = body.strip() != _govkit_block_only(body).strip()
        if team_authored:
            action = (
                f"leave the file as it is — govkit did not author it. The govkit "
                f"block inside it is no longer refreshed; the live copy of this "
                f"rule is at {live_list}. Delete just the block between the "
                f"BEGIN/END GOVKIT GOVERNANCE markers if you no longer want it."
            )
        else:
            action = (
                f"safe to delete {dest} — it holds only govkit's block, and the "
                f"live copy of this rule is at {live_list}"
            )
        findings.append(ValidationFinding(
            id="D018",
            severity="warning",
            category="stale-path-scoped-rule",
            file=dest,
            message=(
                f"{dest} is a superseded rule location — govkit now installs this "
                f"rule at {live_list}. {agent} resolves AGENTS.md upward from the "
                f"file being edited, so the copy at {dest} governs none of that code"
            ),
            suggested_action=action,
        ))
    return findings


def _govkit_block_only(body: str) -> str:
    """The govkit-delimited block of `body`, or `""` when there is none.

    Used to tell govkit's own orphan from a file the team wrote and govkit
    appended to: if the block is the whole file, nobody else contributed.
    """
    begin = body.find(GOVKIT_BLOCK_BEGIN)
    end = body.find(GOVKIT_BLOCK_END)
    if begin == -1 or end == -1 or end < begin:
        return ""
    return body[begin:end + len(GOVKIT_BLOCK_END)]


def _live_locations_for(dest: str, live_dests: set[str]) -> list[str]:
    """Where govkit now installs the rule the manifest declares at `dest`.

    Matched by suffix rather than recomputed, so the answer comes from the
    same `resolve_path_scoped_dests` call that produced `live_dests` and
    cannot drift from it. One entry for a single source root, one per
    service in a multi-service repo.
    """
    suffix = "/" + dest
    return sorted(d for d in live_dests if d.endswith(suffix))


@_register_check("D019")
def _check_skipped_service_packages(
    target: Path, marker: dict,
) -> list[ValidationFinding]:
    """D019 — a package govkit almost recognised as a service, and did not.

    `architecture.services` in skill_context lists the packages holding a
    full set of architecture layers. Anything short of that is omitted,
    correctly — govkit can say nothing useful about `src/legacy/` — but the
    omission is silent, and since #118 the planning skills offer only the
    names govkit found. A team reading `services: [orders, billing]` has no
    way to tell whether that is the whole repo.

    Only *near misses* are reported: a package overlapping one architecture
    fingerprint by a single folder, which is where govkit looked and almost
    named it. Reporting every unlisted directory would fire on `src/utils/`,
    `src/config/` and every shared package in every repo — noise, and noise
    trains people to ignore the check.

    Informational. Nothing is broken; the repo is simply not fully
    described, and the fix may well be "nothing".
    """
    try:
        from .detect import detect_near_miss_packages

        near_misses = detect_near_miss_packages(target)
    except OSError:
        return []

    findings: list[ValidationFinding] = []
    for root, matched in near_misses:
        seen = ", ".join(f"{name}/" for name in matched)
        findings.append(ValidationFinding(
            id="D019",
            severity="info",
            category="unlisted-service-package",
            file=root,
            message=(
                f"{root} holds {seen} but too few architecture layers for govkit "
                f"to recognise it as a service, so it is absent from "
                f"architecture.services in .govkit/skill_context.yaml"
            ),
            suggested_action=(
                f"no action needed if {root} is not a service. If it is one, give "
                f"it the layer folders this project's architecture uses (see "
                f"architecture.layers in .govkit/skill_context.yaml), or add it to "
                f"architecture.services by hand — govkit preserves that edit"
            ),
        ))
    return findings


# First table cell that names a file: `checkout-mockup.png`, login-flow.html.
# Header cells ("File"), separators ("---"), and the "None yet" placeholder
# carry no dot-extension and never match.
_DESIGN_REFERENCE_FILENAME = re.compile(r"^[\w][\w.\- ]*\.[A-Za-z0-9]+$")


def _design_reference_table_files(design_text: str) -> list[str]:
    """Filenames documented in design.md's reference table rows.

    Reads the first cell of every markdown table row, backticks stripped.
    Both UI starters shape the table with the filename first; cells that
    don't look like a filename are ignored rather than parsed strictly, so
    a hand-edited table keeps working.
    """
    names: list[str] = []
    for line in design_text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if not cells:
            continue
        first = cells[0].strip("`").strip()
        if _DESIGN_REFERENCE_FILENAME.match(first):
            names.append(first)
    return names


@_register_check("D020")
def _check_design_reference_drift(
    target: Path, marker: dict,
) -> list[ValidationFinding]:
    """D020 — design/references/ files and design.md's table drift apart.

    The reference contract (feature design.md) says every retained file
    under design/references/ gets a table row declaring what to learn from
    it and its authority. Nothing enforced that: a mockup dropped into the
    folder stays undocumented, and a documented file can be deleted leaving
    a dangling row. Both directions are warnings — design.md is advisory to
    `govkit validate` (a contract its tests pin), so doctor surfaces the
    drift without failing anyone's CI.
    """
    features_dir = target / "features"
    if not features_dir.is_dir():
        return []
    try:
        feature_dirs = sorted(d for d in features_dir.iterdir() if d.is_dir())
    except OSError:
        return []

    findings: list[ValidationFinding] = []
    for feature in feature_dirs:
        text = read_text_or_none(feature / "design.md")
        if text is None:
            continue
        rel = f"features/{feature.name}"
        refs_dir = feature / "design" / "references"
        on_disk: list[str] = []
        if refs_dir.is_dir():
            try:
                on_disk = sorted(
                    p.name for p in refs_dir.iterdir()
                    if p.is_file() and p.name != "README.md"
                )
            except OSError:
                on_disk = []

        for name in on_disk:
            if name not in text:
                findings.append(ValidationFinding(
                    id="D020",
                    severity="warning",
                    category="design-reference-unlisted",
                    file=f"{rel}/design/references/{name}",
                    message=(
                        f"{rel}/design/references/{name} is not documented "
                        f"in {rel}/design.md"
                    ),
                    suggested_action=(
                        f"add a row for {name} to the reference table in "
                        f"{rel}/design.md (what to learn from it, what not "
                        "to copy, authority) or delete the file"
                    ),
                ))

        for name in _design_reference_table_files(text):
            if not (refs_dir / name).is_file():
                findings.append(ValidationFinding(
                    id="D020",
                    severity="warning",
                    category="design-reference-missing",
                    file=f"{rel}/design.md",
                    message=(
                        f"{rel}/design.md documents {name} but "
                        f"{rel}/design/references/{name} does not exist"
                    ),
                    suggested_action=(
                        f"restore {name} under {rel}/design/references/ or "
                        "remove its table row from design.md"
                    ),
                ))
    return findings


@_register_check("D021")
def _check_authority_copy_agrees(target: Path, marker: dict) -> list[ValidationFinding]:
    """D021 — skill_context.yaml must agree with the verified profile or marker.

    The accepted settings are the single source of the opt-in. The
    commands, the merge gate and agent guidance read it. skill_context.yaml
    holds a copy written at install time. A project that opts in by editing
    the marker has a stale copy until the next upgrade, and an opt-in written
    only in the copy turns nothing on. Either way the two files disagree.

    The copy's content is never printed: it is a committed file anyone can
    edit. The message names only the two known values.
    """
    import yaml

    from .skill_context import authority_source

    path = target / MARKER_DIRNAME / "skill_context.yaml"
    text = None if path.is_symlink() else read_text_or_none(path)
    try:
        context = yaml.safe_load(text) if text is not None else None
    except (yaml.YAMLError, ValueError):
        context = None
    if not isinstance(context, dict) or "authority" not in context:
        if "capabilities" not in marker:
            return []  # The earliest legacy contexts had no authority copy.
        context = {"authority": None}

    recorded = authority_source(marker)
    block = context["authority"]
    copied = block.get("source") if isinstance(block, dict) else None
    if copied == recorded:
        return []
    if "capabilities" in marker:
        return [
            ValidationFinding(
                id="D021",
                severity="warning",
                category="authority",
                file=".govkit/skill_context.yaml",
                message=f"The authority copy is missing or disagrees with .govkit/profile.yaml ({recorded}).",
                suggested_action="Run govkit calibrate --non-interactive to refresh skill context.",
            )
        ]
    shown = f"`{copied}`" if copied in ("none", "pdg") else "not `none` or `pdg`"
    return [ValidationFinding(
        id="D021",
        severity="warning",
        category="authority",
        file=f"{MARKER_DIRNAME}/skill_context.yaml",
        message=(
            f"`authority.source` in this file is {shown}, and "
            f"{MARKER_DIRNAME}/{MARKER_FILENAME} records `{recorded}`. The marker "
            "decides: govkit commands and agent guidance read it. This file "
            "holds a copy"
        ),
        suggested_action=(
            "the next `govkit upgrade` to a newer version rewrites the copy. "
            "`govkit upgrade --force` rewrites it now, and also replaces edited "
            "governed documents. To change the opt-in, edit `authority` in "
            f"{MARKER_DIRNAME}/{MARKER_FILENAME}, not this file"
        ),
    )]


# D002 (rule body mentions an absent folder name) is intentionally deferred.
# The body of most rule files contains explanatory text that references
# architecture concepts ("adapters implement outbound port contracts...")
# whether or not the team's repo uses that exact folder name. A naive scan
# produces near-constant warnings; a precise version would need to correlate
# with D001's resolved globs. Revisit once real user feedback indicates a
# false-positive rate worth tuning.


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------


_DISCOVERY_SKIP_DIRS = frozenset({
    ".git", "node_modules", ".venv", "venv", "__pycache__",
    "dist", "build", "target", "bin", "obj",
})


def discover_install_targets(cwd: Path) -> list[Path]:
    """Every govkit install at or under `cwd`, nearest first (A9).

    A governed root does **not** hide governed subprojects. This used to
    return `[cwd]` and stop as soon as the root had a marker, justified as
    stopping `apps/` subdirs of a single install being double-counted — but
    a subdirectory holding its own marker is by definition a separate
    install, with its own agent, level, type and stack. `run_doctor` is
    per-target and reads each marker independently, so there was nothing to
    double-count; the rule only skipped real installs silently.

    That shape is one govkit actively encourages: `marker.json` holds a
    single `type` and UI types reject `--stack`, so a backend+frontend
    monorepo must be a governed root plus a governed `apps/web`.

    Pass `--target` to scope to one install.

    Uses os.walk with in-place `dirnames[:]` pruning so vendored trees are
    never entered. Every run now scans, where before a governed root
    short-circuited it, so the cost has to stay off the large repos that
    can least afford it.
    """
    targets: list[Path] = []
    try:
        for dirpath, dirnames, filenames in os.walk(cwd):
            dirnames[:] = [d for d in dirnames if d not in _DISCOVERY_SKIP_DIRS]
            # `.govkit` is normally a directory; tolerate a file for the
            # marker-as-file shape read_govkit_marker also accepts.
            if MARKER_DIRNAME in filenames or RECOVERY in filenames:
                targets.append(Path(dirpath))
                if MARKER_DIRNAME in dirnames:
                    dirnames.remove(MARKER_DIRNAME)
            elif MARKER_DIRNAME in dirnames:
                dirnames.remove(MARKER_DIRNAME)
                root = Path(dirpath) / MARKER_DIRNAME
                # Cleanup history, standalone setup and team records do not
                # activate governance. Still surface broken active records.
                if has_profile_state(Path(dirpath)) or any(
                    (root / name).exists() or (root / name).is_symlink()
                    for name in (MARKER_FILENAME, "migration.json", "migration-source.json")
                ):
                    targets.append(Path(dirpath))
    except OSError:
        return sorted(set(targets))
    return sorted(set(targets))


# ---------------------------------------------------------------------------
# Core run loop
# ---------------------------------------------------------------------------


@_register_check(development_token.CHECK)
def _check_development_token_records(
    target: Path, marker: dict,
) -> list[ValidationFinding]:
    """D022 — a Development Token record does not match the schema GovKit ships.

    A skill outside this repository writes `.govkit/tokens/<feature-key>.json`.
    Doctor reads each record and reports one it cannot read or that does not
    match. It is a warning: GovKit does not issue or gate on a token, and a
    record that matches is not an approval.
    """
    return [
        ValidationFinding(
            id=development_token.CHECK,
            severity="warning",
            category=problem.category,
            file=problem.file,
            message=problem.message,
            suggested_action=(
                "Move records that are no longer needed out of the directory, so that every "
                "record is read. See docs/DEVELOPMENT_TOKEN.md."
                if problem.category == development_token.NOT_CHECKED
                else "Write the record again with the skill that issues Development Tokens. "
                "See docs/DEVELOPMENT_TOKEN.md for the fields."
            ),
        )
        for problem in development_token.inspect(target)
    ]


@_register_check("D023")
def _check_profile_calibration(target: Path, marker: dict) -> list[ValidationFinding]:
    if "capabilities" not in marker:
        return []
    from .calibrate import stale_decisions

    try:
        stale = stale_decisions(target, marker["stack"])
        if not stale:
            return []
        message = "Review stale or unresolved calibration decisions: " + ", ".join(stale)
    except (OSError, ValueError):
        message = "Cannot read calibration decisions. Restore the record before calibrating."
    return [
        ValidationFinding(
            id="D023",
            severity="warning",
            category="calibration",
            file=".govkit/calibration.json",
            message=message,
            suggested_action="Review the current stack and run govkit calibrate.",
        )
    ]


def run_doctor(target: Path) -> list[ValidationFinding]:
    """Run every registered check against `target` and aggregate findings.

    Returns a list of ValidationFinding. Empty if everything is clean.
    Always includes at minimum a marker-missing error if .govkit isn't
    present, so callers know the install can't be validated.
    """
    try:
        settings = project_settings(target, legacy_command=True)
    except SettingsError as exc:
        return [
            ValidationFinding(
                id="D000",
                severity="error",
                category="manifest",
                message=str(exc),
                suggested_action="Reconcile project settings.",
                file=".govkit",
            )
        ]
    return inspect_doctor(target, settings.diagnostics())


def inspect_doctor(target: Path, marker: dict | None) -> list[ValidationFinding]:
    """Inspect explicit marker input without legacy marker migration or warnings."""
    findings: list[ValidationFinding] = []
    if marker is None:
        findings.append(ValidationFinding(
            id="D000",
            severity="error",
            category="manifest",
            message="No .govkit/marker.json found at target — nothing to validate.",
            suggested_action="Run `govkit apply` to install governance before running doctor.",
            file=None,
        ))
        return findings

    for check_id, fn in _CHECKS:
        try:
            results = fn(target, marker) or []
        except Exception as e:  # noqa: BLE001
            # A failing check should not break the whole run — report it.
            findings.append(ValidationFinding(
                id=check_id,
                severity="warning",
                category="internal",
                message=f"check {check_id} raised: {e!r}",
                suggested_action="File a govkit issue with the marker contents.",
            ))
            continue
        findings.extend(results)

    return findings


# ---------------------------------------------------------------------------
# Output formatting
# ---------------------------------------------------------------------------


_SEVERITY_RANK = {"error": 0, "warning": 1, "info": 2}


def _authority_line(target: Path) -> str:
    """Which authority mode this project is in, as context rather than a finding.

    The dangerous state is not "no PDG" — that is the default and most
    projects using GovKit are in it. It is a project whose owners believe it
    verifies and which silently does not, because `verify-authority` then
    reports *not applicable* and exits zero while looking like a pass.
    Nothing surfaced the mode, so nothing would have told them.

    Not a warning: reporting the common, correct state as a finding trains
    people to skim past the line that matters.
    """
    try:
        source = project_settings(target).facts.authority["source"]
    except SettingsError:
        return "  authority: unknown — cannot verify the project settings"
    if source == "pdg":
        return (
            "  authority: pdg — `govkit verify-authority --enforce` checks this "
            "project against the PDG"
        )
    return (
        "  authority: none — this project does not verify against a PDG. "
        "`govkit validate-contract` still checks the spec against its approved "
        "revision."
    )


def _print_findings(target: Path, findings: list[ValidationFinding]) -> None:
    """Print a grouped, color-free summary to stdout. Designed for CI logs."""
    by_sev: dict[Severity, list[ValidationFinding]] = {"error": [], "warning": [], "info": []}
    for f in findings:
        by_sev[f.severity].append(f)

    print(_authority_line(target))

    if not findings:
        print(f"  doctor: clean — no findings for {target}")
        return

    for sev in ("error", "warning", "info"):
        bucket = by_sev[sev]  # type: ignore[index]
        if not bucket:
            continue
        print(f"\n  {sev.upper()}S ({len(bucket)}):")
        for f in bucket:
            file_part = f"  {f.file}" if f.file else ""
            print(f"    {f.id}{file_part}")
            print(f"          {f.message}")
            print(f"          fix: {f.suggested_action}")


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------


def cmd_doctor(args: argparse.Namespace) -> None:
    """`govkit doctor` — validate governance fit. Exit 1 on errors."""
    target_arg = getattr(args, "target", None)
    if target_arg:
        targets = [Path(target_arg).resolve()]
    else:
        targets = discover_install_targets(Path.cwd())
        if not targets:
            print(
                "Error: no .govkit marker found under the current directory. "
                "Run `govkit apply` first, or pass `--target <path>` to scope "
                "to a specific install.",
                file=sys.stderr,
            )
            sys.exit(1)

    overall_exit = 0
    multi = len(targets) > 1
    for target in targets:
        if multi:
            try:
                rel = target.relative_to(Path.cwd())
            except ValueError:
                rel = target
            print(f"\n=== {rel} ===")
        source = (
            "profile.yaml"
            if (target / MARKER_DIRNAME / "profile.yaml").is_file()
            else MARKER_FILENAME
        )
        print(f"  reading {target / MARKER_DIRNAME / source}")
        findings = run_doctor(target)
        _print_findings(target, findings)
        if any(f.severity == "error" for f in findings):
            overall_exit = 1

    if overall_exit == 0:
        # Friendly closer — the pristine-install test asserts on one of these phrases.
        print("\n  doctor: ok — no errors.")
    else:
        print("\n  doctor: errors present (see above).")

    sys.exit(overall_exit)


def register(subparsers) -> None:
    """Register the `doctor` subcommand and its arguments."""
    p = subparsers.add_parser(
        "doctor",
        help="Read-only governance fit validator. Run in CI to surface "
             "mismatches between installed governance and the actual repo.",
    )
    p.add_argument(
        "--target", default=None,
        help="Path to the install root (defaults to scanning cwd for .govkit/ "
             "markers; finds nested installs in monorepos)",
    )
    p.set_defaults(func=cmd_doctor)
