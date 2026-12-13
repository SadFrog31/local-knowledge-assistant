"""Check the documented demo and published measurements without inference."""

import json
import subprocess
from pathlib import Path
from statistics import mean

import pytest


def test_offline_demo(tmp_path):
    def run(*args, stdin=None):
        output = subprocess.run(
            ["lka", "--db", str(tmp_path / "demo.sqlite"), *args],
            input=stdin,
            text=True,
            capture_output=True,
            check=True,
        )
        return json.loads(output.stdout)

    assert run("index", "tests/fixtures") == {
        "changed": 4,
        "unchanged": 0,
        "removed": 0,
        "passages": 8,
        "skipped": {"extension": 1, "sensitive_name": 1},
    }
    for query, path, start, end in [
        ("cache invalidation", "guide/cache.md", 3, 5),
        ("refresh_index", "store.py", 4, 8),
    ]:
        (hit,) = run("search", query)["hits"]
        assert (hit["path"], hit["start"], hit["end"]) == (path, start, end)
    assert run("index", "tests/fixtures") == {
        "changed": 0,
        "unchanged": 4,
        "removed": 0,
        "passages": 8,
        "skipped": {"extension": 1, "sensitive_name": 1},
    }
    assert run("ask", "-", stdin="unicorns\n") == {
        "answer": "not found",
        "citations": [],
        "abstained": True,
        "model": None,
    }


@pytest.mark.parametrize("split", ["dev", "held"])
def test_published_scores(split):
    root = Path("eval")
    report = json.loads((root / "results" / f"{split}.json").read_text())
    assert report["split"] == split
    assert report["config"] == json.loads((root / "freeze.json").read_text())
    cases = [
        json.loads(line)
        for line in (root / "v1" / f"{split}.jsonl").read_text().splitlines()
    ]
    for engine in ("fts", "vector"):
        data = report[engine]
        ranks = data["first_relevant_rank"]
        assert set(ranks) == {case["id"] for case in cases if case["answerable"]}
        assert all(len(values) == 3 for values in ranks.values())
        flat = [rank for values in ranks.values() for rank in values]
        assert all(rank is None or 1 <= rank <= 10 for rank in flat)
        metrics = data["overall"]
        assert metrics["queries"] == 3 * len(cases)
        for k in (1, 3, 5):
            assert metrics[f"r{k}"] == pytest.approx(
                mean(rank is not None and rank <= k for rank in flat)
            )
        assert metrics["mrr10"] == pytest.approx(
            mean(1 / rank if rank else 0 for rank in flat)
        )


def test_private_index_setup(tmp_path):
    db = tmp_path / "indexes" / "lka.sqlite"
    subprocess.run(
        ["lka", "--db", str(db), "index", "tests/fixtures"],
        check=True,
        umask=0o077,
        capture_output=True,
    )
    assert db.parent.stat().st_mode & 0o777 == 0o700
    assert db.stat().st_mode & 0o777 == 0o600


def test_embedding_transport(monkeypatch):
    from local_knowledge_assistant import embeddings, ollama

    def send(command, **kwargs):
        assert command[:4] == [
            "/mnt/c/Windows/System32/curl.exe",
            "-q",
            "--noproxy",
            "*",
        ]
        assert command[-1] == "http://127.0.0.1:11434/api/embed"
        assert not kwargs.get("shell")
        assert "--location" not in command and "-L" not in command
        assert "synthetic marker" not in str(command)
        assert json.loads(kwargs["input"])["input"] == ["synthetic marker"]
        return subprocess.CompletedProcess(command, 22, b"synthetic marker")

    monkeypatch.setenv("LKA_OLLAMA_TRANSPORT", "wsl")
    monkeypatch.setattr(ollama.subprocess, "run", send)
    trace = {}
    with pytest.raises(ollama.Failure, match="request_failed"):
        embeddings.embed(["synthetic marker"], trace)
    assert trace["error"] == "request_failed"
    assert "synthetic marker" not in str(trace)
