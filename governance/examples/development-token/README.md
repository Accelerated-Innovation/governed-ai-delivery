# Development Token record examples

`approved.json` and `blocked.json` are two records of the form the `govkit-feature-readiness` skill writes to `.govkit/tokens/<feature-key>.json`. Both match `governance/schemas/development-token.schema.json`.

- `approved.json` carries the product approval it derives from: the commitment and when it was verified.
- `blocked.json` has no product approval. `product_approval` is null, not absent: the question was asked and there is no answer.

A record's `kind` is always `execution_readiness`. It says AI-assisted coding may start. It is never evidence that somebody approved a behavior.

GovKit does not write these records and does not act on them. `govkit doctor` (D022) reports one that does not match the schema.

The identifiers, times and reasons here are examples and identify nothing outside this folder.
