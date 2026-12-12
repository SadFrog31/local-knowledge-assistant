"""Condense a successful lka evaluate JSON stream to public metrics and ranks."""

import json
import sys
from pathlib import Path


def summarize(report):
    if report["config"] != json.loads(Path("eval/freeze.json").read_text()):
        raise ValueError("Not the frozen configuration")
    for engine in ("fts", "vector"):
        data = report[engine]
        if data["overall"]["errors"]:
            raise ValueError("Inspect failed calls in the full report")
        ranks = {}
        traces = []
        for row in data.pop("rows"):
            if row["trace"]:
                traces.append(row["trace"])
            if "mrr10" in row:
                rr = row["mrr10"]
                ranks.setdefault(row["id"], []).append(round(1 / rr) if rr else None)
        data["first_relevant_rank"] = ranks
        if traces:
            counts = [t["prompt_eval_count"] for t in traces]
            data["query_prompt_tokens"] = sum(counts) if None not in counts else None
            data["query_provider_usd"] = sum(t["provider_usd"] for t in traces)
    return report


if __name__ == "__main__":
    print(json.dumps(summarize(json.load(sys.stdin)), indent=2))
