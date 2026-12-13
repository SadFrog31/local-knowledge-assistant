import shutil
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

import pytest

from local_knowledge_assistant.index import index
from local_knowledge_assistant.retrieval import search


@pytest.fixture
def corpus(tmp_path):
    root = shutil.copytree(Path(__file__).parent / "fixtures", tmp_path / "docs")
    return root, tmp_path / "index.db"


def snapshot(db):
    with closing(sqlite3.connect(db)) as conn:
        return conn.execute("SELECT * FROM passages ORDER BY path,start").fetchall()


def test_baseline(corpus, capsys):
    root, db = corpus
    assert index(root, db) == {
        "changed": 4,
        "unchanged": 0,
        "removed": 0,
        "passages": 8,
    }
    assert "syntax error" in capsys.readouterr().err
    rows = snapshot(db)
    assert len({r[0] for r in rows}) == 8
    for _, path, start, end, body in rows:
        assert body == "".join(
            (root / path).read_text().splitlines(True)[start - 1 : end]
        )
    for query, path, start, end in [
        ("cache invalidation", "guide/cache.md", 3, 5),
        ("capacity", "guide/cache.md", 6, 7),
        ("storage guide", "guide/cache.md", 1, 2),
        ("snapshots", "notes.md", 1, 1),
        ("unfinished", "broken.py", 1, 1),
        ("refresh_index", "store.py", 4, 8),
        ("ledger", "store.py", 9, 10),
        ("utilities", "store.py", 1, 3),
    ]:
        hit = search(db, query)[0]
        assert (hit["path"], hit["start"], hit["end"]) == (path, start, end)
        assert hit["revision"] is None
    assert search(db, "cache OR snapshots") == []
    assert index(root, db) == {
        "changed": 0,
        "unchanged": 4,
        "removed": 0,
        "passages": 8,
    }
    assert snapshot(db) == rows
    other = db.with_suffix(".other")
    index(root, other)
    assert snapshot(other) == rows


def test_updates(corpus):
    root, db = corpus
    index(root, db)
    (root / "guide/cache.md").write_text("Replacement")
    (root / "broken.py").unlink()
    (root / "notes.md").rename(root / "new.md")
    assert index(root, db) == {
        "changed": 2,
        "unchanged": 1,
        "removed": 2,
        "passages": 5,
    }
    assert not search(db, "cache")
    assert not search(db, "unfinished")
    assert search(db, "replacement")
    assert [r["path"] for r in search(db, "snapshots")] == ["new.md"]
    assert {row[1] for row in snapshot(db)} == {"new.md", "guide/cache.md", "store.py"}


def test_rollback(corpus):
    root, db = corpus
    index(root, db)
    before = snapshot(db)
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("""CREATE TRIGGER abort_delete BEFORE DELETE ON files
            BEGIN SELECT RAISE(ABORT,'injected failure'); END""")
    (root / "notes.md").write_text("Replacement")
    (root / "broken.py").unlink()
    with pytest.raises(sqlite3.IntegrityError, match="injected failure"):
        index(root, db)
    assert snapshot(db) == before
    assert search(db, "snapshots") and not search(db, "replacement")
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("DROP TRIGGER abort_delete")
    assert index(root, db)["changed"] == 1
    assert search(db, "replacement")


def test_boundaries(corpus, tmp_path):
    root, db = corpus
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "external.md").write_text("marker")
    (root / "link").symlink_to(outside)
    (root / "link.md").symlink_to(outside / "external.md")
    (root / "internal.py").symlink_to(root / "store.py")
    (root / "loop").symlink_to(root)
    for name in [
        ".env.md",
        "credentials.py",
        ".git/file.md",
        "build/b.py",
        "node_modules/a.md",
        "private_key.md",
    ]:
        path = root / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("marker")
    (root / "binary.md").write_bytes(b"marker\x00")
    (root / "invalid.py").write_bytes(b"marker\xff")
    assert index(root, db)["changed"] == 4
    assert not search(db, "marker")
    with pytest.raises(ValueError):
        index(root / "link", db.with_suffix(".other"))
    with pytest.raises(ValueError):
        index(outside, db)


def test_order_and_fences(corpus):
    root, db = corpus
    for path in ["z.md", "a.md"]:
        (root / path).write_text("# Example\n~~~\n# literal\n~~~\n## End\n")
    index(root, db)
    assert [(r["path"], r["end"]) for r in search(db, "literal")] == [
        ("a.md", 4),
        ("z.md", 4),
    ]


def test_git_revision(corpus, tmp_path):
    root, db = corpus

    def git(*args):
        return (
            subprocess.check_output(["git", "-C", str(tmp_path), *args])
            .decode()
            .strip()
        )

    git("init", "-q")
    git("add", "docs")
    git(
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "--no-gpg-sign",
        "-qm",
        "fixture",
    )
    (tmp_path / ".git/info/exclude").write_text("index.db\n")
    index(root, db)
    hit = search(db, "snapshots")[0]
    assert (hit["revision"], hit["dirty"], hit["committed"]) == (
        git("rev-parse", "HEAD"),
        0,
        1,
    )
    (root / "notes.md").write_text("Changed snapshots")
    index(root, db)
    hit = search(db, "snapshots")[0]
    assert hit["dirty"] and not hit["committed"]


def test_symlink_in_root_path(corpus, tmp_path):
    root, db = corpus
    alias = tmp_path / "alias"
    alias.symlink_to(root)
    with pytest.raises(ValueError):
        index(alias / "guide", db)
    assert not db.exists()


def test_bom_and_multiline_decorator(corpus, capsys):
    root, db = corpus
    (root / "decorated.py").write_text(
        "prefix = 1\n@(\n    wrap\n)\ndef decorated(): pass\n", encoding="utf-8-sig"
    )
    (root / "intro.md").write_text("# First\n## Second\n", encoding="utf-8-sig")
    index(root, db)
    assert "decorated.py" not in capsys.readouterr().err
    hit = search(db, "decorated")[0]
    assert (hit["start"], hit["end"]) == (2, 5)
    assert hit["body"].startswith("@(")
    assert search(db, "first")[0]["body"] == "# First\n"


def test_legacy_index_refresh(corpus):
    root, db = corpus
    index(root, db)
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("PRAGMA user_version=0")
        conn.execute("UPDATE passages SET body='obsolete' WHERE path='notes.md'")
    index(root, db)
    assert search(db, "snapshots")
    assert not search(db, "obsolete")
    assert index(root, db)["unchanged"] == 4


def test_cli_result(corpus):
    import json

    root, db = corpus
    cmd = ["lka", "--db", str(db)]
    subprocess.run([*cmd, "index", str(root)], check=True)
    for term in ["snapshots", "absent"]:
        result = json.loads(subprocess.check_output([*cmd, "search", term]))
        assert result["query_id"]
        assert result["config"] == {
            "engine": "fts5",
            "ranking": "bm25",
            "operator": "AND",
            "limit": 10,
        }
        assert len(result["hits"]) == int(term == "snapshots")


def test_form_feed_before_decorator(corpus):
    root, db = corpus
    source = "prefix = 1\n \f@staticmethod\ndef decorated(): pass\n"
    (root / "form.py").write_text(source)
    index(root, db)
    hit = search(db, "decorated")[0]
    assert (hit["start"], hit["end"]) == (2, 3)
    assert hit["body"] == source.partition("\n")[2]
