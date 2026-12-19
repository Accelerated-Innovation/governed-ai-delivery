# Install and author extensions

Use [capability packs](CAPABILITY_PACKS.md) to install skills from an accepted profile. The `extension add` command below copies an extension into your repository and uses the legacy marker to select a native agent directory.

## Extension directory

Govkit ships **optional extension packs** that layer additional architecture contracts on top of the core kit — including `llm-application`, `skill-oriented-agent-architecture`, `vision-inference`, and the third-party `otter-skills`. Add one with `govkit extension add`, or drop the folder in by hand; either way the folder under `extensions/<id>/` in your project *is* the install.

### How to add an extension

The quickest path is the bundled-pack command:

```bash
govkit extension list                              # see what's bundled
govkit extension add llm-application --target .    # provider-neutral LLM contracts
govkit extension add vision-inference --target .   # copy it into extensions/vision-inference/
govkit extension add skill-oriented-agent-architecture --target .
govkit extension add otter-skills --target .       # third-party software-craft skills
```

`add` copies the pack into your project's `extensions/<id>/` and validates it in place. It **warns but proceeds** if the pack's `supported_levels` / `supported_project_types` don't match your `.govkit` marker, or if a core contract it `extends` isn't installed yet (e.g. a generative pack's L5 contracts in a non-L5 project). Pass `--force` to overwrite an existing folder.

**Or fetch a pack from any git repository** whose root carries a govkit `manifest.yaml`:

```bash
govkit extension add --from-git https://github.com/someone/their-pack --target .
govkit extension add --from-git https://github.com/someone/their-pack --ref <sha> --target .
```

This fetch requires the explicit `--from-git` opt-in; `apply` and bundled-pack installation stay offline. [Release metadata refresh](MAINTENANCE_INVENTORY.md#explicit-metadata-refresh) is a separate, policy-approved data lookup that does not install code. Explicitly executed project/pack checks are unsandboxed and may also contact services. The resolved commit is recorded in the installed manifest's `origin.upstream_ref`, and the fetched copy under `extensions/<id>/` is what you commit — so your project holds the pin, teammates and CI never re-fetch, and pulling upstream updates later (`--from-git ... --force`) lands as an ordinary reviewable diff in your repo.

### Packs that carry agent skills

A pack may declare `skills` in its manifest — agent skill directories that `extension add` installs into the applied agent's skills dir (`.claude/skills/`, `.agents/skills/`, or `.github/skills/`, per your marker). The bundled `otter-skills` pack works this way: seven software-craft skills (unit testing, atomic commits, story splitting, naming, legacy-code safety, refactoring review) vendored from the open-source [tottinge/otter-skills](https://github.com/tottinge/otter-skills) repository at a pinned commit, installing as `otter-<skill>`. A skill directory that already exists is **skipped, never overwritten** — refresh to the bundled version with `--force`. The upstream Apache-2.0 LICENSE and NOTICE travel with the pack; see [extensions/otter-skills/README.md](../extensions/otter-skills/README.md) for provenance.

**Or add one by hand** — the folder *is* the install, so you can vendor any extension, including ones not bundled with govkit:

1. **Create the folder** at your project root — a sibling of `docs/`, `governance/`, and `features/`:

   ```text
   <project>/
   ├── docs/
   ├── governance/
   ├── features/
   ├── extensions/
   │   └── <extension-id>/
   │       ├── manifest.yaml
   │       ├── README.md
   │       ├── docs/
   │       └── governance/
   └── .govkit
   ```

2. **Drop in the extension's files.** Copy or vendor the folder into `extensions/<id>/`; all manifest paths are relative to it.

3. **Re-run `govkit apply`** (or `govkit doctor`). It scans `extensions/*/manifest.yaml` and reports each extension it discovers.

4. **Validate it.** `govkit validate` and `govkit doctor` (checks D013/D014) verify the manifest and flag any undeclared overlap with core contracts (see below).

When `extensions/` is absent, govkit behaves exactly as it does without extensions — they are entirely optional.

See `extensions/llm-application/`, `extensions/skill-oriented-agent-architecture/`, and `extensions/vision-inference/` in this repository for complete reference examples. Install both `llm-application` and `skill-oriented-agent-architecture` for an agentic system that invokes language models.

### Authoring an extension

Each extension is self-describing: it declares its own `id`, `version`, `contract_sets`, `capabilities`, and agent guidance in its manifest. Govkit needs no per-extension code.

**Minimal manifest (`extensions/<id>/manifest.yaml`):**

```yaml
id: my-extension
name: My Extension
version: 0.1.0
extension_type: architecture
contract_sets:
  - id: my_contracts
    description: ...
    paths:
      - docs/backend/architecture/MY_CONTRACT.md
    capabilities:
      - my-capability
```

The extension `id` must match its folder name and the pattern `^[a-z0-9][a-z0-9-]*$`. Every path listed in `contract_sets[].paths` (and `templates[].path`) must exist as a file under the extension folder — `govkit validate` reports missing or out-of-bounds paths.

#### Resolving overlap with project contracts

When an extension contract covers the same topic as a core GovKit contract or a contract from another installed extension, the manifest declares the relationship explicitly via `relates_to`:

```yaml
contract_sets:
  - id: my_contracts
    paths: [docs/backend/architecture/AGENT_EVALUATION_CONTRACT.md]
    relates_to:
      extends:    [extensions/llm-application/docs/backend/architecture/LLM_EVALUATION_CONTRACT.md] # both apply; stricter rule wins
      supersedes: [] # this set replaces the listed contract in scope (requires ADR)
```

- `relates_to.extends` — the extension layers additional constraints on top of the referenced project contract. The agent reads both and applies whichever is stricter on any specific point.
- `relates_to.supersedes` — the extension replaces the referenced project contract for rules in its scope. Requires an ADR in the consuming project.

**Undeclared overlap is detected.** `govkit validate` and `govkit doctor` run a filename-token heuristic: if an extension contract shares a topic token with a core contract under `docs/backend/architecture/` and `relates_to` does not declare the relationship, the validator emits a WARN (or FAIL under `--strict`) asking the extension author to declare the intent. This prevents silent drift when extension authors and core authors update the same topic area independently.

**Agent reading order at preflight time.** The architecture-preflight skill reads core contracts first, then extension contracts; it prefers extensions only when `supersedes` is declared. If an applicable extension and a core contract conflict and `relates_to` does not declare the relationship, the agent halts and requests either a manifest update or an ADR rather than silently picking one.
