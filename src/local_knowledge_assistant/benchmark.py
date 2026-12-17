"""Reproduce the reading room comparison without changing v1 evidence."""

import argparse
import hashlib
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from statistics import mean

from . import embeddings, ollama, vectorstore
from .answer import candidates
from .index import index
from .lexical import reciprocal_rank

ROOT = Path("eval/lexical-v2")


def metrics(suite, rows):
    ranks = [
        reciprocal_rank(rows[key], target)
        for key, (_, target) in suite.items()
        if target
    ]
    unsupported = [
        bool(rows[key]) for key, (_, target) in suite.items() if target is None
    ]
    return {
        "hits_at_3": sum(rank >= 1 / 3 for rank in ranks),
        "supported": len(ranks),
        "recall_at_3": mean(rank >= 1 / 3 for rank in ranks),
        "mrr_at_10": mean(ranks),
        "unsupported_hits": sum(unsupported),
        "unsupported": len(unsupported),
    }


def run(tmp, *, vector=False, store=None):
    for line in (ROOT / "freeze.sha256").read_text().splitlines():
        digest, name = line.split("  ")
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Frozen input changed: {name}")
    suite = json.loads((ROOT / "suite.json").read_text())
    db = tmp / "index.sqlite"
    index(ROOT / "corpus", db)
    with closing(sqlite3.connect(db)) as conn:
        paths = dict(conn.execute("SELECT id,path FROM passages ORDER BY path"))
    if sorted(paths.values()) != sorted(
        target for _, target in suite.values() if target
    ):
        raise ValueError("Expected one passage per labeled file")
    runs = {}
    for mode in ("AND", "OR"):
        runs[mode] = {
            key: [hit["path"] for hit in candidates(db, q, mode)]
            for key, (q, _) in suite.items()
        }
    capture = {
        "revision": "reading-room-v2",
        "suite": suite,
        "catalog": list(paths.values()),
        "baseline": {"revision": "AND", "rankings": runs["AND"]},
        "candidate": {"revision": "OR", "rankings": runs["OR"]},
    }
    result = {"capture": capture}
    if vector:
        traces = []
        matrix = embeddings.prepare(db, tmp / "vectors.sqlite", traces)
        runs["vector"] = {}
        for key, (question, _) in suite.items():
            traces.append({})
            hits = embeddings.rank(matrix, question, traces[-1])
            runs["vector"][key] = [paths[pid] for pid, _ in hits]
        if store is not None:
            # Same vectors and query embeddings, ranked by an external store.
            with closing(sqlite3.connect(db)) as conn:
                bodies = dict(conn.execute("SELECT id,body FROM passages"))
            store.load(
                (pid, embeddings.passage_key(bodies[pid]), vec) for pid, vec in matrix
            )
            runs["qdrant"] = {}
            for key, (question, _) in suite.items():
                traces.append({})
                (query,) = embeddings.embed([embeddings.QUERY + question], traces[-1])
                hits = store.search(query, 10)
                runs["qdrant"][key] = [paths[pid] for pid, _ in hits]
        embeddings.verify()
        result["embedding"] = {
            "digest": embeddings.DIGEST,
            "calls": traces,
            "rankings": runs["vector"],
        }
        if store is not None:
            result["store"] = {
                "kind": "qdrant",
                "transport": "loopback HTTP",
                "exact": store.exact,
                "rankings": runs["qdrant"],
            }
    result["metrics"] = {name: metrics(suite, rows) for name, rows in runs.items()}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--embeddings", action="store_true")
    parser.add_argument(
        "--capture", action="store_true", help="emit only the lexical gate input"
    )
    parser.add_argument(
        "--store",
        choices=["exact", "qdrant"],
        default="exact",
        help="with --embeddings: also rank with Qdrant (LKA_QDRANT_URL)",
    )
    parser.add_argument(
        "--hnsw", action="store_true", help="Qdrant approximate search (default exact)"
    )
    args = parser.parse_args()
    if args.store != "exact" and not args.embeddings:
        parser.error("--store qdrant requires --embeddings")
    with tempfile.TemporaryDirectory() as tmp:
        try:
            store = None
            if args.store == "qdrant":
                store = vectorstore.QdrantStore(
                    collection="lka_benchmark",
                    exact=not args.hnsw,
                )
            result = run(Path(tmp), vector=args.embeddings, store=store)
        except ollama.Failure as exc:
            parser.error(str(exc))
    print(json.dumps(result["capture"] if args.capture else result, indent=2))


if __name__ == "__main__":
    main()
