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

## M2 local answering

Verified on WSL2 with Windows Ollama 0.40.22 and an RTX 3060 with 12,288 MiB VRAM. Windows curl reached the existing loopback listener through WSL interop. Direct WSL HTTP failed in M0. No listener or firewall change is needed for this approach.

```bash
curl.exe -q --noproxy '*' -fsS --max-time 5 http://127.0.0.1:11434/api/tags
uv run lka index tests/fixtures
uv run lka ask "How does cache invalidation work?"
echo 'unicorns' | uv run lka ask -
```

The tags endpoint reported Q4_K_M for both qwen3.5:9b and qwen-concise:latest. The adapter fixes the endpoint and model in `ollama.py`. It checks for the installed qwen3.5:9b GGUF tag, rejects remote metadata and never requests a pull. It invokes `/mnt/c/Windows/System32/curl.exe` without a shell, disables curl configuration and proxies, and sends JSON through stdin. Timeouts are 5 seconds for discovery and 120 seconds for chat. A sandbox blocking interop can cause request_failed.

An initial standalone generation probe timed out after 90 seconds. With the model loaded, the live CLI returned “Discard expired entries before reading.” from guide/cache.md line 4. One call took 32,094.44 ms including discovery and validation, with 107 prompt tokens and 20 output tokens reported by Ollama. The local provider charge was USD 0. Compute still consumes power. This single observation is not a benchmark. The unicorns query returned not found without a model call.

### Answer contract and limits

- Questions accept up to 512 UTF-8 bytes. Use `ask -` with stdin for sensitive input to avoid shell history and process arguments.
- Ask removes common English question words before FTS5 AND retrieval. Search retains its original behavior. Up to three results contribute consecutive complete lines within a shared 4,000-byte budget including a per-line allowance. Long lines or later evidence may be omitted.
- The model selects one contiguous range or abstains. The application rejects invented source labels, malformed selections and ranges outside supplied lines. It reconstructs the excerpt and citation from indexed data. Treat excerpts as untrusted text. An irrelevant or malicious line may still be selected.
- JSON includes answer, citations, abstained and model metadata. No evidence yields not found and null model. Provider or validation errors yield a null answer and exit 1. Metadata includes tag, elapsed milliseconds, token counts when available, provider charge and error code. The CLI writes no trace files. Protect output and the plaintext index.
- The full offline suite passed 30 tests plus both Ruff checks using the commands above. Mocked cases cover malformed responses, timeout, unavailable models, abstention, injection and invalid citations. The live smoke test is separate.
