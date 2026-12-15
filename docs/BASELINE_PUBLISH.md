# Baseline publish

`govkit baseline publish` asks the Product Definition Graph to index your repository's baseline tag. `govkit baseline indexed` asks the graph whether it holds that tag as your clone does. Only a project that has a graph uses either. [`govkit baseline check`](BASELINE_CHECK.md) needs no graph and is unchanged.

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
  Indexed under revision digest contract version 2.
```

The last line is printed when the graph's report states the version.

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
| `409 BASELINE_NOT_DESCENDANT` | The tag's commit is not the latest baseline's commit or a commit after it. The command names the latest baseline the graph holds. Do not publish the tag again: tag a new baseline on a commit that descends from that one |
| `409 INGEST_IN_PROGRESS` | The graph is indexing this repository. Run the command again later |
| `403 INSUFFICIENT_SCOPE` | The credential does not have the `service` role, is bound to another repository, or is a pipeline's identity token from a job that did not run on this tag |
| `413 PAYLOAD_TOO_LARGE` | The baseline is over the graph's limit of packages or scenarios |

A refusal prints the HTTP status and the graph's code. It never prints the response body or the token.

## When it exits 3

The graph answered with a 5xx status, redirected, timed out, or sent something that is not its published report. A graph with no requirements repository configured answers 503. Nothing is retried. Run the command again.

## Ask whether the graph holds a baseline

```
govkit baseline indexed --repository acme/claims
```

```
The graph holds baseline baseline/2026-12-01 at commit 3f9c2a7d1e04, indexed under revision digest contract version 2.
```

It reads the graph's list of the repository's baselines and compares one entry with your clone. It sends nothing but the repository's name, and it changes nothing in the graph. It uses the same settings and the same credential as `publish`.

| Option | Meaning |
|---|---|
| `--repository OWNER/NAME` | Required. The repository as the graph knows it |
| `--baseline TAG` | Ask about this tag in place of the nearest `baseline/*` tag behind the current commit |
| `--digest-contract VERSION` | The revision digest contract version the run was built under: 1 or 2. Default: 2 |
| `--target PATH` | The project to read. Default: the current directory |

| Status | Meaning |
|---|---|
| 0 | The graph holds the tag, complete, at your local tag's commit and under the stated version |
| 1 | It does not, or the sign-in or the graph refused. Each reason is one code |
| 2 | The request could not start. Nothing was sent |
| 3 | No usable answer. Whether the graph holds the baseline is not known |

| Code | Meaning |
|---|---|
| `not-indexed` | The graph lists no completed baseline of that name. Push the tag and publish it |
| `commit-differs` | The graph holds the tag at another commit than your local tag |
| `digest-contract-differs` | The graph indexed the tag under another revision digest contract version than the one stated |
| `partial` | The graph left a package out. Publish the baseline again |

The check reads at most 1,000 baselines. When the graph lists more and the tag is not among those read, the answer is not known and the command exits 3. `not-indexed` means the whole list was read and the tag is not in it.

## In CI

`ci/github/baseline.yml` and `ci/azure/baseline.yml` publish a baseline when a person pushes a `baseline/*` tag. Copy one only if you have a graph. It is not a gate, and it is in no install set.

- **It creates no tag and pushes none.** A person tags the accepted commit and pushes the tag; that push starts the job. A job that did not run on a `baseline/*` tag publishes nothing and exits 2.
- **It is skipped until `GOVKIT_GRAPH_REPOSITORY` is set.**
- **On GitHub it can sign in with no stored secret.** Set the variable `GOVKIT_PDG_AUDIENCE` to the audience the graph expects. The publish step then asks GitHub for the job's own identity token and sends it as the service token. The graph must be set to trust GitHub's issuer, and it accepts a baseline only from a job that ran on that tag.
- **Otherwise, and on Azure, it signs in with a client identifier and secret.** The graph accepts a pipeline's own identity token from GitHub Actions only.
- **No usable answer passes with a warning.** A refusal or a wrong setting fails the job. Running the job again is safe.
- **Restrict who may push `baseline/*` tags.** Whoever can push one decides what the graph indexes. The template cannot enforce this.
- **On GitHub, a tag pushed by a workflow with the repository's own `GITHUB_TOKEN` starts no workflow.** Start the workflow by hand on the tag in that case.

`verification-run.yml` does not publish. It runs `govkit baseline indexed` before it posts a run: see [verification run](VERIFICATION_RUN.md#in-ci).

## Limits

- **It does not check the Git host.** A tag you did not push is the graph's `BASELINE_TAG_NOT_FOUND`.
- **It does not compare the report's counts with your files.** The graph counts every package under its own package root.
- **`indexed` trusts the graph's list.** It compares the tag's name, commit and version. It does not compare the feature files; `verification-run build` compares those with the tag in your clone.
- **At most 20 failed packages are named.** The rest are counted.
- **An agent does not run it on its own.** The installed guidance tells all three agents never to run it unless you say so.
- **Not verified.** No test reaches a real graph, a Git host or GitHub's token endpoint. Neither command was tried against a deployed graph, and neither template has run on its provider.

See [ADR 0040](../plans/decisions/0040-baseline-publish.md) and [ADR 0044](../plans/decisions/0044-unattended-baseline-pipeline.md).
