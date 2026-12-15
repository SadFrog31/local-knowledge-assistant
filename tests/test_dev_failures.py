from local_knowledge_assistant.dev_failures import diagnose
from local_knowledge_assistant.index import index


def test_right_file_wrong_passage_and_false_answer(tmp_path):
    root = tmp_path / "docs"
    root.mkdir()
    docs = {"guide.md": "# West\nApple trees.\n# East\nOrange trees.\n"}
    (root / "guide.md").write_text(docs["guide.md"])
    db = tmp_path / "db"
    index(root, db)
    case = {
        "question": "orange",
        "id": "demo",
        "gold": ["Apple"],
        "source": "guide.md",
        "bounds": (2, 2),
    }
    row = diagnose(case, docs, db, "AND")
    assert row["failure"] == "section_miss"
    assert row["ranked"] == [("guide.md", 3, 4)]
    assert row["citation"] == [["guide.md", 4, 4]]
    assert (
        diagnose(case | {"gold": []}, docs, db, "AND")["failure"]
        == "answered_impossible"
    )
    assert diagnose(case | {"question": "apple"}, docs, db, "AND")["failure"] is None
