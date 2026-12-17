# Vector store v1: Qdrant on the reading-room suite

Question: does ranking the experimental dense path in a local Qdrant change
retrieval results compared with the in-process exact cosine ranking?

Setup (live Ollama embeddings, loopback HTTP Qdrant):
- Suite and corpus: frozen `eval/lexical-v2` (12 supported, 6 unsupported
  questions; 12 passages). Freeze hashes checked by `benchmark.run`.
- Embeddings: `nomic-embed-text:latest`, digest `0a109f42…`, via
  `LKA_OLLAMA_TRANSPORT=wsl`. 37 calls, no errors.
- Qdrant 1.15.4 (`qdrant/qdrant:v1.15.4-unprivileged`, digest pinned in
  `compose.yaml`), Compose profile `vector`, 127.0.0.1:6333.

```bash
docker compose --profile vector up -d qdrant
LKA_OLLAMA_TRANSPORT=wsl python -m local_knowledge_assistant.benchmark \
  --embeddings --store qdrant > reading-room-qdrant-exact.json
LKA_OLLAMA_TRANSPORT=wsl python -m local_knowledge_assistant.benchmark \
  --embeddings --store qdrant --hnsw > reading-room-qdrant-hnsw.json
```

| Ranking | hits@3 | MRR@10 | Unsupported questions with matches |
|---|---|---|---|
| AND (default, offline lexical) | 6/12 | 0.50 | 0/6 |
| OR (offline lexical) | 11/12 | 0.92 | 4/6 |
| Exact cosine, in process | 12/12 | 1.00 | 6/6 |
| Qdrant (exact search) | 12/12 | 1.00 | 6/6 |
| Qdrant (`--hnsw` flag; full scan at this size) | 12/12 | 1.00 | 6/6 |

AND and OR match the frozen `eval/lexical-v2/report.json`. In both Qdrant
runs, every question has the same top-10 ranking as the in-process exact
ranking.

Limitations:
- With 12 passages, this checks that results match, not quality or speed.
  Qdrant does not build an HNSW graph for a collection this small (it stays
  below the indexing threshold), so the `--hnsw` run is effectively a full
  scan too. Scale behaviour is a separate synthetic study.
- Dense ranking always returns passages, so every unsupported question
  matches (6/6). Recall goes up but abstention is lost. Exact search and
  Qdrant are the same on this point. This is a trade-off, not an improvement.
- A single run on a tiny synthetic suite. No held-out split.

## Synthetic scale study

Label: **synthetic vectors, loopback HTTP**. One run on the owner's
workstation (WSL2, 12 logical CPUs), Qdrant 1.15.4 in Docker. Raw output:
[scale.json](scale.json).

```bash
docker compose --profile vector up -d qdrant
python -m local_knowledge_assistant.scale --sizes 10000 100000 500000 \
  --out eval/vector-store-v1/scale.json
```

- 768-dimensional unit vectors from 200 Gaussian clusters, seed 0. The 100
  queries are drawn the same way and are not in the collection. Each mode
  first runs the first 5 of those queries untimed as warm-up. Those 5 are
  then timed again with the rest, so they run warm. The bias is small and
  the same for all three modes.
- Exact in-process search uses `ExactStore` (pure Python `math.sumprod`, the
  code the default dense path uses). It is the ground truth, so its
  `recall_at_10` of 1.0 in the JSON holds by definition and is not a
  measurement. Recall@10 for both Qdrant modes is
  measured against its top 10.
- Qdrant times are per request: JSON encoding plus a new loopback TCP
  connection. HNSW uses defaults (m=16, ef_construct=100), with
  `indexing_threshold` lowered to 1000 KB (see below).

| Vectors | Exact in process p50 / p95 | Qdrant exact p50 / p95 | Qdrant HNSW p50 / p95 | HNSW recall@10 |
|---|---|---|---|---|
| 10k | 149 / 163 ms | 2.7 / 2.9 ms | 2.7 / 3.8 ms | 1.000 |
| 100k | 1,492 / 1,569 ms | 10.8 / 11.7 ms | 2.5 / 7.5 ms | 1.000 |
| 500k | 7,514 / 7,805 ms | 46.9 / 49.8 ms | 2.4 / 2.7 ms | 0.999 |

Upload over REST (batches of 256): 5 s, 57 s and 291 s.

Findings:
- Observed, not recorded: in a first 10k run with Qdrant's default
  `indexing_threshold` (10000 KB per segment), the collection reported 6
  segments and 0 indexed vectors. Every segment (about 5 MB, estimated) was
  under the threshold, so every search was a full scan. That run was stopped
  and its output not saved. The recorded runs lower the threshold to 1000 KB
  so an HNSW index is built at every size. The app path
  (`LKA_VECTOR_STORE=qdrant`) keeps the default.
- At 10k, HNSW and Qdrant exact search take the same time (2.7 ms p50).
  Per-request HTTP overhead dominates, so the index makes no measurable
  difference at this size.
- Above about 100k vectors, HNSW latency stays flat (about 2.5 ms) while
  Qdrant's exact search grows linearly. HNSW lost 0.1% recall at 500k.
- The in-process baseline is pure Python, so its numbers show this
  repository's exact path, not exact search in general. A vectorised (BLAS)
  scan would be much faster. That was not measured.

Limitations:
- Clustered synthetic vectors are an easy case for HNSW. Recall on real
  embeddings may be lower and was not measured at this scale.
- `qdrant_index_wait_s` in the JSON is the wait after upload, not the HNSW
  build time. At 100k and 500k, indexing overlaps the upload. The recorded
  runs waited until every vector was indexed. `scale.py` now also stops
  waiting once indexing stops progressing, and reports `indexed_vectors`.
- A single run with no repeats. These timings are not comparable with the
  HTTP load study.
