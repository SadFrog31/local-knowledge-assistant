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

**Qwen found more supported quotes but never abstained.** On the same [60 SQuAD questions](eval/application-v1-ollama/README.md), local Qwen 3.5 9B raised supported quotes from 20/48 to 27/60 and mean token F1 from 0.182 to 0.230. Correct abstentions fell from 8/30 to 0/30. I kept the lexical default under the [predeclared criteria](eval/application-v1/protocol.md).

The [Docker demo over loopback HTTP](eval/application-v1-http/README.md) completed 200 requests at concurrency four with zero errors and **9.03 ms p95 latency**. This short run used three repeated queries and the lexical selector. [In-process measurements](eval/application-v1/load.json) are separate.

**AND remains the default.** On [18 fresh synthetic questions](eval/lexical-v2/report.json), switching to OR raised top-three hits from **6/12 to 11/12**. It also returned passages for **4/6 unsupported questions**, up from zero. The [earlier 15-question comparison](eval/lexical/report.md) showed the same trade-off.

Run `python -m local_knowledge_assistant.benchmark` in the activated environment to replay the [reading room experiment](eval/lexical-v2/protocol.md).

## Limits

Both selectors used OR retrieval in the application evaluation. Every quote matched its source lines, but neither selector produced an exact answer match on the 30 answerable questions. Whole sentences often contain extra words. Use this service on a trusted local machine.

The [earlier embedding study](docs/evaluation.md) found relevant passages for 80/80 answerable questions versus 52/80 for strict AND. That study did not test OR. Embeddings also returned matches for all 20 unsupported questions. These scores measure retrieval alone.

The index stores plaintext. [Review your files and permissions](docs/security.md#local-storage) before indexing. Use `lka index PATH --show-skips` to inspect exclusions.

## Design decisions

- **Traceable answers.** SQLite FTS5 ranks passages with BM25. A lexical rule or local Ollama selects line numbers, then Python checks the range and reads the quote from the index. [Follow one citation](docs/walkthrough.md).
- **Skip unnecessary inference.** An empty search triggers abstention without calling a model.
- **Validate before streaming.** The API reports retrieval and model progress first. Only checked source text can appear in the answer stream. [Request and error contract](docs/api.md#request-contract).
- **Explicit local transport.** Direct HTTP uses loopback. Set `LKA_OLLAMA_TRANSPORT=wsl` for Windows curl. [Setup and verification](docs/development.md).
