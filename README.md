# Local Knowledge Assistant

Search Markdown and Python files through a local FastAPI service or CLI and stream answers you can trace to exact source lines.

![For a cache invalidation question, FTS5 found guide/cache.md lines 3–5. Ollama chose line 4 and Python quoted “Discard expired entries before reading.”](docs/media/overview.svg)

## Quick start

On Linux with Docker Compose v2, start the demo with a single command. It indexes a small corpus and selects quotes locally without downloading a model.

```bash
docker compose up --build
```

In another terminal, try a streamed request.

```bash
curl -N http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"Discard expired entries","stream":true}'
```

The [recorded response](eval/application-v1/demo.sse) quotes [line 4](eval/lexical/corpus/guide/cache.md#L4). See the [API guide](docs/api.md) for native WSL, real documents, optional Ollama and load testing, or try the [CLI](docs/usage.md).

## Results

**An accurate quote can still be a poor answer.** On [60 independently written SQuAD questions](eval/application-v1/README.md), the lexical selector returned 48 quotes. All 48 matched the cited lines, but only 20 contained a reference answer in the labeled document. It abstained on 8 of 30 unanswerable questions.

The [in-process load test](eval/application-v1/load.json) completed 200 requests at concurrency four with zero errors and an 8.18 ms p95. This measures a small lexical demo without a network or LLM.

**AND remains the default.** On [18 fresh synthetic questions](eval/lexical-v2/report.json), switching to OR raised top-three hits from **6/12 to 11/12**. It also returned passages for **4/6 unsupported questions**, up from zero. The [earlier 15-question comparison](eval/lexical/report.md) showed the same trade-off.

Run `python -m local_knowledge_assistant.benchmark` in the activated environment to replay the [reading room experiment](eval/lexical-v2/protocol.md).

## Limits

The application evaluation used OR retrieval and a deterministic line selector. [Token F1 was 0.182](eval/application-v1/held.json) on answerable questions. Whole sentences rarely match short gold spans exactly. A live Ollama comparison is still outstanding. Use this service on a trusted local machine.

The [earlier embedding study](docs/evaluation.md) found relevant passages for 80/80 answerable questions versus 52/80 for strict AND. That study did not test OR. Embeddings also returned matches for all 20 unsupported questions. These scores measure retrieval alone.

The index stores plaintext. [Review your files and permissions](docs/security.md#local-storage) before indexing. Use `lka index PATH --show-skips` to inspect exclusions.

## Design decisions

- **Traceable answers.** SQLite FTS5 ranks passages with BM25. A lexical rule or local Ollama selects line numbers, then Python checks the range and reads the quote from the index. [Follow one citation](docs/walkthrough.md).
- **Skip unnecessary inference.** An empty search triggers abstention without calling a model.
- **Validate before streaming.** The API reports retrieval and model progress first. Only checked source text can appear in the answer stream. [Request and error contract](docs/api.md#request-contract).
- **Explicit local transport.** Direct HTTP uses loopback. Set `LKA_OLLAMA_TRANSPORT=wsl` for Windows curl. [Setup and verification](docs/development.md).
