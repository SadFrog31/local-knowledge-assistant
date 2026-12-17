"""Local, exact retrieval for the frozen synthetic comparison."""

import hashlib
import math
import sqlite3
import struct
from contextlib import closing
from time import perf_counter

from . import ollama

MODEL = "nomic-embed-text:latest"
DIGEST = "0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f"
DOCUMENT = "search_document: "
QUERY = "search_query: "
VECTOR = struct.Struct("<768f")


def verify():
    models = ollama.request("tags").get("models")
    if isinstance(models, list):
        for m in models:
            if (
                isinstance(m, dict)
                and m.get("name") == MODEL
                and m.get("digest") == DIGEST
                and isinstance(m.get("details"), dict)
                and m["details"].get("format") == "gguf"
                and not m.get("remote_host")
                and not m.get("remote_model")
            ):
                return
    raise ollama.Failure("model_unavailable")


def normalize(values):
    if (
        not isinstance(values, (list, tuple))
        or len(values) != 768
        or any(type(x) not in (int, float) or not -1e38 < x < 1e38 for x in values)
    ):
        raise ollama.Failure("invalid_vector")
    norm = math.hypot(*values)
    if not norm:
        raise ollama.Failure("invalid_vector")
    return tuple(x / norm for x in values)


def embed(inputs, trace):
    start = perf_counter()
    trace.update(
        model=MODEL, provider_usd=0, prompt_eval_count=None, eval_count=None, error=None
    )
    try:
        data = ollama.request(
            "embed", {"model": MODEL, "input": inputs, "truncate": False}
        )
        for key in ("prompt_eval_count", "eval_count"):
            if type(data.get(key)) is int and data[key] >= 0:
                trace[key] = data[key]
        rows = data.get("embeddings")
        if (
            data.get("model") != MODEL
            or not isinstance(rows, list)
            or len(rows) != len(inputs)
        ):
            raise ollama.Failure("invalid_response")
        return [normalize(row) for row in rows]
    except ollama.Failure as exc:
        trace["error"] = str(exc)
        raise
    finally:
        trace["ms"] = round((perf_counter() - start) * 1000, 3)


def passage_key(body):
    """Stable key for a passage's vector: model digest plus document text."""
    return hashlib.sha256((DIGEST + DOCUMENT + body).encode()).hexdigest()


def prepare(db, cache, traces):
    verify()
    with closing(sqlite3.connect(db)) as conn:
        rows = conn.execute(
            "SELECT id,body FROM passages ORDER BY path,start,id"
        ).fetchall()
    texts = {pid: DOCUMENT + body for pid, body in rows}
    keys = {
        pid: hashlib.sha256((DIGEST + text).encode()).hexdigest()
        for pid, text in texts.items()
    }
    with closing(sqlite3.connect(cache)) as con, con:
        con.execute(
            "CREATE TABLE IF NOT EXISTS vectors(key TEXT PRIMARY KEY, vec BLOB)"
        )
        existing = dict(con.execute("SELECT key,vec FROM vectors"))
        missing = {key: texts[pid] for pid, key in keys.items() if key not in existing}
        for key in existing.keys() - set(keys.values()):
            con.execute("DELETE FROM vectors WHERE key=?", (key,))
        items = list(missing.items())
        for offset in range(0, len(items), 16):
            batch = items[offset : offset + 16]
            traces.append({})
            vectors = embed([text for _, text in batch], traces[-1])
            for (key, _), vec in zip(batch, vectors, strict=True):
                blob = VECTOR.pack(*vec)
                con.execute("INSERT INTO vectors VALUES(?,?)", (key, blob))
                existing[key] = blob
        return [
            (pid, normalize(VECTOR.unpack(existing[key]))) for pid, key in keys.items()
        ]


def rank(matrix, question, trace):
    (query,) = embed([QUERY + question], trace)
    return sorted(
        ((pid, math.sumprod(query, v)) for pid, v in matrix), key=lambda p: -p[1]
    )[:10]
