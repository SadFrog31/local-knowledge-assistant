import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

LIMIT = 10


def retrieval_result(db, query, operator="AND"):
    return {
        "query_id": str(uuid4()),
        "config": {
            "engine": "fts5",
            "ranking": "bm25",
            "operator": operator,
            "limit": LIMIT,
        },
        "hits": search(db, query, operator),
    }


def search(db, query, operator="AND"):
    if operator not in ("AND", "OR"):
        raise ValueError("Invalid operator")
    terms = query.split()
    if not terms:
        raise ValueError("Enter search terms")
    expression = f" {operator} ".join(
        '"' + term.replace('"', '""') + '"' for term in terms
    )
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """SELECT id,path,start,end,body,digest,revision,dirty,committed,
            bm25(passages) AS score FROM passages JOIN files USING(path) CROSS JOIN corpus
            WHERE passages MATCH ? ORDER BY score,path,start,id LIMIT ?""",
            (expression, LIMIT),
        )
        return [
            dict(row, source_type=Path(row["path"]).suffix.lower()[1:]) for row in rows
        ]
