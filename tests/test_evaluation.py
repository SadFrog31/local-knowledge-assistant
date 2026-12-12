import json
import shutil
import sqlite3
from contextlib import closing

import pytest

from local_knowledge_assistant import embeddings as emb
from local_knowledge_assistant import evaluation as ev
from local_knowledge_assistant import ollama
from local_knowledge_assistant.index import index


def test_groups_cutoffs_and_misses():
    assert ev.score([], ["noise"]) == {}
    assert ev.score([{"a", "b"}, {"c"}], ["x", "b", "a", "c"]) == {
        "r1": 0,
        "r3": 0.5,
        "r5": 1,
        "mrr10": 0.5,
    }
    assert ev.score([{"a"}], ["x"] * 10 + ["a"])["mrr10"] == 0


def test_frozen_dataset(tmp_path):
    lookup, stats = ev.snapshot(ev.ROOT, tmp_path, tmp_path / "db")
    assert stats["removed"] == 1
    assert len(lookup) == 192
    splits = ev.labels(ev.ROOT, lookup)
    assert [len(v) for v in splits.values()] == [50, 100]
    assert sum(c["answerable"] for c in splits["held"]) == 80
    bad = tmp_path / "bad"
    shutil.copytree(ev.ROOT, bad)
    (bad / "corpus/bakery.md").write_text("stale")
    with pytest.raises(ValueError, match="checksum"):
        ev.snapshot(bad, tmp_path, tmp_path / "db")
    path = bad / "held.jsonl"
    rows = path.read_text().splitlines()
    rows[0] = json.dumps(dict(json.loads(rows[0]), family="bakery"))
    path.write_text("\n".join(rows))
    with pytest.raises(ValueError, match="leakage"):
        ev.labels(bad, lookup)


def test_policy():
    def result(r3, exact=1, p95=1000):
        return {
            "overall": {
                "r1": 0.6,
                "r3": r3,
                "r5": 0.9,
                "mrr10": 0.7,
                "p95_ms": p95,
                "errors": 0,
            },
            "categories": {"exact": {"r3": exact}},
        }

    base = result(0.8)
    assert ev.compare(base, result(0.85, 0.95))["adopt"]
    for vec in (result(0.84), result(0.9, 0.94), result(0.9, p95=1001)):
        assert not ev.compare(base, vec)["adopt"]


@pytest.mark.parametrize("value", [[0] * 768, [float("nan")] * 768, [True] * 768, [1]])
def test_bad_vectors(monkeypatch, value):
    monkeypatch.setattr(
        ollama, "request", lambda *args: {"model": emb.MODEL, "embeddings": [value]}
    )
    trace = {}
    with pytest.raises(ollama.Failure):
        emb.embed(["do not log"], trace)
    assert trace["error"] == "invalid_vector"
    assert "do not log" not in str(trace)


def test_cache_rank_and_invalidate(tmp_path, monkeypatch):
    root = tmp_path / "docs"
    root.mkdir()
    db = tmp_path / "db"
    cache = tmp_path / "cache"
    first = root / "first.md"
    second = root / "second.md"
    first.write_text("apple")
    second.write_text("banana")

    def fake(endpoint, payload=None):
        if endpoint == "tags":
            return {
                "models": [
                    {
                        "name": emb.MODEL,
                        "digest": emb.DIGEST,
                        "details": {"format": "gguf"},
                    }
                ]
            }
        assert endpoint == "embed" and not payload["truncate"]
        return {
            "model": emb.MODEL,
            "prompt_eval_count": 3,
            "embeddings": [
                [0] * 766 + ([3, 0] if "banana" in text else [0, 2])
                for text in payload["input"]
            ],
        }

    monkeypatch.setattr(ollama, "request", fake)
    index(root, db)
    traces = []
    matrix = emb.prepare(db, cache, traces)
    assert matrix == emb.prepare(db, cache, traces)
    assert len(traces) == 1 and traces[0]["prompt_eval_count"] == 3
    assert emb.rank(matrix, "banana", {}) == [(matrix[1][0], 1), (matrix[0][0], 0)]
    first.write_text("plum")
    second.unlink()
    index(root, db)
    updated = emb.prepare(db, cache, traces)
    assert len(traces) == 2 and len(updated) == 1 and updated[0] not in matrix
    monkeypatch.setattr(emb, "DOCUMENT", "different: ")
    emb.prepare(db, cache, traces)
    assert len(traces) == 3
    with closing(sqlite3.connect(cache)) as con:
        assert con.execute("SELECT COUNT(*) FROM vectors").fetchone() == (1,)


@pytest.mark.parametrize("change", [{"remote_host": "remote"}, {"digest": "wrong"}])
def test_local_pin(monkeypatch, change):
    model = {"name": emb.MODEL, "digest": emb.DIGEST, "details": {"format": "gguf"}}
    monkeypatch.setattr(ollama, "request", lambda _: {"models": [model | change]})
    with pytest.raises(ollama.Failure, match="model_unavailable"):
        emb.verify()


def test_held_guard(monkeypatch, tmp_path):
    monkeypatch.setattr(ollama, "request", lambda _: {"version": "different"})
    monkeypatch.setattr(ev, "ROOT", ev.ROOT.resolve())
    monkeypatch.chdir(tmp_path)
    (tmp_path / "eval").mkdir()
    (tmp_path / "eval/freeze.json").write_text("{}")
    with pytest.raises(ValueError, match="freeze"):
        ev.evaluate("held")
