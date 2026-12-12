"""Reproducible, retrieval-only benchmark of eval/v1."""

import hashlib
import json
import math
import platform
import shutil
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from . import embeddings, ollama
from .answer import candidates
from .index import index

ROOT = Path("eval/v1")
METRICS = ("r1", "r3", "r5", "mrr10")
GATES = {
    "r3": 0.85,
    "r5": 0.90,
    "mrr10": 0.70,
    "p95_ms": 1000,
    "gain": 0.05,
    "exact_loss": 0.05,
    "mrr_loss": 0.02,
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(root, tmp, db):
    if root.is_symlink() or any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("Unexpected dataset link")
    if (
        sha(root / "manifest.json")
        != "ca0cdf1f3811887ef94cb2bacfc5f2eb0a0575743a8ee18ed062792c52861583"
    ):
        raise ValueError("Unexpected manifest")
    manifest = json.loads((root / "manifest.json").read_text())
    actual = {
        str(p.relative_to(root)): sha(p)
        for p in root.rglob("*")
        if p.is_file() and p != root / "manifest.json"
    }
    if actual != manifest:
        raise ValueError("Dataset checksum mismatch")
    corpus = tmp / "snapshot"
    shutil.copytree(root / "previous", corpus)
    index(corpus, db)
    (corpus / "retired.md").unlink()
    shutil.copytree(root / "corpus", corpus, dirs_exist_ok=True)
    start = perf_counter()
    stats = index(corpus, db)
    stats.update(ms=(perf_counter() - start) * 1000, bytes=db.stat().st_size)
    with closing(sqlite3.connect(db)) as conn:
        files = dict(conn.execute("SELECT path,digest FROM files"))
        rows = conn.execute(
            "SELECT id,path,digest,start,end,body FROM passages LEFT JOIN files USING(path)"
        ).fetchall()
    if (
        files != {k[7:]: v for k, v in manifest.items() if k.startswith("corpus/")}
        or stats["removed"] != 1
    ):
        raise ValueError("Stale file")
    lookup = {}
    for pid, path, digest, a, b, body in rows:
        if path not in files or body != "".join(
            (corpus / path).read_text().splitlines(True)[a - 1 : b]
        ):
            raise ValueError("Stale passage")
        lookup[path, digest, a, b] = (pid, body)
    if len(lookup) != len(rows) or len(rows) < 150:
        raise ValueError("Invalid snapshot")
    return lookup, stats


def labels(root, lookup):
    seen = set()
    questions = set()
    families = set()
    splits = {}
    for split, n in [("dev", 1), ("held", 2)]:
        cases = [
            json.loads(line)
            for line in (root / f"{split}.jsonl").read_text().splitlines()
        ]
        expected = {
            "exact": 10,
            "semantic": 10,
            "python": 8,
            "similar": 8,
            "adversarial": 4,
            "absent": 10,
        }
        if Counter(c["category"] for c in cases) != {
            k: v * n for k, v in expected.items()
        }:
            raise ValueError("Unexpected category counts")
        for c in cases:
            q = c["question"].casefold().strip()
            if (
                not q
                or q in questions
                or c["id"] in seen
                or c["split"] != split
                or c["family"] in families
                or c["answerable"] != (c["category"] != "absent")
                or bool(c["groups"]) != c["answerable"]
                or len(c["groups"]) != len(c["facts"])
            ):
                raise ValueError("Invalid case or split leakage")
            seen.add(c["id"])
            questions.add(q)
            groups = []
            for group, fact in zip(c["groups"], c["facts"], strict=True):
                ids = set()
                for ref in group:
                    key = tuple(ref[k] for k in ("path", "digest", "start", "end"))
                    if (
                        key not in lookup
                        or Path(key[0]).stem != c["family"]
                        or fact not in lookup[key][1]
                    ):
                        raise ValueError("Bad evidence")
                    ids.add(lookup[key][0])
                if not ids:
                    raise ValueError("Empty group")
                groups.append(ids)
            c["groups"] = groups
        families.update(c["family"] for c in cases)
        splits[split] = cases
    return splits


def score(groups, ids):
    if not groups:
        return {}
    ranks = [
        next((i for i, pid in enumerate(ids[:10], 1) if pid in group), 11)
        for group in groups
    ]
    return {
        **{f"r{k}": mean(r <= k for r in ranks) for k in (1, 3, 5)},
        "mrr10": 1 / min(ranks) if min(ranks) <= 10 else 0,
    }


def summarize(rows):
    times = sorted(r["ms"] for r in rows)
    valid = [r for r in rows if "r3" in r]
    return dict(
        queries=len(rows),
        errors=sum(bool(r["error"]) for r in rows),
        empty=sum(not r["hits"] and not r["error"] for r in rows),
        p50_ms=median(times),
        p95_ms=times[math.ceil(0.95 * len(times)) - 1],
        **({m: mean(r[m] for r in valid) for m in METRICS} if valid else {}),
    )


def measure(cases, db, matrix, known):
    rows = []
    for repeat in range(3):
        for c in cases:
            trace = {}
            start = perf_counter()
            error = None
            try:
                if matrix is None:
                    hits = [
                        (r["id"], r["score"]) for r in candidates(db, c["question"])
                    ]
                else:
                    hits = embeddings.rank(matrix, c["question"], trace)
            except ollama.Failure as exc:
                hits = []
                error = str(exc)
            elapsed = (perf_counter() - start) * 1000
            ids = [p for p, _ in hits]
            if len(set(ids)) != len(ids) or set(ids) - known:
                raise ValueError("Invalid ranked passage")
            rows.append(
                dict(
                    id=c["id"],
                    category=c["category"],
                    repeat=repeat,
                    ms=elapsed,
                    hits=hits,
                    error=error,
                    trace=trace,
                    **score(c["groups"], ids),
                )
            )
    return {
        "overall": summarize(rows),
        "categories": {
            k: summarize([r for r in rows if r["category"] == k])
            for k in sorted({c["category"] for c in cases})
        },
        "runs": [summarize([r for r in rows if r["repeat"] == i]) for i in range(3)],
        "rows": rows,
    }


def compare(base, vec):
    a, b = base["overall"], vec["overall"]
    delta = {m: b[m] - a[m] for m in METRICS}
    delta["exact"] = (
        vec["categories"]["exact"]["r3"] - base["categories"]["exact"]["r3"]
    )
    passes = (
        all(b[m] >= GATES[m] for m in ("r3", "r5", "mrr10"))
        and b["p95_ms"] <= GATES["p95_ms"]
    )
    adopt = (
        passes
        and not a["errors"]
        and not b["errors"]
        and delta["r3"] + 1e-12 >= GATES["gain"]
        and delta["exact"] >= -GATES["exact_loss"] - 1e-12
        and delta["mrr10"] >= -GATES["mrr_loss"] - 1e-12
    )
    return {"delta": delta, "adopt": adopt}


def evaluate(split, baseline_only=False):
    if split == "held" and baseline_only:
        raise ValueError("Held evaluation requires both engines")
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name)
        db = tmp / "index.sqlite"
        cache = tmp / "vectors.sqlite"
        lookup, stats = snapshot(ROOT, tmp, db)
        cases = labels(ROOT, lookup)[split]
        known = {pid for pid, _ in lookup.values()}
        config = {
            "dataset": sha(ROOT / "manifest.json"),
            "model": embeddings.MODEL,
            "digest": embeddings.DIGEST,
            "document": embeddings.DOCUMENT,
            "query": embeddings.QUERY,
            "gates": GATES,
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "source": {
                p.name: sha(p) for p in sorted(Path(__file__).parent.glob("*.py"))
            },
        }
        report = {"split": split, "config": config, "index": stats}
        freeze = Path("eval/freeze.json")
        if not baseline_only:
            try:
                config["ollama"] = ollama.request("version").get("version")
                if not config["ollama"]:
                    raise ValueError("Missing runtime version")
            except ollama.Failure as exc:
                raise ValueError(str(exc)) from None
            if split == "held" and json.loads(freeze.read_text()) != config:
                raise ValueError("Configuration differs from development freeze")
        candidates(db, "warmup")
        report["fts"] = measure(cases, db, None, known)
        if baseline_only:
            return report
        traces = []
        report["index_calls"] = traces
        try:
            start = perf_counter()
            matrix = embeddings.prepare(db, cache, traces)
            stats.update(
                vector_ms=(perf_counter() - start) * 1000,
                vector_bytes=cache.stat().st_size,
            )
            report["warmup"] = {}
            embeddings.rank(matrix, "warmup", report["warmup"])
            report["vector"] = measure(cases, db, matrix, known)
            embeddings.verify()
        except ollama.Failure as exc:
            report["error"] = str(exc)
            return report
        report["comparison"] = compare(report["fts"], report["vector"])
        return report
