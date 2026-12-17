"""Small-corpus distributional retrieval using passage co-occurrence."""

import math
import os
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing

from . import embeddings, vectorstore
from .retrieval import LIMIT


def vector(words, weights):
    raw = {
        w: (1 + math.log(n)) * weights[w]
        for w, n in Counter(words).items()
        if w in weights
    }
    norm = math.sqrt(sum(x * x for x in raw.values()))
    return {w: x / norm for w, x in raw.items()}


def dot(left, right):
    return sum(x * right.get(w, 0) for w, x in left.items())


class ContextIndex:
    """One read-only corpus per worker. Restart after reindexing."""

    def __init__(self, db, tokenize, *, dense=False):
        self.tokenize = tokenize
        with closing(
            sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
        ) as conn:
            conn.row_factory = sqlite3.Row
            self.rows = {
                r["id"]: dict(r)
                for r in conn.execute(
                    """SELECT id,path,start,end,body,digest,revision,dirty,committed
                FROM passages JOIN files USING(path) CROSS JOIN corpus ORDER BY path,start,id"""
                )
            }
        self.dense = dense
        if dense:
            embeddings.verify()
            self.matrix = []
            keys = list(self.rows)
            for start in range(0, len(keys), 16):
                batch = keys[start : start + 16]
                values = embeddings.embed(
                    [embeddings.DOCUMENT + self.rows[k]["body"] for k in batch], {}
                )
                self.matrix.extend(zip(batch, values, strict=True))
            # Default: rank in process exactly as before. Qdrant is opt-in.
            # An empty index has nothing to store; rank() then returns [].
            self.store = None
            if self.matrix and os.environ.get("LKA_VECTOR_STORE", "exact") != "exact":
                items = [
                    (pid, embeddings.passage_key(self.rows[pid]["body"]), vec)
                    for pid, vec in self.matrix
                ]
                self.store = vectorstore.from_env(
                    vectorstore.snapshot_collection(items)
                )
                self.store.ensure(items)
            return
        texts = {key: tokenize(r["body"]) for key, r in self.rows.items()}
        df = Counter(w for words in texts.values() for w in set(words))
        self.weights = {
            w: 1 + math.log((1 + len(texts)) / (1 + n)) for w, n in df.items()
        }
        self.vectors = {
            key: vector(words, self.weights) for key, words in texts.items()
        }

    def rank(self, question):
        if self.dense:
            embeddings.verify()
            if self.store is not None:
                (query,) = embeddings.embed([embeddings.QUERY + question], {})
                return [pid for pid, _ in self.store.search(query, 10)]
            return [pid for pid, _ in embeddings.rank(self.matrix, question, {})]
        # Project the query into passage space and back into term space.
        # Related terms can retrieve a passage sharing no query tokens.
        query = vector(self.tokenize(question), self.weights)
        context = defaultdict(float)
        for doc in self.vectors.values():
            similarity = dot(query, doc)
            if similarity:
                for word, value in doc.items():
                    context[word] += similarity * value
        scores = {key: dot(v, context) for key, v in self.vectors.items()}
        return [
            key
            for key in sorted(scores, key=scores.get, reverse=True)
            if scores[key] > 0
        ][:LIMIT]

    def check_snapshot(self, db):
        with closing(
            sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
        ) as conn:
            if {
                r[0] for r in conn.execute("SELECT id FROM passages")
            } != self.rows.keys():
                raise sqlite3.DatabaseError("Restart after reindexing")

    def fuse(self, question, lexical, db):
        self.check_snapshot(db)
        scores = defaultdict(float)
        for ranking in ([r["id"] for r in lexical], self.rank(question)):
            for position, key in enumerate(ranking, 1):
                if key not in self.rows:
                    raise sqlite3.DatabaseError("Index changed")
                scores[key] += 1 / (60 + position)
        return [self.rows[k] for k in sorted(scores, key=scores.get, reverse=True)[:3]]
