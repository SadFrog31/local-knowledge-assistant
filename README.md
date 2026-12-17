# Local Knowledge Assistant

A local search assistant for teams whose rules are spread across code and docs: ask a question and it returns the exact quote with its file and line number, or says it found too little evidence.

![The API quotes the cache rule from guide/cache.md line 4 and declines to identify a cache owner.](docs/media/demo.gif)

[Replay these two requests](scripts/demo_quotes.py) with `python scripts/demo_quotes.py` in the activated environment. The animation displays actual API responses with illustrative timing. Streaming sends chunks of a validated quote after selection finishes.

## Key results

- **Chose trustworthy declines over coverage, and measured the cost.** On 240 fresh SQuAD questions, the default (every search term must match) correctly declined 108 of 120 impossible questions but supported only 21 of 120 answerable ones. Matching any term raised support to 87 but cut correct declines to 35.
- **Kept a local LLM optional because it never declined.** On an earlier 60-question set, Qwen 3.5 9B selecting quotes supported 27 of 30 answerable questions (word matching: 20), but it answered all 30 impossible ones.
- **Added Qdrant behind a switch and checked that it changes nothing it shouldn't.** It returned the same top 10 as the in-process scan on every question in a small 12-passage test. In a synthetic scale study (one run, synthetic vectors), search stayed near 2.5 ms per query from 10k to 500k vectors, against 7.5 s for the pure-Python scan at 500k.

**Tech:** Python 3.12 · FastAPI + SSE · SQLite FTS5 · Ollama (optional) · Qdrant (optional) · Docker Compose · GitHub Actions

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

## Results in detail

**The default misses most answerable questions.** On [240 fresh SQuAD questions](eval/application-v2/README.md), requiring every search term (AND) returned 21 supported quotes out of 120 and correctly declined 108 of 120 impossible questions. Matching any term (OR) raised support to 87 but cut correct abstentions to 35. Neither hybrid search nor the extra evidence check met the replacement rule.

On the [earlier 60 questions](eval/application-v2/README.md#rechecking-the-original-headline), the default supported **8/30** and correctly declined **27/30**. With OR, word matching supported 20/30 and Qwen 3.5 9B supported 27/30. Qwen answered all 30 impossible questions.

**Optional Qdrant matches exact ranking.** Ranking the experimental embedding branch in a local Qdrant gave the same top 10 as the in-process scan on every [reading-room question](eval/vector-store-v1/README.md). With only 12 passages, this shows Qdrant gives the same ranking, not better quality. Dense ranking, in process or in Qdrant, still matches all 6 unsupported questions (AND matches none), so it costs abstention. In a [synthetic scale study](eval/vector-store-v1/README.md#synthetic-scale-study) (loopback HTTP, one run), HNSW search stayed near 2.5 ms per query from 10k to 500k vectors, with recall@10 of at least 0.999. The pure-Python exact scan took 7.5 s at 500k. The vectors are synthetic, not real embeddings.

[Development failure replay](eval/application-v2/README.md#development-failure-replay) · [Local HTTP load test](eval/application-v1-http/README.md) · [Synthetic retrieval comparison](eval/lexical-v2/report.json) · [How citations work](docs/media/overview.svg) · [All evaluations](eval/README.md)

## Limits

The original Qwen comparison used OR throughout. Every quote matched its source lines, but neither selector produced an exact answer match on the 30 answerable questions. Whole sentences often contain extra words. Use this service on a trusted local machine.

The [earlier embedding study](docs/evaluation.md) found relevant passages for 80/80 answerable questions versus 52/80 for strict AND. That study did not test OR. Embeddings also returned matches for all 20 unsupported questions. These scores measure retrieval alone.

The index stores plaintext. [Review your files and permissions](docs/security.md#local-storage) before indexing. Use `lka index PATH --show-skips` to inspect exclusions.

## Next steps for production

- **Scaling:** for shared use, move dense ranking to the Qdrant store (already wired) and run API replicas. Add authentication and encrypt the index first, because the service is built for one trusted machine.
- **Monitoring:** replay a fixed set of answerable and impossible questions on each change, and alert when the supported-quote or correct-decline rate drifts.
- **Cost:** the default selects quotes without any model, so it has no per-question model cost. Ollama runs only when enabled, so model cost scales with that optional step.

## Design decisions

- **Traceable answers.** SQLite FTS5 ranks passages with BM25. A lexical rule or local Ollama selects line numbers, then Python checks the range and reads the quote from the index. [Follow one citation](docs/walkthrough.md).
- **Skip unnecessary inference.** An empty search triggers abstention without calling a model.
- **Validate before streaming.** The API reports retrieval and model progress first. Only checked source text can appear in the answer stream. [Request and error contract](docs/api.md#request-contract).
- **Pluggable vector store, exact by default.** `LKA_VECTOR_STORE=qdrant` moves dense ranking into a pinned, loopback-only Qdrant container (Compose profile `vector`, capabilities dropped, telemetry off). The client uses the standard library, so there is no new Python dependency. [Configuration](docs/api.md).
- **Explicit local transport.** Direct HTTP uses loopback. Set `LKA_OLLAMA_TRANSPORT=wsl` for Windows curl. [Setup and verification](docs/development.md).
