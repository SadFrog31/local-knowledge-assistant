"""Synthetic scale study: in-process exact search vs Qdrant over loopback HTTP.

Vectors are synthetic (clustered Gaussian, unit length), not embeddings of
real text. Exact search uses `vectorstore.ExactStore`, the same code as the
default dense path. Qdrant runs approximate HNSW search with its defaults,
and also exact search to separate HTTP cost from index cost. Recall@10 is
measured against ExactStore's top 10.

  python -m local_knowledge_assistant.scale --sizes 10000 100000 500000 \\
      --out eval/vector-store-v1/scale.json
"""

import argparse
import http.client
import json
import math
import os
import platform
import random
import sys
from array import array
from statistics import mean, quantiles
from time import perf_counter, sleep

from . import vectorstore

LABEL = "synthetic vectors, loopback HTTP"


def unit(values):
    norm = math.sqrt(math.sumprod(values, values)) or 1.0
    return array("f", (x / norm for x in values))


def clustered(n, dim, centers, rng, noise):
    """n unit vectors, each a random center plus Gaussian noise."""
    for _ in range(n):
        c = centers[rng.randrange(len(centers))]
        yield unit([x + rng.gauss(0, noise) for x in c])


def summary(samples_ms):
    cuts = quantiles(samples_ms, n=20, method="inclusive")
    return {
        "p50_ms": round(cuts[9], 3),
        "p95_ms": round(cuts[18], 3),
        "mean_ms": round(mean(samples_ms), 3),
    }


def timed(search, queries, warmup):
    for q in queries[:warmup]:
        search(q)
    results, samples = [], []
    for q in queries:
        start = perf_counter()
        results.append(search(q))
        samples.append((perf_counter() - start) * 1000)
    return results, summary(samples)


def recall(approx, exact, k):
    return round(
        mean(
            len({p for p, _ in a[:k]} & {p for p, _ in e[:k]}) / k
            for a, e in zip(approx, exact, strict=True)
        ),
        4,
    )


def wait_indexed(store, n, timeout, poll=1.0, *, settle=3, min_wait=10.0):
    """Wait until every vector is indexed, or until indexing stops progressing.

    A trailing segment below the indexing threshold can stay unindexed, so
    `indexed_vectors_count` may never reach n. Return once the collection is
    green and the count has not changed for `settle` polls (after at least
    `min_wait` seconds, so the optimizer has had time to start).
    """
    start = perf_counter()
    last, same = None, 0
    while True:
        info = store.info() or {}
        indexed = info.get("indexed_vectors_count") or 0
        same = same + 1 if indexed == last else 0
        last = indexed
        if info.get("status") == "green" and (
            indexed >= n or (same >= settle and perf_counter() - start >= min_wait)
        ):
            return info
        if perf_counter() - start > timeout:
            raise TimeoutError(f"Qdrant index not ready after {timeout}s")
        sleep(poll)


def qdrant_version(store):
    conn = http.client.HTTPConnection(store.host, store.port, timeout=store.timeout)
    try:
        conn.request("GET", "/")
        return json.loads(conn.getresponse().read(65536)).get("version")
    except (OSError, ValueError, http.client.HTTPException):
        return None
    finally:
        conn.close()


def study(
    n,
    *,
    dim=768,
    queries=100,
    k=10,
    seed=0,
    clusters=200,
    url=None,
    collection="lka_scale",
    warmup=5,
    index_timeout=1800,
    poll=1.0,
    indexing_threshold_kb=1000,
):
    rng = random.Random(seed)
    noise = 1 / math.sqrt(dim)  # noise norm ~1: cosine to own center ~0.7
    centers = [unit([rng.gauss(0, 1) for _ in range(dim)]) for _ in range(clusters)]
    start = perf_counter()
    vectors = list(clustered(n, dim, centers, rng, noise))
    qs = list(clustered(queries, dim, centers, rng, noise))  # not in collection
    generate_s = perf_counter() - start
    items = [(pid, str(pid), vec) for pid, vec in enumerate(vectors)]

    exact = vectorstore.ExactStore()
    exact.load(items)
    truth, exact_lat = timed(lambda q: exact.search(q, k), qs, warmup)
    exact.matrix = []

    hnsw = vectorstore.QdrantStore(url, collection=collection, timeout=120)
    try:
        start = perf_counter()
        hnsw.load(items)
        upload_s = perf_counter() - start
        del items, vectors
        # Qdrant's default threshold (10000 KB per segment) leaves small
        # collections unindexed (full scan). Lower it so every size gets HNSW.
        start = perf_counter()
        hnsw._call(
            "PATCH",
            hnsw._base(),
            {"optimizers_config": {"indexing_threshold": indexing_threshold_kb}},
        )
        info = wait_indexed(hnsw, n, index_timeout, poll, min_wait=min(10.0, poll * 10))
        index_s = perf_counter() - start
        approx, hnsw_lat = timed(lambda q: hnsw.search(q, k), qs, warmup)
        full = vectorstore.QdrantStore(
            url, collection=collection, timeout=120, exact=True
        )
        scanned, full_lat = timed(lambda q: full.search(q, k), qs, warmup)
        version = qdrant_version(hnsw)
    finally:
        hnsw._call("DELETE", hnsw._base())
    return {
        "n": n,
        "generate_s": round(generate_s, 1),
        "qdrant_upload_s": round(upload_s, 1),
        "qdrant_index_wait_s": round(index_s, 1),
        "qdrant_version": version,
        "hnsw_config": (info.get("config") or {}).get("hnsw_config"),
        "indexing_threshold_kb": indexing_threshold_kb,
        "segments": info.get("segments_count"),
        "indexed_vectors": info.get("indexed_vectors_count"),
        "exact_in_process": {**exact_lat, "recall_at_10": 1.0},
        "qdrant_hnsw": {**hnsw_lat, "recall_at_10": recall(approx, truth, k)},
        "qdrant_exact": {**full_lat, "recall_at_10": recall(scanned, truth, k)},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sizes", type=int, nargs="+", default=[10_000])
    parser.add_argument("--dim", type=int, default=768)
    parser.add_argument("--queries", type=int, default=100)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", help="write JSON here (default stdout)")
    args = parser.parse_args()
    report = {
        "label": LABEL,
        "data": "clustered Gaussian unit vectors, 200 centers; queries drawn the "
        "same way and not in the collection",
        "dim": args.dim,
        "queries": args.queries,
        "k": 10,
        "seed": args.seed,
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "latency": "per query wall time; Qdrant includes JSON encoding and a new "
        "loopback TCP connection per request",
        "runs": [],
    }
    for n in args.sizes:
        print(f"n={n} ...", file=sys.stderr, flush=True)
        report["runs"].append(
            study(n, dim=args.dim, queries=args.queries, seed=args.seed)
        )
        print(json.dumps(report["runs"][-1]), file=sys.stderr, flush=True)
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        with open(args.out, "w") as f:
            f.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
