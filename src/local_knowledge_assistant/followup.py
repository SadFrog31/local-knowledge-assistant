"""Offline comparison on unused SQuAD paragraphs."""

import argparse
import asyncio
import json
import random
import re
import tempfile
from pathlib import Path

from . import application_eval as bench

ARMS = {
    "default": (None, False, False),
    "or": ("OR", False, False),
    "or_guard": ("OR", False, True),
    "hybrid": ("OR", True, False),
    "hybrid_guard": ("OR", True, True),
}
METRICS = (
    "hits_at_3",
    "supported",
    "false_abstentions",
    "correct_abstentions",
    "errors",
)


def sample(path, split):
    _, original = bench.dataset(path, split)
    docs = {}
    cases = []
    for i, article in enumerate(json.loads(path.read_bytes())["data"], 1):
        if (i <= 5) != (split == "dev"):
            continue
        mixed = [
            p
            for p in article["paragraphs"]
            if {q["is_impossible"] for q in p["qas"]} == {True, False}
        ]
        if len(mixed) < 16:
            raise ValueError("Too few paragraphs")
        for j, p in enumerate(mixed[1:16]):
            name = f"article-{i:02}-{j // 3}.md"
            previous = docs.get(name, "")
            docs[name] = (
                previous
                + f"# Section {j + 1}\n"
                + re.sub(r"(?<=[.!?])\s+", "\n", p["context"])
                + "\n"
            )
            if j % 4:
                continue
            for impossible in (False, True):
                q = next(q for q in p["qas"] if q["is_impossible"] == impossible)
                cases.append(
                    {
                        "id": q["id"],
                        "question": q["question"],
                        "source": name,
                        "gold": [a["text"] for a in q["answers"]],
                        "bounds": (previous.count("\n") + 2, docs[name].count("\n")),
                    }
                )
    ids = {c["id"] for c in cases}
    if len(ids) != len(cases) or ids.intersection(c["id"] for c in original):
        raise ValueError("Repeated questions")
    return docs, cases


def counts(rows):
    summary = bench.summarize(rows)
    return {key: summary[key] for key in METRICS}


def intervals(rows, base):
    # Each consecutive block of eight comes from a single article.
    rng = random.Random(42)
    blocks = []
    for i in range(0, len(rows), 8):
        new, old = counts(rows[i : i + 8]), counts(base[i : i + 8])
        blocks.append([new[k] - old[k] for k in METRICS])
    samples = [
        list(map(sum, zip(*rng.choices(blocks, k=len(blocks))))) for _ in range(2000)
    ]
    return {
        k: [sorted(col)[i] for i in (49, 1949)]
        for k, col in zip(METRICS, zip(*samples))
    }


async def run(path, split, backend, nomic=False):
    docs, cases = sample(path, split)
    reports = {}
    arms = ARMS.copy()
    if nomic:
        arms.update(nomic=("OR", "nomic", False), nomic_guard=("OR", "nomic", True))
    for name, (operator, hybrid, guard) in arms.items():
        with tempfile.TemporaryDirectory() as work:
            rows = (
                await bench.evaluate(
                    Path(work),
                    docs,
                    cases,
                    backend,
                    operator,
                    hybrid=hybrid,
                    guard=guard,
                )
            )["rows"]
        if name == "default":
            base = rows
        reports[name] = {
            "counts": counts(rows),
            "delta_95_vs_default": intervals(rows, base),
            "supported_ids": [r["id"] for r in rows if r["supported"]],
            "abstained_ids": [r["id"] for r in rows if r["abstained"]],
            "errors": [r["id"] for r in rows if r["error"]],
        }
    return {
        "split": split,
        "backend": backend,
        "files": len(docs),
        "questions": len(cases),
        "arms": reports,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("split", choices=("dev", "held"))
    parser.add_argument("--backend", choices=("lexical", "ollama"), default="lexical")
    parser.add_argument(
        "--nomic",
        action="store_true",
        help="Also run the local dense hybrid comparison",
    )
    args = parser.parse_args()
    report = asyncio.run(run(args.dataset, args.split, args.backend, args.nomic))
    print(json.dumps(report, indent=2))
    if any(arm["errors"] for arm in report["arms"].values()):
        raise SystemExit(1)
