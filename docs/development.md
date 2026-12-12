# Development environment

## Verified setup

Ubuntu 24.04.4 on WSL2, Python 3.12.3, SQLite 3.45.1 with FTS5, Git 2.43.0 and uv 0.11.29. The package uses the Python standard library at runtime and POSIX directory descriptors for discovery. Run from the repository root with uv installed.

```bash
uv sync --locked
uv run lka index tests/fixtures
uv run lka search "cache invalidation"
uv run lka index tests/fixtures
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

The lockfile pins pytest 9.2.0 and Ruff 0.17.7. In a sandbox with a read-only home cache, we used `export UV_CACHE_DIR=.cache/uv` for verification. Run `uv run ruff format .` to apply formatting. Ruff excludes the synthetic corpus because it includes deliberately invalid Python.

## M1 verification

| Check | Observed |
| --- | --- |
| First index | 4 changed, 0 unchanged, 0 removed, 8 passages |
| Search | One match in guide/cache.md, lines 3–5 |
| Repeat | 0 changed, 4 unchanged, 0 removed, 8 passages |
| pytest | 10 passed |
| Ruff lint and format | Both passed |

Tests copy fixtures to temporary directories. They check exact source slices, deterministic rebuilds, ranking ties, exclusions, Git provenance, modification, deletion and rename. A SQLite trigger aborts deletion after an earlier replacement. The test verifies the previous passages and search results, then retries successfully.

## Index and search behavior

- Each database belongs to one resolved directory. The default is `indexes/lka.sqlite` relative to the working directory. Supply `--db PATH` before either subcommand to override it. Keep databases outside the input tree and version control.
- Discovery visits sorted filenames before sorted child directories, depth first. Symlinks in the root path are rejected. Child links and special files are skipped. Only regular UTF-8 .md and .py files qualify. Hidden names, common generated directories, secret-like names, invalid UTF-8 and most ASCII control characters trigger exclusions in `discovery.py`. Git ignore rules do not govern indexing. Review inputs because ordinary filenames can still contain secrets.
- Markdown splits at ATX headings outside simple fenced blocks. Preambles and heading-free documents are retained. Python splits at top-level classes and functions including decorators. AST syntax errors produce a warning on changed files and a whole-file fallback. Blank chunks are omitted. An initial UTF-8 byte order mark is stripped and newlines normalize to LF. Multiline decorators start at the opening @. The first index run on an aecc97b database transactionally rebuilds passages to apply these rules. Lines are one-based and inclusive.
- SHA-256 covers raw file bytes. Passage IDs hash the UTF-8 Python default JSON array of relative POSIX path, file digest, start and end. Edits invalidate all IDs for that file. Renames count as removal and addition. Each scan rehashes inputs and replaces changed passages in one SQLite transaction. Avoid concurrent corpus edits during a scan.
- Git metadata captures HEAD and repository-wide dirty state at scan start. A separate committed flag compares each file's bytes to its HEAD blob, including when a file is ignored or untracked. Only a matching blob supports citing the commit for that file. Unavailable Git or HEAD yields null revision fields. Use trusted Git configuration.
- Search opens the database read-only. Whitespace-separated terms are quoted and joined with AND using FTS5 tokenization. Lower BM25 scores rank first, with ties ordered by path, start and ID. Results are limited to ten. The CLI returns an object with a random UUID per request (`query_id`), retrieval settings (`config`) and ranked passages (`hits`). Consumers of the original bare array should read `hits`, which is empty for no matches.
- Files are read into memory. Git blob lookups run per file. There is no full Markdown parser, secret scanner, filesystem watcher or retrieval benchmark.

## Local inference remains pending

M0 verified an RTX 3060 with 12,288 MiB VRAM and Windows Ollama 0.40.22 listing `qwen-concise:latest` and `qwen3.5:9b`. Windows loopback responded on port 11434. WSL localhost failed and the Windows gateway timed out. No networking changes or inference calls were made for M1.
