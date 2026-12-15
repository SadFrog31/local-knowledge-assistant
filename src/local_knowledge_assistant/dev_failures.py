"""Reproduce the v2 lexical development failures with passage-level evidence."""

import argparse
import json
import tempfile
from pathlib import Path

from . import application_eval, followup, service
from .answer import candidates, evidence_for
from .index import index


def diagnose(case, docs, db, operator):
    question = case["question"]
    rows = candidates(db, question, operator)[:3]
    paths = [h["path"] for h in rows]
    hits, evidence = evidence_for(rows)
    reply = service.result(
        service.lexical(question, evidence), hits, evidence, paths, {}
    )
    row = application_eval.score(case, docs, reply)
    low, high = case["bounds"]

    def relevant(hit):
        return (
            hit["path"] == case["source"] and hit["start"] <= high and low <= hit["end"]
        )

    spans = [(h["path"], h["start"], h["end"]) for h in rows]
    section = any(
        path == case["source"] and start <= high and low <= end
        for path, start, end in spans
    )
    visible = any(
        relevant(h) and any(low <= int(line) <= high for line in evidence[label])
        for label, h in hits.items()
    )
    if not case["gold"]:
        reason = None if row["abstained"] else "answered_impossible"
    elif not section:
        reason = "section_miss"
    elif not visible:
        reason = "evidence_truncated"
    elif row["abstained"]:
        reason = "selector_declined"
    else:
        reason = None if row["supported"] else "unsupported_quote"
    return {
        "id": case["id"],
        "question": question,
        "gold": case["gold"],
        "expected": [case["source"], low, high],
        "ranked": spans,
        "visible": {
            key: [hits[key]["path"], int(min(lines, key=int)), int(max(lines, key=int))]
            for key, lines in evidence.items()
        },
        "answer": reply["answer"],
        "citation": [[c["path"], c["start"], c["end"]] for c in reply["citations"]],
        "failure": reason,
    }


def run(path, operator):
    docs, cases = followup.sample(path, "dev")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work) / "corpus"
        root.mkdir()
        for name, body in docs.items():
            (root / name).write_text(body, encoding="utf-8")
        db = Path(work) / "index"
        index(root, db)
        return [r for c in cases if (r := diagnose(c, docs, db, operator))["failure"]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--operator", choices=["AND", "OR"], default="AND")
    args = parser.parse_args()
    for failure in run(args.dataset, args.operator):
        print(json.dumps(failure, ensure_ascii=False))
