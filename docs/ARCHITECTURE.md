# Architecture

`src/posiblo/cli.py` handles input and operations behind the repository skill. `pipeline.py` runs Stage 1 over the validated inputs and Stage 2 only over eligible rows. A run lock protects checkpoint and workbook operations. Stage 2 processes bounded batches with configurable concurrency.

The crawler retrieves public HTTP(S) pages, checks robots and redirects, resolves and pins the checked address when opening a connection, and preserves the hostname for TLS validation. Same-site page selection prioritizes customer workflows and technology. For thin pages, Playwright fulfills eligible requests through the same HTTP policy. Research extraction produces timestamped sources, excerpts, contact candidates and indicative technology tags. Codex's optional built-in web search only discovers URLs. Python must fetch a sufficient page before its ID can support a claim.

`codex_engine.py` isolates the subprocess in an ephemeral directory with read-only permissions and no approvals. Markdown prompt files supply product rules, and a separate serialized section contains untrusted research data. JSON Schema and Pydantic enforce response shapes. Python verifies citations, opportunity structure, contact provenance, score arithmetic and outreach gates. A separate Codex pass evaluates claim and draft meaning against the collected sources. Python writes only accepted results.

SQLite stores versioned result snapshots, inputs, aliases, sources, contacts, opportunity evidence relationships, scores, errors and checkpoints. Collected evidence is saved before AI validation. Accepted results and checkpoint completion are committed together. The Excel writer reads results attached to the run, including older immutable results reused by that run. Reports can be regenerated after an interruption, and partial reports can show collected evidence without publishing a score.

Paths at a glance

| Path | Responsibility |
| --- | --- |
| `src/posiblo/` | CLI, pipeline, public research, Codex, validation, scores, SQLite, Excel |
| `knowledge/`, `prompts/` | Business policy and reusable reasoning instructions |
| `config/`, `schemas/` | Validated YAML and checked-in JSON Schema contracts |
| `tests/` | Automated unit, integration, end-to-end and historical fixture tests |
| `.agents/skills/lead-pipeline/` | Codex command routing |
| `input/`, `output/`, `database/`, `logs/` | Local input, reports, SQLite and diagnostics |
