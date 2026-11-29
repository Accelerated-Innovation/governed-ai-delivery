# The pass and its prompt

## What a pass reads

| Command | What it answers | What it writes |
|---|---|---|
| `govkit maintain assess --target .` | Four dimensions, each with a state: `releases`, `resources`, `repository-fit` and `ci`. Below them, one recommendation for each finding | Nothing |
| `govkit evidence --target . --feature <name>` | One outcome for the feature: `PASS`, `FAIL`, `INCONCLUSIVE` or `ERROR` | Nothing |

Both commands read only. Neither runs a test, fetches anything or accepts a policy.

The evidence command exits with 1 when the outcome is not `PASS`. That is an answer, not a command that could not run.

The first line of the assess answer begins with `Maintenance assessment (read-only):`, followed by the repository's name. A run with no such line could not finish.

A dimension's state is one of `pass`, `fail`, `warn`, `unknown`, `skipped`, `not-applicable` or `waived`. Only `pass` and `not-applicable` are nothing to report.

## What an answer does not mean

- A dimension that printed `pass` describes only what it measured. It is not a conformance pass.
- A feature that printed `PASS` passed on recorded result files. A record can be rewritten without running the tests again; the run that counts is CI on a clean checkout.
- A feature that printed `INCONCLUSIVE` often has results that are no longer current. Say so as printed. Do not run the tests to clear it.
- `unknown` means GovKit could not tell. Report it. Do not guess the answer.

## The inputs

| Input | Where a proposal may come from |
|---|---|
| Features | Every feature directory under `features/`, or the ones the person names. A directory whose name starts with `starter_` or with a dot is not a feature: the evidence command refuses it. A project with no feature directory has none, and the pass reads the assessment only |
| Approved release metadata | Only a path the project's instructions name, or one the person states. Without it the `releases` dimension is `unknown` |
| Discovery baseline | Only a path the person states. Never propose one |
| CI check results | Only a path the person states |

Show the proposals together, each with its source, and ask the person to confirm or correct each one.

## The prompt

Fill in the confirmed values. Keep every line above the list.

```
Follow the govkit-loop-engineering-maintenance skill and run one maintenance pass.
Read and report only: change no file, make no commit and push nothing.
End with one line that starts `Maintenance pass finished:`. Do not start another pass.

What the person starting the pass states:
- Assess command: govkit maintain assess --target .
- Evidence command: govkit evidence --target . --feature <name>
- Features: <names, or every feature directory under features/, or none>
```

Add `--metadata <path>`, `--baseline <path>` or `--ci-report <path>` to the assess command for each path the person confirmed, and no other option.

## The finish lines

| Line | When |
|---|---|
| `Maintenance pass finished: nothing to report` | Every dimension printed `pass` or `not-applicable`, no recommendation was printed, and every feature printed `PASS` |
| `Maintenance pass finished: findings for a person` | Every command ran, and anything else was printed |
| `Maintenance pass finished: could not finish` | A command could not run, or printed no answer |

What starts the pass can read a line. It cannot check your reasoning. It can check that the line is there.

## Who owns the trigger

The person creates the trigger, limits it and removes it, with their agent's own commands. A pass runs once and ends. It never asks to be run again.

A pass is not a loop that fixes. When a feature needs work, the person starts the feature loop.

## What the prompt is not

It is a draft the person gives to a trigger. It is not a plan the project accepted. A pass that ends with nothing to report is not review, approval or a gate.
