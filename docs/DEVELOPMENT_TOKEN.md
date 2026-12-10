# Development Token record

A Development Token is the go or no-go decision that lets AI-assisted coding start on a feature. The `aipos-feature-readiness` skill, which is not part of GovKit, makes the decision with a person and writes one record for it:

```
.govkit/tokens/<feature-key>.json
```

GovKit owns the `.govkit/` folder, so it ships the record's schema and checks records against it. That is all it does:

- **GovKit does not issue a token.** The skill does, with a person.
- **GovKit does not change or delete a record.**
- **GovKit does not gate on a token.** No command, check or pipeline template passes or fails because of one.

A project that does not use the skill has no `.govkit/tokens/` folder, and nothing on this page applies to it.

## The record

```json
{
  "feature_id": "AI-124",
  "decision": "approved",
  "score": 10.5,
  "blockers": [],
  "draft_version": "draft-1",
  "ts": "2026-08-24T15:04:00+00:00",
  "kind": "execution_readiness",
  "authoritative": true,
  "product_approval": {
    "commitment_id": "cmt-42761531-2198-4d8b-8776-6160f1c4dbcd",
    "verified_at": "2026-08-24T15:03:41+00:00"
  },
  "states": ["approved_for_scope", "authority_verified", "locally_executable", "prepared"],
  "reason": "ready: the package is complete and the approval was verified"
}
```

Every field is required. A field may be null where the table says so.

| Field | Value |
|---|---|
| `feature_id` | The feature the decision is for |
| `decision` | `approved`, `approved_with_edits` or `blocked`. A blocked decision is written too |
| `score` | The readiness rubric's advisory score, or null when it was not scored |
| `blockers` | The critical blockers, as text. Empty when there are none |
| `draft_version` | The draft the decision was made on, or null |
| `ts` | When the decision was made, as an ISO 8601 date and time, or null |
| `kind` | Always `execution_readiness` |
| `authoritative` | False when the record states readiness without a current product approval behind it |
| `product_approval` | The commitment the token derives from and when it was verified, or null |
| `states` | Any of `prepared`, `approved_for_scope`, `locally_executable`, `authority_verified`, `implementation_verified` |
| `reason` | The skill's one-line reason |

The schema is `governance/schemas/development-token.schema.json`. Two examples are in `governance/examples/development-token/`.

**`kind` says what the record is.** It records that coding may start. It is never evidence that somebody approved a behavior; that decision lives in the Product Definition Graph, where a project has one.

**`product_approval` is null, not absent,** where there is no approval to name. Absent would read as "not recorded yet".

**A field GovKit does not know is accepted.** The skill owns the record and may add to it.

## What `govkit doctor` reports

`govkit doctor` reads each `.json` file in `.govkit/tokens/` and warns, as check D022, about one that:

- is a link, is not a regular file, is larger than 64 KiB or is not one JSON object (`development-token-unreadable`); or
- does not match the schema (`development-token-invalid`).

At most 1,000 records are read, in file-name order. When there are more, one further warning says how many were not checked (`development-token-not-checked`), so a partial inspection never looks clean.

```
D022  .govkit/tokens/AI-124.json
      The record does not match the Development Token schema at: /decision, /kind (missing).
```

The finding names the file and the fields. It repeats nothing the record holds. It is a warning and never fails `doctor`.

## Limits

- **A record that matches is not an approval,** and not proof that anyone reviewed the feature. The record is a file anyone can write.
- **Doctor needs an installed marker.** A project set up only with `govkit profile` and `govkit pack` gets no doctor checks yet, this one included.
- **The file name is not compared with `feature_id`.** The skill names the file by the feature key, which may differ.
- **The schema is a copy of the skill's contract,** taken from `aipos-plugins` at commit 439b68e. If the skill changes a required field or a closed set, the schema must change with it.
- **The reference to a commitment will change** when the Product Definition Graph binds commitments to baselines (discovery-engine#340).
