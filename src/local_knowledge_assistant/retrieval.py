import sqlite3
from contextlib import closing
from pathlib import Path


def search(db, query):
    terms = query.split()
    if not terms:
        raise ValueError("Enter search terms")
    expression = " AND ".join('"' + term.replace('"', '""') + '"' for term in terms)
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """SELECT id,path,start,end,body,digest,revision,dirty,committed,
            bm25(passages) AS score FROM passages JOIN files USING(path) CROSS JOIN corpus
            WHERE passages MATCH ? ORDER BY score,path,start,id LIMIT 10""",
            (expression,),
        )
        return [
            dict(row, source_type=Path(row["path"]).suffix.lower()[1:]) for row in rows
        ]
