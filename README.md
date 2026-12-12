# Local Knowledge Assistant

A local-first retrieval-augmented generation (RAG) project for answering questions about Markdown documents and Python source code with verifiable citations.

**M1 complete.** The CLI indexes local Markdown and Python and returns ranked source passages. Answer generation and citation validation are planned for M2.

## Quick start

From the repository root on Ubuntu with uv, Python 3.12+ and SQLite FTS5, run

```bash
uv sync --locked
uv run lka index tests/fixtures
uv run lka search "cache invalidation"
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

The synthetic demo indexed four files into eight passages. The intentional syntax error in `broken.py` produces a warning on first indexing. The search returned `guide/cache.md` lines 3–5. Repeating the index command left all four files unchanged. Ten tests and both Ruff checks passed.

The default database is `indexes/lka.sqlite`. Use a separate database per corpus with `uv run lka --db indexes/other.sqlite index PATH` and the same `--db` before `search`. Rerun indexing after edits. Search prints a JSON object containing a per-request `query_id`, retrieval `config` and up to ten ranked `hits` with passage text, relative path, inclusive lines, IDs, file hashes, Git metadata and BM25 scores.

## Current architecture

The indexer walks one root, filters files, hashes their bytes and splits changed files at Markdown headings or top-level Python definitions. Heading-free Markdown and malformed Python remain searchable as whole files. SQLite commits additions, replacements and removals together. FTS5 ranks passages containing all query terms.

## Roadmap

| Milestone | Outcome | Status |
| --- | --- | --- |
| M0 | Confirm runtime, design, evaluation format, and acceptance criteria | Complete |
| M1 | CLI ingestion and incremental SQLite FTS5 search | Complete |
| M2 | Local answering with validated citations and abstention | Planned |
| M3 | Compare keyword and embedding retrieval on a fixed evaluation split | Planned |
| M4 | Reproducible demo, verification instructions, and measured report | Planned |

## Documentation

- [Technical specification](docs/project.md)
- [Development environment](docs/development.md)
- [Evaluation protocol and results status](docs/evaluation.md)
- [Current handoff](docs/status.md)
- [Codex instructions](AGENTS.md)
- [Reusable task prompts](docs/prompts.md)

## Limitations

M1 targets small UTF-8 corpora on Linux/WSL. It skips symlinks and uses explicit filename and binary filters independent of Git. These filters cannot identify every secret. Choose a reviewed corpus and protect the plaintext database and search output. See [development notes](docs/development.md) for parsing and revision rules.

No model is required. Direct WSL access to Windows Ollama remains unresolved. Fixture checks establish functional behavior only. Retrieval quality and performance benchmarks are pending.
