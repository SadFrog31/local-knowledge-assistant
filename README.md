# Local Knowledge Assistant

A local-first retrieval-augmented generation (RAG) project for answering questions about Markdown documents and Python source code with verifiable citations.

**M2 complete.** Index Markdown and Python, search ranked passages and ask questions locally. Ollama selects source lines. The CLI validates the selection and returns the indexed text with a citation.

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

The synthetic demo indexed four files into eight passages. The intentional syntax error in `broken.py` produces a warning on first indexing. The search returned `guide/cache.md` lines 3–5. Repeating the index command left all four files unchanged. Thirty tests and both Ruff checks passed.

The default database is `indexes/lka.sqlite`. Use a separate database per corpus with `uv run lka --db indexes/other.sqlite index PATH` and the same `--db` before `search`. Rerun indexing after edits. Search prints a JSON object containing a per-request `query_id`, retrieval `config` and up to ten ranked `hits` with passage text, relative path, inclusive lines, IDs, file hashes, Git metadata and BM25 scores.

## Ask a question from WSL

With Windows interop enabled and `qwen3.5:9b` already installed in Windows Ollama, run the following after indexing the fixtures.

```bash
uv run lka ask "How does cache invalidation work?"
```

The live smoke test returned “Discard expired entries before reading.” with a citation to [guide/cache.md line 4](tests/fixtures/guide/cache.md#L4). Use `uv run lka ask -` to read a private question from standard input. Protect terminal output because it includes source text.

Missing evidence yields `not found`. A provider failure or invalid citation returns a null answer, an error code and exit status 1.

## Current architecture

The indexer walks one root, filters files, hashes their bytes and splits changed files at Markdown headings or top-level Python definitions. Heading-free Markdown and malformed Python remain searchable as whole files. SQLite commits additions, replacements and removals together. FTS5 ranks passages containing all query terms.

## Roadmap

| Milestone | Outcome | Status |
| --- | --- | --- |
| M0 | Confirm runtime, design, evaluation format, and acceptance criteria | Complete |
| M1 | CLI ingestion and incremental SQLite FTS5 search | Complete |
| M2 | Local answering with validated citations and abstention | Complete |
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

Index and search work offline without Ollama. Answering uses Windows curl over loopback. Strict keyword matching and limited context can miss evidence. A valid citation proves the excerpt came from the index. It does not establish relevance, truth or freshness. No retrieval quality or performance benchmark has been run.
