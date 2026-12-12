# The run record

A run record is a small JSON file you write about your own run. It says which loop ran, what GovKit answered in each round and why you stopped. A person reads it afterwards.

Write a record only when the person gave you a path for it. With no path, write none.

## Where it goes

The path must be outside the working tree. A new file inside the tree changes the tree, and results recorded before it stop counting. If the path the person gave is inside the working tree, do not write it. Say so, and run the loop without a record.

Do not choose a path yourself.

## When you write it

Write it first before round 1, with no rounds, `stopped` as `false` and `stop` as `null`. That write starts this run's record: it replaces a record of an earlier run at the same path, so a run that is cut off in its first round does not leave the earlier run's record behind.

If a file is already at the path and it is not a run record, do not write. Say so, and run the loop without a record.

Write the whole file again at the end of every round, and once more when you stop. A run that is cut off then leaves a record of the rounds it finished.

- While the loop is running, `stopped` is `false` and `stop` is `null`.
- When you stop, `stopped` is `true` and `stop` names the rule that applied.

## What it holds

Codes and counts only. Do not add a field. A record holds no message, no path, no command and no text of your own. A person who wants your reasons reads your report.

| Field | What you write |
|---|---|
| `schema_version` | `1` |
| `kind` | `loop-engineering.run-record` |
| `self_reported` | `true`, always |
| `loop` | `feature` or `pull-request` |
| `agent` | Your agent's name in lower case, such as `claude-code` |
| `started_at`, `updated_at` | Times with a time zone. Write only a time you read from a clock, and leave the other out. Do not make up a time. |
| `features` | The names of the features you worked on |
| `limit` | The round limit of a feature loop, or the push limit of a pull request loop |
| `rounds` | One entry for each round you finished, in order |
| `pushes` | Pull request loop only: how many pushes succeeded |
| `stopped` | Whether you stopped under a stop rule |
| `stop` | The stop rule, or `null` |

Each entry of `rounds` holds:

| Field | What you write |
|---|---|
| `round` | The number of the round, from 1 |
| `answers` | For each feature GovKit answered in the round, the last answer: `feature`, `state` and `reasons` |
| `check` | Pull request loop only: `passed`, `failed` or `unreadable`, as read at the start of the round |
| `pushed` | Pull request loop only: whether the round ended with a push |

`state` is `done`, `continue` or `escalate`, or `could-not-start` when GovKit printed no state line. `reasons` holds the reason codes GovKit printed, and nothing else.

`stop` for a feature loop is one of `done`, `escalate`, `could-not-start`, `no-progress`, `round-limit` or `nothing-to-change`.

`stop` for a pull request loop is one of `check-passed`, `feature-needs-a-person`, `no-progress`, `local-and-ci-disagree`, `push-limit` or `cannot-continue`.

## A feature loop

```json
{
  "schema_version": 1,
  "kind": "loop-engineering.run-record",
  "self_reported": true,
  "loop": "feature",
  "agent": "claude-code",
  "started_at": "2026-11-28T14:02:00Z",
  "updated_at": "2026-11-28T14:19:00Z",
  "features": [
    "07_invoice_approval"
  ],
  "limit": 10,
  "rounds": [
    {
      "round": 1,
      "answers": [
        {
          "feature": "07_invoice_approval",
          "state": "continue",
          "reasons": [
            "result-failed"
          ]
        }
      ]
    },
    {
      "round": 2,
      "answers": [
        {
          "feature": "07_invoice_approval",
          "state": "done",
          "reasons": []
        }
      ]
    }
  ],
  "stopped": true,
  "stop": "done"
}
```

## A pull request loop

```json
{
  "schema_version": 1,
  "kind": "loop-engineering.run-record",
  "self_reported": true,
  "loop": "pull-request",
  "agent": "claude-code",
  "features": [
    "07_invoice_approval"
  ],
  "limit": 5,
  "rounds": [
    {
      "round": 1,
      "check": "failed",
      "answers": [
        {
          "feature": "07_invoice_approval",
          "state": "done",
          "reasons": []
        }
      ],
      "pushed": true
    },
    {
      "round": 2,
      "check": "passed",
      "answers": [],
      "pushed": false
    }
  ],
  "pushes": 1,
  "stopped": true,
  "stop": "check-passed"
}
```

## What a record is

You wrote it, and nothing checked it. GovKit reads a run record in one place only: `govkit verification-run build --run-record`, when a person names the file, copies its codes and counts into the run it builds and does not check them. Do not run that command for the record yourself. It is not evidence that a test or a check ran, and it is not review or approval. The pack holds its schema, `schemas/run-record.schema.json`, for a person or a tool that wants to check a record.
