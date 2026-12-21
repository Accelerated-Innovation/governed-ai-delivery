# CI Pipelines — Enforcement Reference

This directory contains CI pipeline templates for both GitHub Actions and Azure DevOps. These are installed into target projects by `govkit apply`.

---

When retiring an installation, [review CI callers and required checks](../docs/UNAPPLY.md#disconnect-ci-and-pdg)
before removing their dependencies. GovKit leaves provider settings and active workflows in place.

## Preset templates and the PDG

Both presets install inactive templates under `ci/github/` or `ci/azure/`.
Review `GOVKIT_SETUP_REVIEW.md` and any edited templates before connecting jobs.
The templates install `govkit~=0.27.0` to support the accepted profile. Setup never requests credentials, activates a workflow,
creates a tag or contacts a graph.

| Option | Templates | CI steps |
|---|---|---|
| `--pdg` | `baseline.yml` and `verification-run.yml` | Configure reporting identity, default branch, test command and result paths. |
| `--pdg-authority` | `pdg-authority-gate.yml` | Configure a separate read-only `GOVKIT_PDG_TOKEN` and require the protected gate. |
| Both | All three | Keep writer and reader credentials separate. |

For either option configure `GOVKIT_GRAPH_REPOSITORY` and `GOVKIT_PDG_URL`
in CI. Reporting can use GitHub job identity where configured or a service
client on GitHub or Azure. A person pushes an accepted `baseline/*` tag.
[Ask the PDG to index the baseline](../docs/BASELINE_PUBLISH.md#in-ci).
On default-branch pushes record evidence, build the run and confirm the
matching baseline before [sending results](../docs/VERIFICATION_RUN.md#in-ci).
Skip publication on pull requests. Distinguish skipped, unconfirmed and failed
deliveries. Data-form criteria are unsupported for verification reporting.

Authority can use a baseline published elsewhere. Keep `govkit verify-contract`
with `--base-ref`, `--repository`, `--require-authority` and `--enforce` in
the trusted CI definition. Require the check even when a proposed change
removes the profile opt-in. Fail on drift, withdrawn authority or an
unverifiable response. See [protecting the gate](#the-pdg-authority-gate-holds-a-credential-so-who-can-edit-it-matters).

## Quick Start — First-Time CI Setup

Run this once after `govkit apply` to wire up CI in your project.

### 1. Enable Repository Scope Validation

Copy the template to your project's workflow directory:

- **GitHub:** `ci/github/repo-scope-check.yml` → `.github/workflows/repo-scope-check.yml`
- **Azure:** `ci/azure/repo-scope-check.yml` → your Azure Pipelines definition

Then set your repository name in the workflow file:

```yaml
REPO_OWNER: your-repo-name   # e.g. api-service, frontend-app, auth-service
```

Commit and push. The job runs automatically on every PR that modifies `features/*/nfrs.md`.

### 2. Enable Project-Type Workflows

Copy the relevant templates for your project type:

| Workflow | Backend | CLI | UI | Data |
|---|:---:|:---:|:---:|:---:|
| `quality-gate.yml` | ✓ | ✓ | optional | — |
| `eval-gate.yml` (L4+) | ✓ | ✓ | — | — |
| `l3-quality-gate.yml` (L3 only) | ✓ | ✓ | — | — |
| `boundary-gate-python.yml` | `python-fastapi` | `python-fastapi` | — | — |
| `boundary-gate-node.yml` | `nodejs-fastify` | `nodejs-fastify` | — | — |
| `boundary-gate-go.yml` | `go-gin` | `go-gin` | — | — |
| `boundary-gate-jvm.yml` | `java-spring-boot` | `java-spring-boot` | — | — |
| `boundary-gate-dotnet.yml` | `dotnet-aspnet` | `dotnet-aspnet` | — | — |
| `ui-quality-gate.yml` | — | — | ✓ | — |
| `ui-eval-gate.yml` (L4+) | — | — | ✓ | — |
| `l3-ui-nextjs-quality-gate.yml` | — | — | Next.js L3 | — |
| `ui-nextjs-quality-gate.yml` | — | — | Next.js L4/L5 | — |
| `ui-nextjs-eval-gate.yml` | — | — | Next.js L4/L5 | — |
| `fix-lane-gate.yml` (L4+, configure first) | ✓ | ✓ | ✓ | ✓ |
| `adr-approval-gate.yml` (L4+, configure first) | ✓ | ✓ | ✓ | ✓ |
| `pdg-authority-gate.yml` (AIPOS only, configure first) | ✓ | ✓ | ✓ | ✓ |
| `verification-run.yml` (AIPOS only, configure first; not a gate) | ✓ | ✓ | ✓ | ✓ |
| `baseline.yml` (AIPOS only, configure first; not a gate) | ✓ | ✓ | ✓ | ✓ |
| `data-common-gate.yml` | — | — | — | ✓ |
| `dbt-gate.yml` | — | — | — | `python-dbt` |
| `databricks-gate.yml` | — | — | — | `databricks-lakehouse` |

### Quick Checklist

- [ ] Copy `repo-scope-check.yml` and set `REPO_OWNER`
- [ ] Copy project-type workflow(s) from the table above
- [ ] Commit and push
- [ ] Verify `repo-scope-check` runs on next PR to `features/*/nfrs.md`
- [ ] Configure required secrets (see [Required Secrets](#required-secrets) below)

---

### Boundary enforcement is selected by stack

Boundary enforcement needs a tool that can read your language, so it is **not**
part of the shared quality gate. govkit installs a boundary gate chosen by
`--stack`:

| Stack | Gate file | Tool | Reference contract |
|---|---|---|---|
| `python-fastapi` | `boundary-gate-python.yml` | `import-linter` | `governance/backend/importlinter-reference.toml` |
| `nodejs-fastify` | `boundary-gate-node.yml` | `dependency-cruiser` | `governance/backend/dependency-cruiser-reference.cjs` |
| `go-gin` | `boundary-gate-go.yml` | `go-arch-lint` | `governance/backend/go-arch-lint-reference.yml` |
| `java-spring-boot` | `boundary-gate-jvm.yml` | ArchUnit | `governance/backend/ArchitectureTest.java.template` |
| `dotnet-aspnet` | `boundary-gate-dotnet.yml` | ArchUnitNET | `governance/backend/ArchitectureTest.cs.template` |

Every backend stack now has enforcement in a tool that can read its source.

**The JVM and .NET gates have a different shape.** Python, Node and Go get a
config file and a linter binary. On the JVM and .NET the rules *are* test
code: govkit ships a template you copy into your own test tree, and it runs
with `mvn test` / `gradle test` / `dotnet test`. Those gates install no
linter — they run your build, then read the test reports to confirm the
architecture test actually executed.

A stack with no gate receives **no boundary workflow at all**, rather than one
that silently skips. Shipping a Python linter to a Go repo enforces nothing
whether it fails or skips, and the architecture docs would still be promising
enforcement that does not exist.

Boundary enforcement ships from **L3** upward. L3 has no `features/` model, but
it does carry the architecture contracts, and this is what enforces them.

**Every boundary gate is opt-in.** govkit ships the reference contract as a
**template**; the gate skips until you copy it in, so a fresh install is green.
Each logs a notice telling you how to enable it.

- **Python** — copy `governance/backend/importlinter-reference.toml` into your
  `pyproject.toml` (or `.importlinter` / `setup.cfg` / `tox.ini`) and replace
  `myservice` with your package name.
- **Node** — copy `governance/backend/dependency-cruiser-reference.cjs` to
  `.dependency-cruiser.cjs`. No placeholders: the rules key on layer folder
  names, and they accept both `src/<layer>/` and `src/<package>/<layer>/`.
- **Go** — copy `governance/backend/go-arch-lint-reference.yml` to
  `.go-arch-lint.yml`. Components key on layer folders under `internal/`.
  Keep your composition root at `cmd/<binary>/main.go`; if you use
  `internal/app/` instead, declare an `app` component (the reference explains
  how, and why it cannot ship one pre-declared).
- **JVM** — copy `governance/backend/ArchitectureTest.java.template` to
  `src/test/java/<base>/architecture/ArchitectureTest.java`, drop the
  `.template` suffix, set your base package, and add `archunit-junit5` as a
  test dependency.
- **.NET** — copy `governance/backend/ArchitectureTest.cs.template` into your
  test project as `ArchitectureTest.cs`, set your base namespace, point
  `LoadAssemblies` at the assembly holding your layers, and add
  `TngTech.ArchUnitNET.xUnit` as a package reference (note the `TngTech.`
  prefix — plain `ArchUnitNET.xUnit` does not exist on NuGet).

**Confirm your gate analysed something.** Every one of these tools reports
success on an empty analysis, so a misconfigured contract looks exactly like a
clean repo:

- `import-linter` prints `Analyzed N files, 0 dependencies` and reports every
  contract KEPT when the package name is wrong.
- `dependency-cruiser` cruises `0 modules` and exits 0 when it cannot parse
  your sources — which is what happens on **TypeScript 7**, since
  dependency-cruiser 17 uses the TypeScript 5.x compiler API.
- `go-arch-lint` prints `OK - No warnings found` and exits 0 on Go it cannot
  parse, so a syntax error anywhere turns the boundary check green.
- **ArchUnit / ArchUnitNET** rules that the build never executes — wrong source
  set, a class name outside the test include pattern, a project missing from
  the solution or reactor — leave a green build that checked no boundary at
  all.
- **ArchUnitNET** matches namespaces *exactly* with `ResideInNamespace`, so a
  controller in `Api.Controllers` is not in the `Api` layer and a violation
  there passes. The shipped template uses `ResideInNamespaceMatching` with an
  explicit `^Base[.]Layer($|[.])` pattern; keep that if you adapt it.

Each gate closes its own hole: the Node gate fails on a zero module count, the
Go gate runs `go build ./...` first and fails when no file attached to a
component, and the JVM and .NET gates read the test reports and fail unless
`ArchitectureTest` actually ran with a non-zero rule count. If you adapt these
gates, keep those checks.

**All five contracts are executed, not merely inspected.** govkit's CI runs
each one against generated fixtures on every run — a conforming skeleton must
pass, and every edge `BOUNDARIES.md` forbids must be rejected by the real
tool.

That is worth the CI minutes because inspection is not enough. The .NET
template's first draft used `ResideInNamespace`, which matches namespaces
exactly, so a violation in `Api.Controllers` passed silently at 8/8 green; a
later draft interpolated the base namespace into a regex unescaped, so
`Contoso.Billing` also matched `ContosoXBilling.*`. Both had already passed
their structural checks. Neither was reachable without running the template.

Still verify yours once when you adopt it, because CI cannot check *your*
wiring: introduce a deliberate `api → services` dependency and confirm the
build fails. If it passes, your package, namespace or test source set is
wrong — not your architecture.

---

## Level 3 vs Level 4 CI

Levels are additive, and so are these files: an L4 install receives the L3
gate **and** the L4 gate. `quality-gate.yml` therefore contributes only what
`l3-quality-gate.yml` does not — SonarQube, Snyk and commit format come from
the L3 gate at every level. Defining them in both files made L4+ repos run
each twice on every push. Boundary enforcement comes from neither: it lives
in its own stack-selected `boundary-gate-*.yml`, which also ships from L3.

| Pipeline | Level 3 | Level 4 |
|----------|---------|---------|
| `l3-quality-gate.yml` | Governance artifacts (3), commit format, SonarQube, Snyk | — |
| `boundary-gate-python.yml` | Architecture boundary enforcement (`python-fastapi`) | — |
| `boundary-gate-node.yml` | Architecture boundary enforcement (`nodejs-fastify`) | — |
| `boundary-gate-go.yml` | Architecture boundary enforcement (`go-gin`) | — |
| `boundary-gate-jvm.yml` | Architecture boundary enforcement (`java-spring-boot`) | — |
| `boundary-gate-dotnet.yml` | Architecture boundary enforcement (`dotnet-aspnet`) | — |
| `quality-gate.yml` | — | Schema validation, contract compatibility, governance artifacts (5), architecture experiment evidence |
| `eval-gate.yml` | — | FIRST/Virtue prediction thresholds, LLM eval |
| `ui-quality-gate.yml` | — | Type check, ESLint, component tests, bundle size |
| `ui-eval-gate.yml` | — | FIRST/Virtue prediction, Playwright E2E, axe scans |
| `l3-ui-nextjs-quality-gate.yml` | Next.js typecheck, lint, tests, build, and API/database boundary | — |
| `ui-nextjs-quality-gate.yml` | — | Next.js typecheck, lint, tests, build, feature validation, and API/database boundary |
| `ui-nextjs-eval-gate.yml` | — | Next.js Playwright + axe, with opt-in stable screenshot comparisons |
| `data-common-gate.yml` | Static governance artifact, PII policy, and `govkit validate` checks | Static governance artifact, PII policy, and `govkit validate` checks |
| `dbt-gate.yml` | dbt dependency install, `dbt deps`, `dbt parse`, `dbt compile`, SQLFluff when configured, static model YAML checks | Same conservative checks; warehouse-backed test/source freshness execution remains opt-in |
| `databricks-gate.yml` | Databricks bundle/config static checks, optional `databricks bundle validate` when CLI auth exists, secret/path/PII scans, pytest when configured | Same conservative checks; deploys, jobs, pipelines, and warehouse-backed data-quality checks remain opt-in |

Level 3 projects receive only `l3-quality-gate.yml`. Level 4 projects receive the full set. Level 5 projects receive L4 gates plus 3 additional GenAI gates.

### Level 5 CI Gates

| Pipeline | Purpose | Secrets Required |
|----------|---------|-----------------|
| `deepeval-gate.yml` | Runs DeepEval LLM quality tests for features with `deepeval_*` eval_class | `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` |
| `promptfoo-gate.yml` | Runs Promptfoo adversarial/regression suites for features with `promptfoo_*` eval_class | `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` |
| `guardrails-check.yml` | Validates NeMo Colang and Guardrails AI configurations (structural only) | None |

---

## What's Enforced vs What's Predicted

A critical distinction in this governance framework: some checks enforce **actual outcomes**, while others enforce **predicted scores** from `plan.md`. Teams should work toward closing this gap by wiring up actual test results.

### Enforced (actual outcomes verified)

| Check | Pipeline | What it does |
|---|---|---|
| Schema validation | quality-gate | Validates `eval_criteria.yaml` against JSON Schema |
| Architecture boundaries | boundary-gate-python | Runs `import-linter` to enforce hexagonal layering (`python-fastapi` only) |
| Security vulnerabilities | l3-quality-gate | Snyk dependency scan |
| Code quality metrics | l3-quality-gate | SonarQube duplication and complexity |
| Governing artifact coverage | fix-lane-gate | Source changed in the PR is accounted for by a fix record or a feature |
| Fix record correspondence | fix-lane-gate | A fix record's `surface.paths` matches what the diff actually changed, and the diff carries a test |
| PDG authority | pdg-authority-gate | `govkit verify-contract` checks **every** commitment in the repository — `commitments/<key>/contract.json` — for both local drift and current authority, so a code change whose contract files were untouched is still gated, and a repository with four commitments does not gate one of them. The same command with the same flags runs on both providers, which is what makes their outcomes equivalent rather than merely similar. `--base-ref` lets it refuse a commitment deleted from the tree while the PDG still says it authorizes work: retirement is invalidation, not `rm`. `--repository` names this repository, so the answer read is this repository's own and each authorized contract's features are compared with the baseline tag its commitment binds here. Fails closed on drift, on withdrawal, and when the answer cannot be obtained — a gate that passes while the PDG is unreachable is not a gate. **Install only if you have a PDG**; without one, leave it out and `govkit validate-contract` remains fully useful on its own |
| ADR approval attestation | adr-approval-gate | An ADR changed in the PR that claims `Accepted` carries an approving review from an approver in `governance/approval_policy.yaml`, submitted against the head commit |
| Measured quality evidence | evidence-gate | `govkit evidence` reads the test report and axe results and gives a verdict per rubric dimension. Unmeasured dimensions report INCONCLUSIVE, which is **not** a pass. A test run with skipped tests is INCONCLUSIVE for Working |
| Features the change touches | evidence-gate | After the tests, `govkit evidence --record` ties the result files to the commit, and `govkit evidence --changed-since <base>` reports every `features/<name>/` directory with a changed file: each scenario against the test bound to it and each criterion against its measured score. Anything but a pass fails the job. A change that touches no feature directory judges none, and a feature it does not touch is not judged. Binding is verified with pytest-bdd only |
| Results sent to the Product Definition Graph | verification-run | Not a gate. On pushes to the default branch, after the tests and `govkit evidence --record`, `govkit verification-run build` projects every feature's recorded results into one verification run against the nearest `baseline/*` tag the commit descends from; no setting names the tag. The last step then asks the graph whether it holds that tag at the same commit and under the same revision digest contract version (`govkit baseline indexed`), and only then posts the run (`govkit verification-run push`). On GitHub the step can send the job's own identity token (set `GOVKIT_PDG_AUDIENCE`), so no secret is stored; otherwise, and on Azure, it signs in with a client identifier and secret. No token is stored. A feature whose scenarios or criteria differ from the baseline tag sends nothing: the build step fails with status 3 and nothing is posted until a person tags a new baseline. An evaluation result carries its one measured score when the graph accepts scores; the push asks the graph's `/health` first. Nothing to send passes with a notice. A refusal, a refused sign-in, a wrong setting, no `baseline/*` tag or a baseline the graph does not hold as this clone does fails the job. No usable answer from the graph passes with a warning: nothing was sent if the baseline question got no answer, and the run may have been recorded if the post got none. Skipped until `GOVKIT_GRAPH_REPOSITORY` is set, and for any build that is not a push to the default branch. If your default branch is not `main`, replace `main` in the file first. See `docs/VERIFICATION_RUN.md` |
| Baseline tag indexed by the Product Definition Graph | baseline | Not a gate. When a person pushes a `baseline/*` tag, `govkit baseline publish` asks the graph to index it, sending the repository and the tag only. The job creates no tag and pushes none, and refuses to run anywhere but on a `baseline/*` tag. It signs in as verification-run does. A refusal or a wrong setting fails the job; no usable answer passes with a warning, and running the job again is safe. Skipped until `GOVKIT_GRAPH_REPOSITORY` is set. Restrict who may push `baseline/*` tags in your host's settings. See `docs/BASELINE_PUBLISH.md` |

#### A green authority check goes stale

The gate proves authority **when it runs**. Merge happens later, and an
approval invalidated in between leaves a green tick asserting something that
stopped being true — an earlier green build must not authorize indefinitely.

Neither provider closes this, both have a partial answer, and **both are off
by default**:

- **GitHub** — require branches to be *up to date before merging*. Every move
  of the base branch re-runs the gate, so an active repository's window is
  minutes. A quiet one's is however long the pull request sits.
- **Azure** — set the build-validation policy to **expire**, after N hours or
  when the target branch updates. Azure then refuses to count a stale green
  build. This is the one place Azure does better: GitHub has no per-check
  expiry.

A merge queue would close it properly by re-running on the merge candidate,
and the GitHub template deliberately does **not** use one: `merge_group` runs
the workflow definition from the queue ref, which contains the pull request's
own commits, handing the credential back to the branch being gated.

What remains, in both: an invalidation inside the window lands the change. The
next pull request touching that repository fails, because every commitment is
checked on every run — **detected, not prevented**. It is not a substitute for
invalidating a commitment before work on it is in flight.

#### What the gate cannot defend, and what must

Three things switch the PDG authority gate off. It catches two: deleting a
commitment package (`--base-ref`) and setting `authority.source` back to
`none` (`--require-authority`, which makes the *workflow* assert the
expectation rather than read it out of the tree it is gating).

It cannot catch the third, because a check
**cannot protect the file that defines it**. On GitHub the running definition comes from the base branch, so an edit
has no effect on its own pull request and full effect on everyone afterwards;
on Azure it is worse, because validation builds the pipeline YAML from the
source branch and the edit takes effect immediately.

Use the host's path-scoped review requirement rather than a second
review-reading gate — CODEOWNERS on GitHub, automatically included required
reviewers on Azure — naming an approver for the gate file and
`.govkit/marker.json`. **On GitHub, include `/.github/CODEOWNERS` itself**:
it lives in the repository, so without an entry for itself the protection is
one pull request deep — remove your entry in the first, change the gate in the
second. Azure does not have that hole, because its branch policies are
configured in the project rather than committed to the repository. A gate that read reviews could do the same job and
would be one more thing that can drift from the policy it enforces.

#### What a commitment package looks like

The gate discovers packages under `commitments/`, and each one takes **two**
files:

```
commitments/<key>/contract.json     what behavior was approved, bound to
                                    immutable source revisions
commitments/<key>/commitment.json   {"commitment_id": "..."} — the id the
                                    decision service assigned
```

The pointer is deliberately a separate file. `contract.json` is digested and
the digest is what the approval binds, so writing the returned id into the
contract would change the digest and break the binding to the very contract
that id was issued for.

The contract's file was `baseline.json` before #310. Nothing reads that
name now: a package that still holds only `baseline.json` fails the gate
with a message that says to rename it.

#### One answer for each repository, and the baseline it binds

A commitment binds, in each repository it touches, a `baseline/*` tag and the
commit that tag names. The PDG answers for each repository on its own: work
is authorized here once this repository's bound baseline is in the PDG's
index and holds every selected requirement.

Both templates pass `--repository`, this repository as the PDG registers it.
GitHub's takes it from the provider. Azure's takes the pipeline variable
`GOVKIT_GRAPH_REPOSITORY`, which you set in the variable group; unset, the
gate fails closed. Without the option every repository the commitment binds
has to authorize.

With the option the gate also compares the features each contract selects
with the bound tag, as `govkit baseline check` does. Three things follow:

- The clone must hold the repository's tags. A tag that is not in the clone,
  or that names another commit there, fails the gate.
- Any difference from the baseline fails it: a scenario or criterion added,
  revised or removed in a selected feature. A person tags a new baseline and
  approves a replacement commitment.
- Selected behavior that is not in `features/<name>/acceptance.feature` is in
  no baseline and fails it.

The gate still never approves, invalidates or replaces a commitment. No
template has run on either provider.

A package with no `commitment.json` names no decision and is reported **not
authorized** rather than skipped — a contract is a well-formed proposal until
something authorizes it. If a gate reports a package you believe is approved
as unauthorized, check that the pointer exists and holds the id the decision
service returned.

#### The PDG authority gate holds a credential, so who can edit it matters

The gate runs with a PDG token. On GitHub it is wired as `pull_request_target`,
so its definition comes from the **base branch** rather than from the branch
being gated — otherwise any contributor who can push a branch could delete the
flags or add a step that exfiltrates the token. What makes that safe is a rule
the job keeps: it *reads* the checked-out tree and executes nothing from it —
one pinned install from PyPI and one `govkit` invocation. Adding an editable
install, a requirements file, a build script or a task runner to this workflow
breaks that guarantee. A test in this repository enforces it.

Because secrets reach `pull_request_target` runs on fork pull requests too, the
GitHub gate can be a required check without making external contributions
unmergeable.

**Azure DevOps cannot offer the same guarantee.** It builds pull-request
validation from the YAML in the source branch and has no `pull_request_target`
equivalent, so anyone with Contribute permission can read the token out of a
run. Use a dedicated read-only credential for the gate, rotate it
independently, keep fork secrets off, and review changes to the pipeline file
as you would a change to branch policy. The template says all of this at the
top of the file.

#### The fix-lane gate needs configuring before it does anything

Set `SOURCE_PATHS` in the workflow to your application source roots
(comma-separated prefixes, e.g. `src/,lib/`). Until you do, the gate prints
that it is inactive and passes — a fresh install stays green, and the false
positives are your choice rather than govkit's. `.govkit/skill_context.yaml`
records what govkit detected under `architecture.source_root` and
`architecture.services[].root`; note `source_root: ""` means *no single root*
and is not a value to paste in.

This is the only gate that can catch a code change carrying no governance at
all. `govkit validate` iterates artifacts that already exist, so a PR that
changes source and creates none passes it untouched. The gate is also where a
fix record's declarations meet reality: `validate` can prove a record is
internally consistent, but `surface.paths` and the risk flags are both authored,
so they can agree with each other while disagreeing with the diff. Only CI has
the diff.

#### ADR approval attestation

`Accepted` on an ADR used to be a word someone typed. The L4 governance rule
gates implementation on it — *"ADRs … must be Accepted before implementation
proceeds"* — and nothing read it. `adr-approval-gate.yml` makes it a **derived
state**: for every ADR changed in a pull request that claims `Accepted`, it
requires an approving review whose author holds the Approver role in
`governance/approval_policy.yaml` and whose review was submitted against the
head commit.

What counts is an approver's **current standing**, not anything they once said.
If they approve and then request changes on the same commit, the gate fails —
no new push is needed to take an approval back. A later `COMMENTED` review does
*not* withdraw one, matching how the platform itself computes a reviewer's
state. Logins are matched case-insensitively, so the policy need not reproduce
the exact casing the platform returns.

**Changed-path input and PR base.** Both templates run the real Git diff before
starting the checker. The Python program arrives on stdin; the changed-path list
arrives separately through `CHANGED_ADR_PATHS`. A failed diff or unavailable base
fails the job; only a successful diff with no relevant ADRs can report "No ADR
changed". Keep full checkout history (`fetch-depth: 0` on GitHub, `fetchDepth: 0`
on Azure).

- GitHub uses `github.event.pull_request.base.sha` from the PR event, without
  depending on an `origin/main` remote-tracking ref.
- Azure Repos fetches the exact `refs/heads/...` target from
  [`System.PullRequest.TargetBranch`](https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables?view=azure-devops#system-variables).
  Keep `persistCredentials: true` and configure PR branch-policy validation so
  this variable is populated. The comparison uses the target tip fetched at
  execution time; Azure does not supply GitHub's event base-SHA input here.
- Both use a three-dot diff and `--relative`. In a monorepo, set the review
  collection and checker steps' working directory to the same service root,
  containing that service's `governance/` and `docs/`. Paths and approval scopes
  are relative to that root; sibling services are excluded. Align the workflow's
  branch filters or branch policies with the intended PR targets.

**Set it up:**

1. Edit `governance/approval_policy.yaml` and replace `YOUR_APPROVER_LOGIN` with
   the login(s) that hold approval authority. On GitHub that is the account
   name; on Azure DevOps it is the reviewer's `uniqueName` (usually their UPN).
2. Copy `adr-approval-gate.yml` into your workflows and make
   `adr-approval-check` a **required status check** under branch protection.
3. Add a CODEOWNERS entry so the review is requested in the first place:

   ```
   docs/*/architecture/ADR/   @your-org/architects
   ```

4. Require at least one approving review on the protected branch, and enable
   *"Dismiss stale pull request approvals when new commits are pushed"* so the
   platform and the gate agree about what a new push invalidates.

**Why a policy file rather than "any approving review".**
`AUTHORITY_AND_APPROVAL_CONTRACT.md` separates the Reviewer role ("assesses
evidence or content") from the Approver role ("commits a scoped consequential
decision") and states that *a reviewer does not gain approval authority*.
Treating any authenticated review as an approval would land on that contract's
prohibited pattern *"approval by an unauthorized identity"*. The policy file is
what turns a review into an approval — it is the mechanism, not paperwork.

**Honest limits:**

- **govkit verifies; the platform enforces.** This gate can prove an approval
  happened. Only branch protection can make the proof mandatory. Without it the
  check is advisory, which is why the CODEOWNERS setup above is part of the
  work rather than an optional extra.
- **The gate only sees ADRs changed in the PR.** An `Accepted` ADR merged
  before you adopted this keeps its status forever. That is the migration
  posture working as intended — `govkit validate` warns about those so they are
  visible, and no upgrade turns them into a merge blocker retroactively.
- **A govkit-authored ADR is skipped.** govkit ships one
  (`docs/data/architecture/ADR/0001-…`), and requiring your approver to attest a
  decision govkit made for you would be incoherent. The `govkit:editable` body
  hash tells govkit's copy from one you have edited; edit it and it becomes
  yours, approval and all.
- **Azure binds a vote to the pull request, not to a commit.** A GitHub review
  carries the `commit_id` it was submitted against; an Azure reviewer vote does
  not. The Azure template treats an approving vote as approval of
  `System.PullRequest.SourceCommitId`, which is only true with the branch policy
  *"Reset code reviewer votes when there are new changes"* enabled. It prints
  that requirement on every run. Azure also needs the build service to have
  pull-request read access and `System.AccessToken` available — it is the only
  shipped Azure template that calls a platform API.

**It fails closed.** Unlike every other opt-in gate, an unconfigured policy does
not make this one inert: a PR that sets an ADR to `Accepted` fails while
`governance/approval_policy.yaml` still holds the sentinel. An ADR cannot be
accepted in a repository that declares nobody able to accept it. A fresh install
still stays green, because a PR that changes no ADR is untouched.

`govkit validate` covers the half CI cannot: it proves the policy is well-formed
and names a real approver, and reports ADRs claiming `Accepted` with no approval
record. It can never prove an approval happened — the working tree holds no
reviews.

### Prediction-only (plan.md scores, not actuals)

| Check | Pipeline | What it does | How to close the gap |
|---|---|---|---|
| FIRST scores | eval-gate | Reads a forecast the authoring agent wrote. **Advisory** — see `EVIDENCE_CONTRACT.md` | Largely closed: `evidence-gate` measures Working and Fast. Emit a test report from your test run |
| Virtue scores | eval-gate | Reads a forecast the authoring agent wrote. **Advisory** | Partly closed: Working is measured. Duplication, complexity and coverage remain unmeasured and report INCONCLUSIVE |
| Accessibility | ui-eval-gate | Checks predicted axe violations == 0 | Already partially enforced — Playwright axe scans run. Ensure `continue-on-error` is false. |

### Stubbed (require team configuration)

| Check | Pipeline | What to configure |
|---|---|---|
| Contract backward compatibility | quality-gate | Wire up a schema diff tool (e.g., `json-schema-diff-validator`) |
| LLM eval suite | eval-gate | Wire up your eval runner (e.g., DeepEval, Langfuse, custom script) |
| LLM regression check | eval-gate | Compare eval results against stored baselines |
| Bundle size budget | ui-quality-gate | Set a size threshold and change `continue-on-error` to `false` |

---

## Not Enforced by CI (agent-side governance only)

These governance rules are communicated to agents via CLAUDE.md / copilot-instructions but have no CI verification:

| Rule | Why no CI gate | Recommendation |
|---|---|---|
| Gherkin scenarios must map to tests | No test coverage gate | Add a job that cross-references `@nfr-*` tags with test files |

---

## Repository Scope Validation

**File:** `repo-scope-check.yml` (GitHub: `ci/github/repo-scope-check.yml`, Azure: `ci/azure/repo-scope-check.yml`)

**Purpose:** Validates that features declaring cross-repository scope explicitly list this repository as owner. Prevents agents from implementing features in the wrong repository.

**When to use:** Every project should enable this check. It ensures team members don't accidentally write code that belongs in another repository.

**How to enable:**

1. Copy `ci/github/repo-scope-check.yml` to `.github/workflows/repo-scope-check.yml` (GitHub)
   OR add it to your Azure Pipelines definition
2. Set the `REPO_OWNER` variable to your repository's name
   - Examples: `auth-service`, `api-gateway`, `frontend-app`, `client-sdk`
3. Commit and push
4. The job runs on every PR that modifies `features/*/nfrs.md`

**What it checks:**

- ✅ "Repository Scope" section exists in `nfrs.md`
- ✅ Section has a checked box: `[x] This repository only` OR `[x] Multiple repositories`
- ✅ For multi-repo features: this repo is listed in the "Multi-Repository Details" table
- ❌ Fails if any feature is missing repo scope or doesn't list this repo as owner

**Typical failures and fixes:**

| Error | Fix |
|---|---|
| Missing "## Repository Scope" section | Add the section to the NFR template in progress |
| No checked box | Check either "This repository only" or "Multiple repositories" |
| "Multi-repo but does not list <repo> as owner" | Add your repo to the ownership table |

See: `docs/REPO_SCOPE_ANALYSIS_GUIDANCE.md` for complete repo scope semantics.

---

## Architecture Experiment Evidence

**Job/stage:** `architecture-experiments` in `quality-gate.yml` (GitHub job and
Azure stage `ArchitectureExperiments`)

The job runs only when a feature outside `starter_*` declares
`features/<feature>/experiments.yaml` or a `preflight_outcome` block in
`architecture_preflight.md`. It then installs the pinned GovKit and runs
`govkit validate --target . --only experiments`.

- **Fails the job:**
  - an invalid or contradictory record;
  - a preflight that relies on stale evidence;
  - a preflight that relies on an experiment that did not pass or was not
    adopted.
- **Warns without failing:** experiments that are planned, running or
  undecided; preflights that still say `experiment-required`, `adr-required`
  or `blocked`; and evidence that cannot be verified. This lets
  experimentation pull requests merge.
- **Feature completion:** run `govkit validate --target . --strict` before
  declaring a feature complete. With `--strict`, outstanding or unverifiable
  experiment evidence also fails.

The data and Next.js gates already run `govkit validate`, so they apply the
same checks to features that declare these records. A passing job means the
records are consistent and current. It does not show that experiments ran or
that the design conforms to an architecture. See
[`docs/ARCHITECTURE_EXPERIMENTS.md`](../docs/ARCHITECTURE_EXPERIMENTS.md).

---

## Scoping `govkit validate` in your own pipeline

The bundled gate templates run `govkit validate` without these options, and
this release does not change them. A project whose older features fail checks
that were added later can adopt the options in its own pipeline:

```bash
govkit validate --target . --strict \
  --known-failures known-failures.json \
  --known-failures-digest "$KNOWN_FAILURES_SHA256"
```

- **`--known-failures`** names a reviewed record of failures accepted as
  existing. Only failures outside the record fail the job.
- **`--strict`** also fails the job when a recorded failure now passes, so the
  record has to shrink as features are repaired.
- **`--known-failures-digest`** fails the job when the record's bytes differ
  from the reviewed ones. Keep the value in a protected CI variable. A record
  inside the repository can otherwise be edited by the change it checks.
- **`--feature <name>`** narrows a run to named features. Repository-level
  checks (extensions, fix records, approval policy) still run.

GovKit never writes or accepts the record; create it with
`--print-known-failures`, review it and commit it yourself. A passing job means
the artifacts are consistent apart from the recorded failures. It is not
review or approval. See
[`docs/KNOWN_FAILURES.md`](../docs/KNOWN_FAILURES.md).

---

## Data Common Gate

**File:** `data-common-gate.yml` (GitHub: `ci/github/data-common-gate.yml`, Azure: `ci/azure/data-common-gate.yml`)

**Purpose:** Runs conservative static governance checks for data projects:

- `govkit validate --target .`
- `architecture_preflight.md` exists before `plan.md`
- non-starter features have `acceptance.feature` scenarios
- `features/*/nfrs.md` has no `TBD`
- PII policy artifacts exist:
  - `docs/data/architecture/PII_HANDLING_CONTRACT.md`
  - `docs/data/architecture/PII_HANDLING.md`

**Boundary:** This gate does not query warehouses, call Databricks workspaces,
deploy bundles, run jobs, execute pipelines, or require cloud credentials.
Those checks belong in opt-in stack-specific gates.

---

## dbt Gate

**File:** `dbt-gate.yml` (GitHub: `ci/github/dbt-gate.yml`, Azure: `ci/azure/dbt-gate.yml`)

**Purpose:** Runs conservative `python-dbt` stack checks:

- install dbt dependencies declared by the project
- `dbt deps`
- `dbt parse`
- `dbt compile`
- `sqlfluff lint` when SQLFluff is configured
- static model YAML checks for model descriptions, column descriptions,
  `unique` + `not_null` primary-key tests, and PII metadata

**Boundary:** This gate documents but does not enable `dbt test --select
state:modified+`, `dbt source freshness`, warehouse-backed model builds, or
warehouse-backed data-quality execution. Enable those only after CI profiles,
secrets, isolated schemas, and cost controls are configured.

---

## Databricks Gate

**File:** `databricks-gate.yml` (GitHub: `ci/github/databricks-gate.yml`, Azure: `ci/azure/databricks-gate.yml`)

**Purpose:** Runs conservative `databricks-lakehouse` stack checks:

- detect Databricks Asset Bundle files such as `databricks.yml`
- run `databricks bundle validate` only when the Databricks CLI and auth are configured
- scan Databricks configs, notebooks, pipelines, and source for hardcoded
  workspace URLs, tokens, secrets, and personal workspace paths
- warn on missing catalog/schema placeholders and PII metadata gaps
- run `pytest` for pure transformation modules when tests are configured

**Boundary:** This gate documents but does not enable `databricks bundle deploy
--target dev`, `databricks jobs run-now`, `databricks pipelines start-update`,
or Databricks SQL warehouse data-quality checks. Enable those only after CI has
a safe workspace identity, target catalog/schema, secret management, compute
policy, and cost controls.

---

## Pipeline Structure

### Backend

```
l3-quality-gate.yml       → commit format, SonarQube, Snyk
boundary-gate-python.yml  → import-linter boundaries (python-fastapi only)
quality-gate.yml          → schema validation, contract compatibility, artifacts
eval-gate.yml             → FIRST/Virtue prediction check, LLM eval suite
```

### UI

```
ui-quality-gate.yml → schema validation, lint, type-check, accessibility, bundle size
ui-eval-gate.yml    → FIRST prediction check, accessibility prediction, E2E
```

---

## Required Secrets

| Secret | Used by | Required? |
|---|---|---|
| `SONAR_TOKEN` | quality-gate (SonarQube) | Only if using SonarQube |
| `SONAR_HOST_URL` | quality-gate (SonarQube) | Only if using SonarQube |
| `SNYK_TOKEN` | quality-gate (Snyk) | Only if using Snyk |
| `ANTHROPIC_API_KEY` | eval-gate (LLM eval) | Only if features use `mode: llm` |

If your team doesn't use SonarQube or Snyk, remove or skip those jobs rather than letting them fail.

### Workflow permissions

`adr-approval-gate.yml` is the only shipped workflow that declares a
`permissions:` block. It reads the pull request's reviews, which the default
`GITHUB_TOKEN` can do with `pull-requests: read`; declaring the block at all
drops every other scope to none, so `contents: read` is restated for checkout.
No secret is required — team-slug lookups would need `read:org` and a PAT, which
is why the policy names logins rather than teams.

On Azure DevOps the equivalent is `System.AccessToken`: leave *"Allow scripts to
access the OAuth token"* enabled and give the build service read access to pull
requests. Without the token the gate fails closed rather than passing blind.

## Shared gate catalog

`govkit pipeline catalog` provides the new read-only provider-neutral contract;
see [gate catalogs](../docs/GATE_CATALOG.md). Bundled legacy CI selection now lives
once in `governance/ci/legacy-selection.json`, referenced by all three agent
manifests. The templates and legacy install selections documented above are
preserved. [Protected pipeline generation](../docs/PIPELINE_GENERATION.md) supplies
reusable GitHub/Azure entry points over caller-prepared inputs. [Provider admission and evidence](../docs/PROVIDER_EVIDENCE.md) add paired PR
context checks, explicit maintenance inputs and opt-in publication examples. The
publication files are caller snippets, not automatically installed workflows.
Catalog or generated-file presence alone does not prove enforcement.
