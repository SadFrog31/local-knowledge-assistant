"""Export deterministic development observations from the repository root."""

import argparse
import hashlib
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from .answer import candidates
from .index import index
from .retrieval import LIMIT

ROOT = Path("eval/lexical")
MODES = ("AND", "OR")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def reciprocal_rank(ids: list[str], target: str) -> float:
    return 1 / (ids.index(target) + 1) if target in ids[:10] else 0.0


def measure(db, suite, catalog, mode):
    rows = {}
    ranks = {}
    for key, (question, target) in suite.items():
        hits = candidates(db, question, mode)
        rows[key] = [[h["id"], f"{h['path']}:{h['start']}-{h['end']}"] for h in hits]
        ids = [h["id"] for h in hits]
        ranks[key] = reciprocal_rank(ids, catalog[target]) if target else bool(ids)
    return rows, ranks


def latency(db, suite):
    samples = {mode: [] for mode in MODES}
    for question, _ in suite.values():
        for i in range(-1, 20):
            for mode in MODES if i % 2 == 0 else MODES[::-1]:
                start = perf_counter_ns()
                candidates(db, question, mode)
                elapsed = perf_counter_ns() - start
                if i >= 0:
                    samples[mode].append(elapsed / 1000)
    print("Median microseconds", {k: median(v) for k, v in samples.items()})


def export(output, db):
    suite = json.loads((ROOT / "suite.json").read_text())
    catalog = json.loads((ROOT / "catalog.json").read_text())
    index(ROOT / "corpus", db)
    with closing(sqlite3.connect(db)) as conn:
        actual = {
            f"{p}:{a}-{b}": pid
            for pid, p, a, b in conn.execute("SELECT id,path,start,end FROM passages")
        }
    if actual != catalog:
        raise ValueError("Passage catalog changed")
    source = Path(__file__).parent
    common = {
        "version": 1,
        "input": digest(suite),
        "corpus": digest(catalog),
        "implementation": digest({p.name: p.read_text() for p in source.glob("*.py")}),
        "config": ["answer.candidates", "fts5", "bm25", "score,path,start,id", LIMIT],
    }
    output.mkdir(parents=True, exist_ok=True)
    for mode in MODES:
        rows, ranks = measure(db, suite, catalog, mode)
        payload = dict(common, mode=mode, observations=rows)
        (output / f"{mode}.json").write_text(json.dumps(payload, indent=2) + "\n")
        supported = [v for k, v in ranks.items() if suite[k][1]]
        absent = [v for k, v in ranks.items() if not suite[k][1]]
        print(
            mode,
            "hits@3",
            sum(v >= 1 / 3 for v in supported),
            len(supported),
            "MRR@10",
            sum(supported) / len(supported),
            "unsupported",
            sum(absent),
            len(absent),
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--time", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "search.sqlite"
        export(args.output, db)
        if args.time:
            latency(db, json.loads((ROOT / "suite.json").read_text()))


if __name__ == "__main__":
    main()
