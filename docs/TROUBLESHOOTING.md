# Troubleshooting

For profile and pack issues, see [guided setup troubleshooting](GUIDED_SETUP.md#troubleshooting), [profile ownership](DECLARATIVE_PROFILES.md) and [pack verification](CAPABILITY_PACKS.md#portable-resources-and-ownership).

## Removal and reinstallation

- **Unknown command** — Check `govkit unapply --help` in the active environment. The original 0.27.0 release predates [repository removal](UNAPPLY.md).
- **Blocked preview** — Keep the lock and receipts. Review the reported [managed files and CI dependencies](UNAPPLY.md#resolve-a-blocked-preview).
- **Retained templates** — [Clean up or forget the remaining copies](UNAPPLY.md#clean-up-later) before reinstalling.
- **Recovery marker** — Preserve the temporary journal and [reconcile the interruption](UNAPPLY.md#recover-an-interrupted-removal) before further writes.

## Windows installation paths

Use a short virtualenv path, such as `C:\venvs\govkit`, especially on machines
where Windows long paths are disabled. From 0.22.0, the wheel layout reserves room
for a **124-character absolute virtualenv path**: its longest bundled member is
116 characters, plus `\Lib\site-packages\` (19), leaving the terminating NUL
within the legacy 260-character limit. This is a GovKit payload budget, not a
guarantee for arbitrary dependencies or deeply nested consumer projects.

For deeper environments, shorten the path or have your administrator enable
[Windows long-path support](https://docs.python.org/3/using/windows.html#removing-the-max-path-limitation)
before installation. If an earlier install failed partway through with a path
error, retry in a fresh, shorter virtualenv. Wheels before 0.22.0 use the longer
layout; see [#129](https://github.com/Accelerated-Innovation/governed-ai-delivery/issues/129).

## Legacy installations

The remaining checks concern [level-based installations](LEGACY_INSTALLATION.md).

## Interpreting Validation Failures

When `govkit validate --target .` reports failures, here's what they mean and how to fix them:

| Failure | Meaning | Fix |
|---|---|---|
| `acceptance.feature not found` | Feature folder is missing its Gherkin spec | Copy from starter and write scenarios |
| `no Feature: keyword` or `no Scenario: keyword` | Gherkin file exists but is malformed | Add `Feature:` header and at least one `Scenario:` with Given/When/Then |
| `nfrs.md contains TBD entries` | NFR categories have placeholder values | Replace every TBD with a concrete, measurable requirement |
| `eval_criteria.yaml missing or invalid` | Eval config doesn't match the JSON Schema | Check `governance/*/schemas/eval_criteria.schema.json` for required fields |
| `plan.md missing evaluation_prediction` | Plan exists but has no prediction block | Add the `evaluation_prediction` YAML block (see worked examples) |
| `predicted FIRST average below 4.0` | Predicted test quality is below threshold | Revise the plan — improve test strategy or split complex increments |
| `predicted Virtue average below 4.0` | Predicted code quality is below threshold | Revise the plan — simplify design, reduce complexity, improve separation |
| `NFR tag coverage incomplete` | Some NFR categories lack corresponding Gherkin tags | Add `@nfr-<category>` tags to relevant scenarios in acceptance.feature |

### Checking one feature, and separating new failures from old ones

In a repository where older features fail checks that were added later,
`govkit validate --target .` exits non-zero on every run. Two options make the
exit status usable for the feature you are working on:

```bash
govkit validate --target . --feature my_feature                # only this feature
govkit validate --target . --print-known-failures > ../kf.json  # review, then save
govkit validate --target . --known-failures ../kf.json          # only new failures fail
```

A failure listed in the record is reported as `KNOWN`. One that is not listed
fails the run. A listed failure that now passes is reported as `RESOLVED`, and
fails the run with `--strict`. GovKit never writes or accepts the record. See
[feature-scoped validate and known failures](KNOWN_FAILURES.md).

For governance that has drifted out of sync with your repo (rule globs matching nothing, CI/stack mismatches, stale baselines), run `govkit doctor` — it covers a different surface than `validate`.

---

## Troubleshooting & FAQ

**Q: `govkit: command not found` after installation**
A: Ensure your Python scripts directory is on your PATH. Try `python -m cli.govkit` as a fallback, or reinstall with `pip install --user govkit`.

**Q: `govkit apply` fails with "no agent found"**
A: Check that you're using a valid agent name (`claude-code`, `copilot`, or `codex`). Run `govkit list` to see available agents.

**Q: The agent ignores my architecture rules**
A: Verify the rules files were copied to the correct location (`.claude/rules/govkit/`, `.github/instructions/govkit/`, or the nested `AGENTS.md` managed blocks for Codex). Run `govkit doctor` — its D001 check flags any rule whose path globs resolve to zero files in your repo, which is the most common cause. (D001 scans the rules directory recursively, so it validates govkit's `govkit/` rules and any of your own.) Claude Code loads rules based on the file path you're editing; Codex walks the directory tree from repo root down to the current working directory and concatenates each `AGENTS.md` it finds.

**Q: How do I update to a newer version of govkit?**
A: Run `pip install --upgrade govkit`, then `govkit upgrade --target .` to refresh govkit-owned files without touching your customized contracts. See [Keeping contracts up to date](LEGACY_INSTALLATION.md#keeping-contracts-up-to-date).

**Q: Can I use govkit on an existing project with existing code?**
A: Yes. `govkit apply` copies governance artifacts into your project without modifying existing code. Then run `govkit calibrate` to align `ARCH_CONTRACT.md` and the other contracts with your existing architecture rather than the defaults.

**Q: What if my architecture doesn't match the Hexagonal defaults?**
A: Customize the architecture docs after install (calibrate's "Architecture boundaries" step walks you through it). The agent follows whatever `BOUNDARIES.md` / `ARCH_CONTRACT.md` say — if your project uses clean or layered architecture, document it there. Consider creating an ADR explaining the architectural choice.

**Q: Can I use multiple agents in the same project?**
A: Yes. Run `govkit apply` once for each agent. They install to different paths (`.claude/`, `.github/`, and `AGENTS.md` + `.agents/` for Codex) and share the same `docs/`, `governance/`, and `features/` artifacts. All agents read the same architecture contracts.

**Q: How do I add a new NFR category?**
A: Add the category as a `## Heading` in your feature's `nfrs.md`, add corresponding `@nfr-<category>` tags to acceptance scenarios, and update `cli/validate.py`'s `category_to_tag` mapping if you want automated tag coverage validation.

**Q: The CI pipeline fails because SonarQube/Snyk isn't configured**
A: These tools are optional. If your team doesn't use them, remove or comment out those jobs from the CI pipeline files. See `ci/README.md` for details on required secrets.

**Q: What does "thresholds_met: false" mean in my plan?**
A: Your predicted FIRST or Virtue average is below 4.0, or a predicted accessibility violation count is above zero. Revise the plan — simplify the design, improve test strategy, or split large increments before proceeding.
