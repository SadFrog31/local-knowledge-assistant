"""Score an isolated application instance on the frozen SQuAD 2.0 subset."""

import argparse
import asyncio
import hashlib
import json
import math
import os
import re
import tempfile
from collections import Counter
from pathlib import Path
from statistics import mean
from time import perf_counter

import httpx

from . import ollama
from .api import create_app
from .index import index
from .service import elapsed

DIGEST = "80a5225e94905956a6446d296ca1093975c4d3b3260f1d6c8f68bc2ab77182d8"
BASE = "http://127.0.0.1:8000"


def dataset(path, split):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Expected the pinned SQuAD 2.0 development file")
    articles = json.loads(raw)["data"]
    if len(articles) != 35 or len({a["title"] for a in articles}) != 35:
        raise ValueError("Unexpected article set")
    docs = {}
    cases = []
    for i, article in enumerate(articles, 1):
        if (i <= 5) != (split == "dev"):
            continue
        passage = next(
            p
            for p in article["paragraphs"]
            if {q["is_impossible"] for q in p["qas"]} == {False, True}
        )
        name = f"article-{i:02}.md"
        docs[name] = re.sub(r"(?<=[.!?])\s+", "\n", passage["context"]) + "\n"
        for impossible in (False, True):
            q = next(q for q in passage["qas"] if q["is_impossible"] == impossible)
            gold = [a["text"] for a in q["answers"]]
            if bool(gold) == impossible or any(
                a not in passage["context"] for a in gold
            ):
                raise ValueError("Invalid source labels")
            cases.append(
                {"id": q["id"], "question": q["question"], "source": name, "gold": gold}
            )
    return docs, cases


def tokens(text):
    return [
        word
        for word in re.findall(r"[^\W_]+", text.lower())
        if word not in {"a", "an", "the"}
    ]


def overlap(predicted, gold):
    matches = sum((Counter(predicted) & Counter(gold)).values())
    return 2 * matches / (len(predicted) + len(gold)) if matches else 0.0


def intact(docs, answer, citations):
    if len(citations) != 1:
        return False
    citation = citations[0]
    content = docs.get(citation["path"])
    if (
        not content
        or hashlib.sha256(content.encode()).hexdigest() != citation["digest"]
    ):
        return False
    start, end = citation["start"], citation["end"]
    lines = content.split("\n")[:-1]
    return 1 <= start <= end <= len(lines) and answer == "\n".join(
        lines[start - 1 : end]
    )


def score(case, docs, reply):
    actual = reply.get("answer") or ""
    words = tokens(actual)
    gold = [tokens(a) for a in case["gold"]]
    cites = reply.get("citations", [])
    valid = bool(actual) and intact(docs, actual, cites)
    spans = any(
        ref and any(words[i : i + len(ref)] == ref for i in range(len(words)))
        for ref in gold
    )
    if valid and "bounds" in case:
        low, high = case["bounds"]
        spans = spans and low <= cites[0]["start"] <= cites[0]["end"] <= high
    usage = reply.get("usage", {})
    return {
        "id": case["id"],
        "answerable": bool(gold),
        "error": reply.get("error"),
        "hit": bool(gold) and case["source"] in reply.get("retrieved", []),
        "answered": bool(actual),
        "abstained": reply.get("abstained", False),
        "exact": bool(words) and words in gold,
        "f1": max((overlap(words, g) for g in gold), default=0),
        "intact": valid,
        "supported": valid and cites[0]["path"] == case["source"] and spans,
        **{
            k: usage.get(k)
            for k in ("first_token_ms", "prompt_eval_count", "eval_count")
        },
    }


def percentiles(values):
    ordered = sorted(values)
    return {
        f"p{p}": ordered[math.ceil(p * len(values) / 100) - 1] if values else None
        for p in (50, 95)
    }


def summarize(rows):
    positive = [r for r in rows if r["answerable"]]
    negative = [r for r in rows if not r["answerable"]]
    answered = [r for r in rows if r["answered"]]
    prompts = [
        r["prompt_eval_count"] for r in rows if r["prompt_eval_count"] is not None
    ]
    generated = [r["eval_count"] for r in rows if r["eval_count"] is not None]
    return {
        "requests": len(rows),
        "errors": sum(bool(r["error"]) for r in rows),
        "answerable": len(positive),
        "hits_at_3": sum(r["hit"] for r in positive),
        "exact_matches": sum(r["exact"] for r in positive),
        "mean_token_f1": mean(r["f1"] for r in positive) if positive else None,
        "false_abstentions": sum(r["abstained"] for r in positive),
        "impossible": len(negative),
        "correct_abstentions": sum(r["abstained"] for r in negative),
        "answers": len(answered),
        "verbatim": sum(r["intact"] for r in answered),
        "supported": sum(r["supported"] for r in answered),
        "latency_ms": percentiles([r["ms"] for r in rows]),
        "first_token_ms": percentiles(
            [r["first_token_ms"] for r in rows if r["first_token_ms"] is not None]
        ),
        "token_records": sum(
            r["prompt_eval_count"] is not None and r["eval_count"] is not None
            for r in rows
        ),
        "prompt_tokens": sum(prompts) if prompts else None,
        "generated_tokens": sum(generated) if generated else None,
    }


async def evaluate(
    tmp, docs, cases, backend, operator=None, *, hybrid=False, guard=False
):
    corpus = tmp / "corpus"
    corpus.mkdir()
    for name, text in docs.items():
        (corpus / name).write_text(text, encoding="utf-8")
    db = tmp / "db.sqlite"
    stats = index(corpus, db)
    if stats["changed"] != len(docs):
        raise ValueError("Incomplete corpus")
    app = create_app(db, backend=backend, hybrid=hybrid, guard=guard)
    rows = []
    async with httpx.AsyncClient(
        base_url=BASE, transport=httpx.ASGITransport(app=app)
    ) as client:
        if (await client.get("/ready")).status_code != 200:
            raise RuntimeError("Backend unavailable. No evaluation performed.")
        for case in cases:
            start = perf_counter()
            payload = {"question": case["question"]}
            if operator:
                payload["operator"] = operator
            response = await client.post("/ask", json=payload)
            ms = elapsed(start)
            rows.append(dict(score(case, docs, response.json()), ms=ms))
    report = {"summary": summarize(rows), "rows": rows}
    if backend == "ollama":
        report["provider"] = {
            "configured_model": ollama.MODEL,
            "transport": os.getenv("LKA_OLLAMA_TRANSPORT", "direct"),
            "measurements": {
                key: sum(row[key] is not None for row in rows)
                for key in ("first_token_ms", "prompt_eval_count", "eval_count")
            },
        }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("split", choices=("dev", "held"))
    parser.add_argument("--backend", choices=("lexical", "ollama"), default="lexical")
    parser.add_argument(
        "--operator", choices=("AND", "OR"), help="Omit to test API defaults"
    )
    args = parser.parse_args()
    docs, cases = dataset(args.dataset, args.split)
    with tempfile.TemporaryDirectory() as work:
        try:
            report = asyncio.run(
                evaluate(Path(work), docs, cases, args.backend, args.operator)
            )
        except RuntimeError as error:
            parser.error(str(error))
    print(
        json.dumps(
            dict(
                dataset_sha256=DIGEST,
                split=args.split,
                operator=args.operator or "API default",
                backend=args.backend,
                transport="ASGI in-process",
                **report,
            ),
            indent=2,
        )
    )
    if report["summary"]["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
