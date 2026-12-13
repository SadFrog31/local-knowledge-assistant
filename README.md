# Local Knowledge Assistant

Search local Markdown and Python files and get a quote you can trace to the exact source lines.

![For a cache invalidation question, FTS5 found guide/cache.md lines 3–5. Ollama chose line 4 and Python quoted “Discard expired entries before reading.”](docs/media/overview.svg)

## Quick start

From the repository root on Linux or WSL, use Python 3.12 and uv. This search works without a model.

```bash
umask 077
uv sync --locked
source .venv/bin/activate
lka index tests/fixtures
lka search "cache invalidation"
```

Look for [lines 3–5](tests/fixtures/guide/cache.md#L3-L5). The syntax warning for `broken.py` is intentional. To reproduce the quote above, follow the [local Ollama example](docs/usage.md#ask-with-local-ollama).

## Results

**AND remains the default.** On [18 fresh synthetic questions](eval/lexical-v2/report.json), switching to OR raised top-three hits from **6/12 to 11/12**. It also returned passages for **4/6 unsupported questions**, up from zero. The [earlier 15-question comparison](eval/lexical/report.md) showed the same trade-off.

Run `python -m local_knowledge_assistant.benchmark` in the activated environment to replay the [reading room experiment](eval/lexical-v2/protocol.md).

## Limits

The [earlier embedding study](docs/evaluation.md) found relevant passages for 80/80 answerable questions versus 52/80 for strict AND. That study did not test OR. Embeddings also returned matches for all 20 unsupported questions. These scores measure retrieval alone.

The index stores plaintext. [Review your files and permissions](docs/security.md#local-storage) before indexing. Use `lka index PATH --show-skips` to inspect exclusions.

## Design decisions

- **Traceable answers.** SQLite FTS5 ranks passages with BM25. Ollama selects line numbers, then Python checks the range and reads the quote from the index. [Follow one citation](docs/walkthrough.md).
- **Skip unnecessary inference.** An empty search returns `not found` without calling a model.
- **Explicit local transport.** Direct HTTP uses loopback. Set `LKA_OLLAMA_TRANSPORT=wsl` for Windows curl. [Setup and verification](docs/development.md).
