import asyncio
from hashlib import sha256

import httpx
import pytest

from local_knowledge_assistant import application_eval as bench
from local_knowledge_assistant.load import load


def test_span_and_quote_integrity():
    docs = {"one.md": "The desk opens at noon.\n"}
    question = {"id": "q", "source": "one.md", "gold": ["12 pm", "noon"]}
    citation = {
        "path": "one.md",
        "start": 1,
        "end": 1,
        "digest": sha256(docs["one.md"].encode()).hexdigest(),
    }
    response = {
        "retrieved": ["one.md"],
        "answer": "The desk opens at noon.",
        "citations": [citation],
    }
    result = bench.score(question, docs, response)
    assert result["intact"] and result["hit"] and result["supported"]
    assert not result["exact"] and result["f1"] == pytest.approx(2 / 5)
    wrong = bench.score(question | {"gold": ["morning"]}, docs, response)
    assert wrong["intact"] and not wrong["supported"]
    forged = bench.score(question, docs, response | {"answer": "noon"})
    assert forged["exact"] and not forged["intact"] and not forged["supported"]
    assert not bench.score(question | {"gold": []}, docs, response)["supported"]


def test_missing_provider_is_not_abstention():
    rows = [
        bench.score(
            {"id": "x", "source": "p", "gold": g}, {}, {"error": "deadline_exceeded"}
        )
        | {"ms": ms}
        for ms, g in [(1, ["a"]), (5, [])]
    ]
    summary = bench.summarize(rows)
    assert summary["correct_abstentions"] == 0 and summary["errors"] == 2
    assert summary["latency_ms"] == {"p50": 1, "p95": 5}
    assert summary["generated_tokens"] is None


def test_wrong_data(tmp_path):
    p = tmp_path / "test.json"
    p.write_text("{}")
    with pytest.raises(ValueError, match="pinned"):
        bench.dataset(p, "dev")


def test_offline_app(tmp_path):
    docs = {"a.md": "Doors close at six.\n"}
    cases = [
        {"id": "a", "question": "Doors close", "source": "a.md", "gold": ["six"]},
        {"id": "b", "question": "Tickets", "source": "a.md", "gold": []},
    ]
    report = asyncio.run(bench.evaluate(tmp_path, docs, cases, "lexical"))
    summary = report["summary"]
    assert summary["supported"] == summary["correct_abstentions"] == 1
    assert summary["hits_at_3"] == 1 and summary["errors"] == 0


def test_load_counts_rejections():
    async def run():
        def handle(r):
            return httpx.Response(200 if r.url.path == "/ready" else 429)

        async with httpx.AsyncClient(
            base_url=bench.BASE, transport=httpx.MockTransport(handle)
        ) as client:
            return await load(client, 12, 3)

    report = asyncio.run(run())
    assert report["error_rate"] == 1 and report["statuses"] == {"429": 12}
    assert report["success_latency_ms"]["p95"] is None


@pytest.mark.parametrize("split", ["dev", "held"])
def test_saved_application_results(split):
    import json
    from pathlib import Path

    report = json.loads(Path(f"eval/application-v1/{split}.json").read_text())
    rows = report["rows"]
    assert report["dataset_sha256"] == bench.DIGEST
    assert report["backend"] == "lexical"
    assert len({r["id"] for r in rows}) == len(rows) == (10 if split == "dev" else 60)
    assert sum(r["answerable"] for r in rows) == len(rows) // 2
    assert all(not r["supported"] or (r["intact"] and r["answerable"]) for r in rows)
    assert bench.summarize(rows) == report["summary"]
