import json
import math
import os
import random
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from local_knowledge_assistant import embeddings, hybrid, vectorstore
from local_knowledge_assistant.index import index
from local_knowledge_assistant.ollama import Failure


def unit(values):
    norm = math.hypot(*values)
    return tuple(v / norm for v in values)


def random_items(n, dim=8, seed=1):
    rng = random.Random(seed)
    return [
        (pid, f"key-{pid}", unit([rng.gauss(0, 1) for _ in range(dim)]))
        for pid in range(n)
    ]


class FakeQdrant:
    """Minimal in-memory Qdrant REST emulation with exact cosine search."""

    def __init__(self):
        self.collections = {}
        self.calls = []
        self.override = None
        self.patches = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def _reply(self, status, body):
                payload = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def _handle(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length)) if length else None
                fake.calls.append((self.command, self.path, body))
                if fake.override:
                    return self._reply(*fake.override)
                parts = self.path.split("?")[0].strip("/").split("/")
                name = parts[1]
                ok = {"status": "ok", "result": True}
                if parts[2:] == [] and self.command == "DELETE":
                    fake.collections.pop(name, None)
                    return self._reply(200, ok)
                if parts[2:] == [] and self.command == "PUT":
                    fake.collections[name] = {}
                    return self._reply(200, ok)
                points = fake.collections.get(name)
                if points is None:
                    return self._reply(404, {"status": {"error": "not found"}})
                if parts[2:] == [] and self.command == "PATCH":
                    fake.patches.append(body)
                    return self._reply(200, ok)
                if parts[2:] == [] and self.command == "GET":
                    info = {
                        "status": "green",
                        "indexed_vectors_count": len(points),
                        "config": {"hnsw_config": {"m": 16, "ef_construct": 100}},
                    }
                    return self._reply(200, {"status": "ok", "result": info})
                if parts[2:] == ["points"] and self.command == "PUT":
                    for p in body["points"]:
                        points[p["id"]] = p
                    return self._reply(200, ok)
                if parts[2:] == ["points", "count"]:
                    return self._reply(
                        200, {"status": "ok", "result": {"count": len(points)}}
                    )
                if parts[2:] == ["points", "query"]:
                    q = unit(body["query"])
                    scored = sorted(
                        (
                            {
                                "id": p["id"],
                                "score": sum(
                                    a * b for a, b in zip(q, unit(p["vector"]))
                                ),
                                "payload": p["payload"],
                            }
                            for p in points.values()
                        ),
                        key=lambda h: -h["score"],
                    )[: body["limit"]]
                    return self._reply(
                        200, {"status": "ok", "result": {"points": scored}}
                    )
                return self._reply(400, {"status": {"error": "unsupported"}})

            do_GET = do_PUT = do_POST = do_DELETE = do_PATCH = _handle

            def log_message(self, format, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def qdrant():
    fake = FakeQdrant()
    yield fake
    fake.close()


def test_exact_store_matches_embeddings_rank(monkeypatch):
    items = random_items(50, dim=768)
    query = items[7][2]
    monkeypatch.setattr(embeddings, "embed", lambda inputs, trace: [query])
    expected = embeddings.rank([(pid, v) for pid, _, v in items], "q", {})
    store = vectorstore.ExactStore()
    store.load(items)
    assert store.search(query, 10) == expected


def test_qdrant_load_and_search(qdrant):
    items = random_items(600)
    store = vectorstore.QdrantStore(qdrant.url)
    store.load(items, batch=256)
    assert store.count() == 600
    puts = [c for c in qdrant.calls if c[0] == "PUT" and "/points" in c[1]]
    assert len(puts) == 3  # 256 + 256 + 88
    exact = vectorstore.ExactStore()
    exact.load(items)
    query = items[3][2]
    assert [p for p, _ in store.search(query, 10)] == [
        p for p, _ in exact.search(query, 10)
    ]
    query_call = qdrant.calls[-1][2]
    assert query_call["params"] == {"exact": False} and query_call["limit"] == 10


def test_reload_is_idempotent(qdrant):
    items = random_items(20)
    store = vectorstore.QdrantStore(qdrant.url)
    store.load(items)
    first = set(qdrant.collections["lka_passages"])
    store.load(items, recreate=False)
    assert set(qdrant.collections["lka_passages"]) == first
    assert store.count() == 20


def test_string_pids_round_trip(qdrant):
    # Regression: index passage ids are SQLite TEXT digests, not ints.
    items = [(f"{pid:064x}", key, vec) for pid, key, vec in random_items(30)]
    store = vectorstore.QdrantStore(qdrant.url)
    store.load(items)
    exact = vectorstore.ExactStore()
    exact.load(items)
    query = items[5][2]
    hits = store.search(query, 10)
    assert all(type(p) is str for p, _ in hits)
    assert [p for p, _ in hits] == [p for p, _ in exact.search(query, 10)]


def test_identical_texts_stay_separate_points(qdrant):
    # Regression: same passage key (same text) must not overwrite another pid.
    vec = unit([1.0, 0.0, 0.0])
    store = vectorstore.QdrantStore(qdrant.url)
    store.load([("a", "same-key", vec), ("b", "same-key", vec)])
    assert store.count() == 2
    assert {p for p, _ in store.search(vec, 10)} == {"a", "b"}


@pytest.mark.parametrize(
    "url",
    [
        "http://qdrant.example.com:6333",
        "https://127.0.0.1:6333",
        "http://user:pw@127.0.0.1:6333",
        "http://127.0.0.1:6333/prefix",
        "http://127.0.0.1:6333?x=1",
    ],
)
def test_refuses_non_loopback_or_unusual_urls(url):
    with pytest.raises(Failure, match="vector_store_config"):
        vectorstore.QdrantStore(url)


@pytest.mark.parametrize(
    ("override", "code"),
    [
        ((500, {"status": {"error": "boom"}}), "vector_store_rejected"),
        ((200, b"not json"), "vector_store_invalid"),
        ((200, {"status": {"error": "x"}}), "vector_store_rejected"),
        (
            (200, {"status": "ok", "result": {"points": [{"id": 1}]}}),
            "vector_store_invalid",
        ),
    ],
)
def test_error_mapping(qdrant, override, code):
    store = vectorstore.QdrantStore(qdrant.url)
    qdrant.override = override
    with pytest.raises(Failure) as excinfo:
        store.search((1.0, 0.0), 3)
    assert str(excinfo.value) == code


def test_unreachable_server():
    store = vectorstore.QdrantStore("http://127.0.0.1:9", timeout=2)
    with pytest.raises(Failure, match="vector_store_unavailable"):
        store.search((1.0, 0.0), 3)


def test_from_env(monkeypatch):
    monkeypatch.delenv("LKA_VECTOR_STORE", raising=False)
    assert isinstance(vectorstore.from_env(), vectorstore.ExactStore)
    monkeypatch.setenv("LKA_VECTOR_STORE", "qdrant")
    assert isinstance(vectorstore.from_env(), vectorstore.QdrantStore)
    monkeypatch.setenv("LKA_VECTOR_STORE", "faiss")
    with pytest.raises(Failure, match="vector_store_config"):
        vectorstore.from_env()


def fake_embed(inputs, trace):
    # Deterministic 768-d vectors derived from text, normalized like Ollama's.
    out = []
    for text in inputs:
        rng = random.Random(
            text.removeprefix(embeddings.QUERY).removeprefix(embeddings.DOCUMENT)[:40]
        )
        out.append(unit([rng.gauss(0, 1) for _ in range(768)]))
    return out


def test_dense_context_index_same_ranking_with_qdrant(tmp_path, monkeypatch, qdrant):
    db = tmp_path / "index.sqlite"
    index(Path("tests/fixtures"), db)
    monkeypatch.setattr(embeddings, "verify", lambda: None)
    monkeypatch.setattr(embeddings, "embed", fake_embed)
    monkeypatch.delenv("LKA_VECTOR_STORE", raising=False)
    exact = hybrid.ContextIndex(db, str.split, dense=True)
    assert exact.store is None
    monkeypatch.setenv("LKA_VECTOR_STORE", "qdrant")
    monkeypatch.setenv("LKA_QDRANT_URL", qdrant.url)
    remote = hybrid.ContextIndex(db, str.split, dense=True)
    assert remote.store is not None
    for question in ("cache invalidation", "token budget", "retry policy"):
        assert remote.rank(question) == exact.rank(question)


def test_benchmark_qdrant_rankings_match_exact(tmp_path, monkeypatch, qdrant):
    from local_knowledge_assistant import benchmark

    monkeypatch.setattr(embeddings, "verify", lambda: None)
    monkeypatch.setattr(embeddings, "embed", fake_embed)
    store = vectorstore.QdrantStore(qdrant.url, collection="lka_benchmark", exact=True)
    report = benchmark.run(tmp_path, vector=True, store=store)
    assert report["store"]["rankings"] == report["embedding"]["rankings"]
    assert report["metrics"]["qdrant"] == report["metrics"]["vector"]
    assert report["store"]["exact"] is True
    assert qdrant.calls[-1][2]["params"] == {"exact": True}


def test_benchmark_default_has_no_store(tmp_path):
    from local_knowledge_assistant import benchmark

    report = benchmark.run(tmp_path)
    assert "store" not in report and set(report["metrics"]) == {"AND", "OR"}


def test_scale_study_small(qdrant):
    from local_knowledge_assistant import scale

    run = scale.study(300, dim=16, queries=8, url=qdrant.url, warmup=2, poll=0)
    assert run["n"] == 300
    # The fake answers HNSW queries exactly, so both recalls must be perfect.
    assert run["qdrant_hnsw"]["recall_at_10"] == 1.0
    assert run["qdrant_exact"]["recall_at_10"] == 1.0
    assert run["hnsw_config"] == {"m": 16, "ef_construct": 100}
    assert "lka_scale" not in qdrant.collections  # cleaned up
    assert qdrant.patches == [{"optimizers_config": {"indexing_threshold": 1000}}]


def test_scale_recall():
    from local_knowledge_assistant import scale

    exact = [[(i, 0.0) for i in range(10)]]
    approx = [[(i, 0.0) for i in range(3, 13)]]
    assert scale.recall(approx, exact, 10) == 0.7


@pytest.mark.skipif(
    os.environ.get("LKA_QDRANT_TEST") != "1",
    reason="needs a running Qdrant (docker compose --profile vector up -d)",
)
def test_real_qdrant_matches_exact():
    items = random_items(2000, dim=64, seed=7)
    store = vectorstore.QdrantStore(collection="lka_integration_test", exact=True)
    store.load(items)
    exact = vectorstore.ExactStore()
    exact.load(items)
    for i in (0, 10, 999):
        q = items[i][2]
        assert [p for p, _ in store.search(q, 10)] == [
            p for p, _ in exact.search(q, 10)
        ]
    store._call("DELETE", store._base())
