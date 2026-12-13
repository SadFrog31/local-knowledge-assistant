# Lexical demo over loopback HTTP

A WSL host client sent 200 JSON requests to the Docker Compose service with four concurrent workers. All 200 returned HTTP 200 and passed the [response shape check](../../src/local_knowledge_assistant/load.py). Median latency was **6.370 ms** and p95 was **9.034 ms**. The [saved report](load.json) covers 0.321 seconds, or 622.7 successful requests per second over this short run.

The service used Linux host networking, the bundled synthetic corpus and the lexical backend. Before timing, Compose reported a healthy service and the [SSE smoke test](../../scripts/smoke_api.py) verified the streamed cache quote and its citation. The load client checked readiness separately and cycled through three queries using the default AND retrieval mode. Timings include HTTP and response validation. Startup, the smoke test and readiness are excluded.

This sample checks the local request path. It cannot establish sustained throughput, answer quality or model inference speed. The [in-process run](../application-v1/load.json) used a different environment and polling workaround, so subtracting the two timings would not isolate network overhead. See the [separate Ollama evaluation](../application-v1-ollama/README.md) for model measurements.

## Repeat from WSL

The recorded run used Docker Engine 29.1.3 and Compose 2.40.3. Run from the repository root with port 8000 available.

```bash
uv sync --locked
LKA_BACKEND=lexical docker compose up --build --wait --wait-timeout 120
python3 scripts/smoke_api.py
.venv/bin/python -m local_knowledge_assistant.load --requests 200 --concurrency 4
docker compose down
```

The [CI workflow](../../.github/workflows/offline.yml) runs the client inside the container. This report came from the host command above. Only aggregate values were saved, so raw latency percentiles cannot be independently recomputed.
