# Development environment

## Current commands

Run from the repository root after `uv sync --locked`. Sections after
"Verified setup" are the milestone record and describe earlier states.

| Task | Command |
| --- | --- |
| All offline checks | `bash verify.sh` |
| Tests only | `.venv/bin/python -m pytest -q` (put `.venv/bin` on PATH for CLI tests) |
| Lint and format | `.venv/bin/ruff check . && .venv/bin/ruff format --check .` |
| Index and search | `uv run lka --db /tmp/x.sqlite index tests/fixtures`, then `uv run lka --db /tmp/x.sqlite search "cache invalidation"` |
| Ask without a model | `uv run lka --db /tmp/x.sqlite ask --backend lexical "Discard expired entries"` |
| API and container | [API guide](api.md#checks) |
| Optional Qdrant | `docker compose --profile vector up -d qdrant`; real-store test: `LKA_QDRANT_TEST=1 .venv/bin/python -m pytest -q tests/test_vectorstore.py -k real` |
| Vector store results | `LKA_OLLAMA_TRANSPORT=wsl python -m local_knowledge_assistant.benchmark --embeddings --store qdrant`; `python -m local_knowledge_assistant.scale --sizes 10000 100000 500000` ([details](../eval/vector-store-v1/README.md)) |
| Evaluations | [Evaluation index](../eval/README.md) |

## Current verification

Use a full Git checkout for `bash verify.sh`. It extracts the source from
4e36963 into a temporary directory to check the original lexical JSON
byte for byte. Current code must reproduce its rankings and all headers
except the source digest. The new benchmark has its own frozen inputs and
exact report check. For the historical embedding study use the original
source at 181b32a. Current source deliberately fails its held-run hash check.

The Windows transport notes below describe `LKA_OLLAMA_TRANSPORT=wsl`.
Direct loopback HTTP is now the default.


## Verified setup

Ubuntu 24.04.4 on WSL2, Python 3.12.3, SQLite 3.45.1 with FTS5, Git 2.43.0 and uv 0.11.29. The CLI uses POSIX directory descriptors for discovery. The application adds FastAPI, Uvicorn and HTTPX from the lock file. Run from the repository root with uv installed.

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
- Files are read into memory. Git blob lookups run per file. There is no full Markdown parser, secret scanner, filesystem watcher or incremental background service.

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
- JSON includes answer, citations, abstained and model metadata. No evidence yields not found and null model. Provider or validation errors yield a null answer with `abstained` false and exit 1. Metadata includes tag, elapsed milliseconds, token counts when available, provider charge and error code. The CLI writes no trace files. Protect output and the plaintext index.
- The full offline suite passed 30 tests plus both Ruff checks using the commands above. Mocked cases cover malformed responses, timeout, unavailable models, abstention, injection and invalid citations. The live smoke test is separate.

## M3 evaluation

Run from the repository root. The offline baseline needs no model. Both full comparisons need Windows interop and local Ollama. On this host the sandbox blocked interop and GPU inspection, so the live commands ran outside it. Check installed tags with the M2 command above. With explicit download approval we installed the embedding model using the command below. Skip the pull if already installed. A later tag may point to a different digest and will fail validation.

```bash
nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv
OLLAMA_HOST=http://127.0.0.1:11434 ollama.exe pull nomic-embed-text:latest
uv run lka evaluate dev --baseline-only > /tmp/lka-base.json
uv run lka evaluate dev > /tmp/lka-dev.json
```

The evaluator uses temporary indexes independent of the CLI database. It embeds batches of up to 16 passages, caches float32 BLOBs by model digest and prefixed content hash, and drops obsolete keys on preparation. Each benchmark starts with an empty cache. Vectors are normalized again after loading. Query scoring scans the in-memory matrix by cosine similarity, with ties in path, start and ID order. The model receives text only, without paths, and truncation is disabled. Local GGUF checks bracket the run. Keep Ollama tags stable during evaluation.

The checked-in freeze was extracted from the successful development report before held-out scoring. The evaluator checks Python, SQLite, Ollama, model digest, dataset, gates, prefixes and package source hashes. Use the original revision and matching environment to reproduce it. Do not overwrite the freeze to accommodate later code changes. The JSON reports include timings, ranked passage IDs, scores, per-call metadata and failure codes. The summary script retains category metrics, ranks and aggregate query costs without ranked candidate lists.

```bash
uv run lka evaluate held > /tmp/lka-held.json
python3 eval/summarize.py < /tmp/lka-dev.json > eval/results/dev.json
python3 eval/summarize.py < /tmp/lka-held.json > eval/results/held.json
```

The last two commands reproduce the report export and overwrite the checked-in measurements. Redirect to temporary files for comparison. See [evaluation](evaluation.md) for scores and limitations.

## M4 reproduction record

Follow the [README demo](usage.md#run-the-offline-demo) from a checkout containing the M3 and M4 files. Run in the Linux filesystem with a fresh virtual environment and empty index directory. Use `umask 077` first. The [security review](security.md) covers existing databases. For cached offline installation we verified `uv sync --offline --locked` and also ran the README sequence with `UV_OFFLINE=1` and a populated uv cache. No model is needed for the offline tests.

At verification time HEAD was M2, `55f848458fb6e2930f81cda968ae7056a9a46d3a`. A clean local clone verified fixture indexing and Markdown search with dirty=0 and committed=1. The fixture tree was `6cb26905efbe96e143f3b1b67273ef5096da68fd`. The current delivery also included pending files, so we exported them through a temporary Git index using `git checkout-index` into an empty directory without .git, .venv or indexes. Git fields in that export were null. A clone of M2 alone cannot reproduce M3 or M4.

The full export reproduced the README search ranges, repeat indexing and missing-evidence output. All 46 tests and both Ruff checks passed. The offline dev run reproduced 65% Recall@3. Tests recompute aggregate recall and MRR from both saved reports. We verified all package source hashes against [the freeze](../eval/freeze.json). M4 reused the original M3 measurements without another held-out run. The [manifest](../eval/v1/manifest.json) pins both corpus snapshots and case revisions.

A separate live check in the isolated export used `uv run --offline lka ask "How does cache invalidation work?"` with Windows interop. Here offline applies to uv package access. Local Ollama 0.40.22 served qwen3.5:9b Q4_K_M (observed digest `56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90`). The configuration uses temperature 0, thinking disabled, context 4096 and at most 96 generated tokens with structured JSON output. The answer cited line 4, with 107 prompt tokens, 20 output tokens, 5,028.04 ms and USD 0 provider charge. This is one smoke test. See [runtime and overhead](evaluation.md#runtime-and-overhead) for the machine and embedding measurements.

## Decorator regression

Run `uv run --offline --locked pytest -q` with a warm cache. The form-feed case in tests/test_index.py verifies that a valid decorated definition remains searchable with its original physical line numbers. The v1 source hashes belong to 181b32a. Keep the freeze intact when checking the updated indexer.

## Lexical development replay

From the repository root after locked setup, run `bash verify.sh` for
lint, format, tests and byte comparisons. For a raw search use
`.venv/bin/lka --db /tmp/lexical.sqlite index eval/lexical/corpus` with
a fresh path, then `.venv/bin/lka --db /tmp/lexical.sqlite search --operator OR "ledger export format"`.
Run `.venv/bin/python -m local_knowledge_assistant.lexical "$(mktemp -d)" --time`
for both modes and descriptive latency. See the [rules](../eval/lexical/protocol.md).

## Application v1 verification

Use Python 3.12 and `uv sync --locked`. Run `bash verify.sh` for lint,
tests and the original replay checks. Validate Compose with
`docker compose config --quiet`. For a live container, use
`docker compose up --build --wait` and `python3 scripts/smoke_api.py`.
See [the evaluation report](../eval/application-v1/README.md) for the
separate public dataset and in-process timing conditions.

For a model-free check without Docker, run
`python -m local_knowledge_assistant.load --in-process --requests 200 --concurrency 4`
in the activated environment. This also passed in a temporary production
install using `uv sync --offline --locked --no-dev --no-editable --no-python-downloads`
with a populated cache. See [API checks](api.md#checks) for the separate loopback test.

## Local follow-up checks

After activating the locked environment, run `bash verify.sh` and
`python scripts/demo_quotes.py`. The [follow-up](../eval/application-v2/README.md)
lists the commands for the public dataset. In the restricted development
sandbox a temporary Python startup hook capped selector waits at 1 ms
because thread completion notifications stalled. It was applied only
during testing and measurement. Timing data from that run should not be
compared with the HTTP load study.
