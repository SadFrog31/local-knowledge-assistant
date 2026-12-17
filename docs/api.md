# Local API

## Start the demo

On Linux with Docker Compose v2 and host networking available, run `docker compose up --build` at the repository root. The build downloads base images and locked packages. The container runs as an unprivileged user, indexes the bundled synthetic files into temporary storage and binds only to 127.0.0.1 port 8000. Linux host networking lets an optional local Ollama daemon stay on loopback. Docker Desktop may need host networking enabled. The native commands below also work from WSL. Stop with `docker compose down`.

```bash
python3 scripts/smoke_api.py
curl -sS http://127.0.0.1:8000/ready
curl -N http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"Discard expired entries","stream":true}'
```

The smoke check expects the bundled corpus and lexical mode. See the [captured response](../eval/application-v1/demo.sse) and [line 4](../eval/lexical/corpus/guide/cache.md#L4). The lexical selector scores distinct query words in individual lines. It ignores Markdown headings and requires at least half the non-stop words. AND is the default search operator. The evaluation explicitly requests OR.

## Run on your own machine

```bash
umask 077
uv sync --locked
source .venv/bin/activate
export LKA_DB="$(mktemp -d)/demo.sqlite"
lka --db "$LKA_DB" index eval/lexical/corpus
uvicorn local_knowledge_assistant.api:app --host 127.0.0.1 --no-access-log --no-proxy-headers
```

To explore real documents, first [download the public data](../eval/application-v1/README.md#repeat-the-evaluation). Substitute the following for the index command above before starting the server. Only the five development documents are exposed. The evaluation runner keeps the holdout isolated.

```bash
python scripts/prepare_squad.py data/squad.json data/reading
lka --db "$LKA_DB" index data/reading
```

Choose a fresh path for each index. Only index material you can share with other local users. The API has no authentication. Do not expose it on a public interface. Responses can contain document paths and source text. Treat them as untrusted text, never as executable markup.

## Local Ollama

The server defaults to `LKA_BACKEND=lexical`. For model selection use a trusted, isolated local Ollama daemon with cloud features disabled and `qwen3.5:9b` already installed. Set `LKA_BACKEND=ollama` before Compose or Uvicorn startup. The model check requires local GGUF metadata and rejects remote markers. It cannot prove daemon isolation or pin the mutable tag. It never requests a pull or silently switches backends.

For Windows Ollama use native Uvicorn from WSL with `LKA_OLLAMA_TRANSPORT=wsl`. Windows interop and Windows curl must be available. The Linux container uses direct HTTP. Both transports use fixed loopback destinations.

## Request contract

- `GET /health` checks the HTTP process. `GET /ready` probes the search index and, in model mode, inspects model availability. `GET /openapi.json` returns the generated schema.
- `POST /ask` takes a JSON object with `question`, optional `operator` (AND or OR) and optional boolean `stream`. Extra fields are rejected. The request limit is 4,096 bytes and the question limit is 512 UTF-8 bytes. The evidence budget is 4,000 bytes across at most three passages.
- JSON results include the quote, citations, retrieved paths, abstention flag, request ID, latency and usage. With insufficient evidence the answer is null and `abstained` is true. An error is a separate outcome.
- With `stream` enabled, Server-Sent Events begin with `retrieved`. The first nonempty model content produces a `model_started` timing event. Only after the entire selection passes validation does the server send `delta` events containing quoted text. The final `result` repeats the complete answer. Never concatenate it with the deltas. Raw model tokens stay private. First-token timing measures upstream selection, not first visible quote.
- Before a stream starts, errors use HTTP status codes. After streaming starts, a terminal `error` event carries the status and code. Reject an interrupted stream without a terminal result. Codes include 408 for a slow upload, 413 for a large body, 415 for media type, 422 for invalid JSON or fields, 429 for saturation, 502 for bad provider data, 503 for unavailable dependencies and 504 for timeouts.
- `LKA_CAPACITY` defaults to four concurrent requests per process. `LKA_TIMEOUT` defaults to 120 seconds. Admission slots cover the response stream. Cancellation releases the slot but cannot guarantee that a provider or a SQLite worker thread has stopped.
- Structured request logs include IDs, outcome, duration and model usage when reported. They omit questions, document text and raw upstream errors. The model-free backend records null token counts. The local provider fee is zero and excludes hardware costs.

## Checks

`bash verify.sh` exercises the application and replays frozen retrieval evidence. API tests include adversarial documents, injected citation IDs and malformed model outputs. They test validation with a simulated provider. A malicious instruction can still influence the model to select a valid but misleading line.

For a load test against the running demo use `python -m local_knowledge_assistant.load --requests 200 --concurrency 4`. Start with lexical mode. Running this against a model-backed service consumes local compute. Inspect status counts and timeouts together with the separate latency distributions for all requests and for successful ones.

The container workflow runs the following command after the SSE smoke check. To repeat it against a running lexical Compose demo, run it from the repository root.

```bash
docker compose exec -T assistant python -m local_knowledge_assistant.load --requests 200 --concurrency 4
```

The client shares the container's CPU and sends HTTP requests over loopback. A nonzero exit indicates a failed check. The report counts malformed HTTP 200 bodies as `invalid`, transport errors as `failed` and other HTTP responses by status code. A valid reply contains either a nonempty quote with one source path and line range or an explicit abstention with a null answer and no citations. This checks response structure only. It does not measure answer quality or impose a latency threshold.

## Reading model evaluation reports

Run `bash scripts/check_live.sh data/squad.json` after the [dataset setup](../eval/application-v1/README.md#repeat-the-evaluation). The script defaults to WSL. Set `LKA_OLLAMA_TRANSPORT=direct` for native loopback. Each completed split reports the configured model tag and provider transport separately from the in-process application transport. A tag can change and does not establish a model digest.

Check `provider.measurements` for the number of responses contributing to each timing or token metric. Requests without retrieved evidence skip inference. The provider may also omit individual counters. Prompt and generated totals independently include reported values, including zero. A null total means no measurements. `token_records` counts responses with both counters. Error responses do not include usage, so these totals can understate actual compute.

## Experimental search options

Set these server environment variables before starting native Uvicorn.
Both default to off. The request operator controls the keyword branch.

- `LKA_HYBRID=1` loads a small, static index into memory. It computes
  normalized TF-IDF vectors and expands a question with the terms of
  similar passages. Cosine ranking of that context can find a passage
  through shared terms in an intermediate document. Reciprocal rank fusion
  combines that ranking with SQLite BM25. This scans the corpus for every
  query and uses no pretrained embeddings. Restart after reindexing.
  A changed passage ID set fails readiness and retrieval.
- `LKA_GUARD=1` checks word coverage after citation validation and before
  any quote is sent. A rejected quote returns an abstention without citations.
  The check applies to both selectors. Only lexical results have been measured.

The request limit covers `/ask` through the end of streaming. Readiness
probes run independently and still check the configured dependencies.

For dense retrieval, set `LKA_HYBRID=nomic` on a trusted isolated
Ollama installation with the pinned local `nomic-embed-text:latest`
digest from [embeddings.py](../src/local_knowledge_assistant/embeddings.py).
This sends **all indexed passage bodies** to that daemon at startup and
the question at query time, even with lexical quote selection. The worker
keeps the vectors in memory and fuses cosine and BM25 rankings. No model
download or fallback is attempted. Readiness verifies the tag without
embedding a query. Token metrics in API responses cover only quote selection.
A lexical selector may still reject a semantic match with few shared words.

With `LKA_HYBRID=nomic`, `LKA_VECTOR_STORE=qdrant` ranks the dense branch in
a local Qdrant (`docker compose --profile vector up -d qdrant`, URL from
`LKA_QDRANT_URL`, loopback `http://` only) instead of in memory. The default
`exact` keeps the in-process scan. Qdrant receives vectors and passage IDs,
not passage text. Each index snapshot gets its own collection (`lka_` plus
a hash of its passages and model). A worker reuses a complete collection
and never deletes one, so several workers can share a Qdrant. Collections
from old snapshots stay until you delete them. An empty index skips Qdrant.
Readiness does not check Qdrant. A store error during `/ask` returns 502 with a `vector_store_*`
code. If Qdrant is unreachable at startup, the server does not start.
[Results](../eval/vector-store-v1/README.md).
Add `--nomic` to the [follow-up commands](../eval/application-v2/README.md#replay)
to include the dense arms. This path has been tested with a simulated provider
only. The published hybrid counts use the offline context vectors.
