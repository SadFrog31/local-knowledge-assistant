"""Offline consistency checks for the recorded live and loopback runs."""

import json
from pathlib import Path

import pytest

from local_knowledge_assistant import application_eval as bench


@pytest.mark.parametrize("split", ["dev", "held"])
def test_saved_ollama_comparison(split):
    def read(directory):
        return json.loads((Path("eval") / directory / f"{split}.json").read_text())

    baseline = read("application-v1")
    live = read("application-v1-ollama")
    rows = live["rows"]
    assert live["dataset_sha256"] == bench.DIGEST
    assert live["split"] == split and live["backend"] == "ollama"
    assert live["transport"] == baseline["transport"]
    assert live["provider"] == {
        "configured_model": "qwen3.5:9b",
        "transport": "wsl",
        "measurements": {
            key: len(rows)
            for key in ("first_token_ms", "prompt_eval_count", "eval_count")
        },
    }
    pairs = list(zip(baseline["rows"], rows, strict=True))
    for before, after in pairs:
        assert before.keys() == after.keys()
        for key in ("id", "answerable", "hit"):
            assert before[key] == after[key]
        assert after["answered"] and after["intact"] and not after["abstained"]
        assert after["error"] is None
        assert not after["supported"] or after["answerable"]
        assert 0 <= after["first_token_ms"] <= after["ms"]
        assert after["prompt_eval_count"] > 0 and after["eval_count"] > 0
    assert bench.summarize(rows) == live["summary"]
    if split == "held":
        assert sum(b["supported"] and not a["supported"] for a, b in pairs) == 9
        assert sum(a["supported"] and not b["supported"] for a, b in pairs) == 2
        old, new = baseline["summary"], live["summary"]
        assert new["mean_token_f1"] > old["mean_token_f1"]
        assert new["correct_abstentions"] == 0 < old["correct_abstentions"]


def test_saved_loopback_load_accounting():
    report = json.loads(Path("eval/application-v1-http/load.json").read_text())
    assert report["transport"] == "HTTP loopback"
    assert report["concurrency"] == 4
    assert report["requests"] == 200
    assert report["statuses"] == {"200": report["requests"]}
    assert report["error_rate"] == 0
    assert report["seconds"] > 0
    assert report["successful_per_second"] == pytest.approx(
        report["requests"] / report["seconds"]
    )
    latency = report["latency_ms"]
    assert latency == report["success_latency_ms"]
    assert 0 < latency["p50"] <= latency["p95"] <= report["seconds"] * 1000
