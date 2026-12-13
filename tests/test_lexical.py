import pytest

from local_knowledge_assistant.answer import candidates
from local_knowledge_assistant.lexical import index, reciprocal_rank
from local_knowledge_assistant.retrieval import search


@pytest.mark.parametrize("rank,expected", [(1, 1), (2, 0.5), (10, 0.1), (11, 0)])
def test_rank(rank, expected):
    assert reciprocal_rank(["x"] * (rank - 1) + ["id"], "id") == expected
    assert reciprocal_rank([], "missing") == 0


def test_operator(tmp_path):
    root = tmp_path / "docs"
    root.mkdir()
    for name in ["b", "a"]:
        (root / f"{name}.md").write_text("refresh_index cache")
    db = tmp_path / "db"
    index(root, db)
    for mode in ("AND", "OR"):
        with pytest.raises(ValueError):
            search(db, "  ", mode)
        for q in ["", "!!!", "absent"]:
            assert not candidates(db, q, mode)
        assert not search(db, "!!!", mode)
        assert [x["path"] for x in search(db, '"refresh_index"', mode)] == [
            "a.md",
            "b.md",
        ]
    assert not search(db, "cache encryption")
    assert len(search(db, "cache encryption", "OR")) == 2
    with pytest.raises(ValueError):
        search(db, "cache", "NOT")


def test_current_rankings_match_original(tmp_path):
    import json

    from local_knowledge_assistant.lexical import ROOT, export

    export(tmp_path, tmp_path / "db")
    for mode in ("AND", "OR"):
        original = json.loads((ROOT / "results" / f"{mode}.json").read_text())
        current = json.loads((tmp_path / f"{mode}.json").read_text())
        assert current.pop("implementation")
        assert original.pop("implementation")
        assert current == original


def test_v2_same_questions_for_vectors(tmp_path, monkeypatch):
    from local_knowledge_assistant import benchmark, embeddings

    calls = []
    monkeypatch.setattr(embeddings, "verify", lambda: None)

    def fake(inputs, trace):
        calls.extend(inputs)
        return [[1.0] + [0.0] * 767 for _ in inputs]

    monkeypatch.setattr(embeddings, "embed", fake)
    report = benchmark.run(tmp_path, vector=True)
    suite = report["capture"]["suite"]
    assert calls[-len(suite) :] == [embeddings.QUERY + q for q, _ in suite.values()]
    assert report["embedding"]["rankings"].keys() == suite.keys()
    assert report["metrics"]["vector"]["unsupported_hits"] == 6
