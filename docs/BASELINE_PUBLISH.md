# Baseline publish

`govkit baseline publish` asks the Product Definition Graph to index your repository's baseline tag. Only a project that has a graph uses it. [`govkit baseline check`](BASELINE_CHECK.md) needs no graph and is unchanged.

It sends two values: the repository's name and the tag's name. The graph reads the tag and the feature files from your Git host. GovKit creates no tag and pushes none.

## Before you run it

1. Create the baseline tag and push it. See [What a baseline is](BASELINE_CHECK.md#what-a-baseline-is).
2. Set the graph's address and a credential in the environment. They are the settings [`govkit verification-run push`](VERIFICATION_RUN.md) uses:

| Setting | Meaning |
|---|---|
| `GOVKIT_PDG_URL` | The graph's `https://` address |
| `GOVKIT_PDG_SERVICE_CLIENT_ID` and `GOVKIT_PDG_SERVICE_CLIENT_SECRET` | A client that signs in for a token |
| `GOVKIT_PDG_SERVICE_TOKEN` | A service token, in place of the client. Never both |

None of them is read from an option or a file in the repository.

## Run it

```
govkit baseline publish --repository acme/claims
govkit baseline publish --repository acme/claims --baseline baseline/2026-12-01
```

| Option | Meaning |
|---|---|
| `--repository OWNER/NAME` | Required. The repository as the graph knows it. It is sent in lower case, which is how the graph registers a repository |
| `--baseline TAG` | Publish this tag in place of the nearest `baseline/*` tag behind the current commit. It must be a tag |
| `--target PATH` | The project to read. Default: the current directory |

Output for a baseline the graph had not indexed:

```
The graph indexed baseline baseline/2026-12-01 at commit 3f9c2a7d1e04.
  3 package(s), 0 already indexed at this commit
  12 scenario(s), 4 NFR section(s), 5 criterion(s)
  0 scenario(s) revised and 0 retired since the baseline before
  1 reference(s) the graph does not hold, 0 resolved on this run
  2 scenario identifier(s) derived from a title
```

Publishing the same baseline again is safe. The first line then reads `The graph already held baseline ... Nothing changed.`

## Exit statuses

| Status | Meaning |
|---|---|
| 0 | The graph indexed the tag at your local tag's commit, and left no package out |
| 1 | The sign-in or the graph refused, or the graph indexed another commit or left a package out |
| 2 | The request could not start. Nothing was sent |
| 3 | No usable answer. Whether the baseline was indexed is not known; run it again |

## When it exits 1

| Message | What to do |
|---|---|
| `commit-differs` | The graph holds the tag at another commit than your local tag. Fetch the tag, or tag a new baseline |
| `package-failed` | The graph did not index one or more packages. Each is listed by name with a reason: `parse_error`, `slug_collision`, `invalid_identifier`, `title_too_long` or `fetch_failed`. Fix the package and tag a new baseline |
| `404 REQUIREMENTS_REPOSITORY_UNKNOWN` | The repository is not registered with the graph. Check `--repository` against the names the graph is configured with |
| `404 BASELINE_TAG_NOT_FOUND` | Push the tag, and check that `--repository` names the repository the graph is configured for |
| `409 BASELINE_TAG_MOVED` | The graph holds this tag at another commit. Tag a new baseline |
| `409 INGEST_IN_PROGRESS` | The graph is indexing this repository. Run the command again later |
| `403 INSUFFICIENT_SCOPE` | The credential does not have the `service` role |
| `413 PAYLOAD_TOO_LARGE` | The baseline is over the graph's limit of packages or scenarios |

A refusal prints the HTTP status and the graph's code. It never prints the response body or the token.

## When it exits 3

The graph answered with a 5xx status, redirected, timed out, or sent something that is not its published report. A graph with no requirements repository configured answers 503. Nothing is retried. Run the command again.

## Limits

- **It does not check the Git host.** A tag you did not push is the graph's `BASELINE_TAG_NOT_FOUND`.
- **It does not compare the report's counts with your files.** The graph counts every package under its own package root.
- **It does not print the baseline's revision digest contract version.** The graph's report does not state it.
- **At most 20 failed packages are named.** The rest are counted.
- **The pipeline templates do not publish yet** (#312).
- **An agent does not run it on its own.** The installed guidance tells all three agents never to run it unless you say so.
- **Not verified.** No test reaches a real graph, and the command was not tried against a deployed one.

See [ADR 0040](../plans/decisions/0040-baseline-publish.md).
