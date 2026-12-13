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
