"""Vector stores for the experimental dense retrieval path.

`exact` (default) ranks in process with the same cosine scoring as
`embeddings.rank`. `qdrant` uses a local Qdrant server over its REST API
(standard library only), loopback only:

  LKA_VECTOR_STORE  exact | qdrant
  LKA_QDRANT_URL    default http://127.0.0.1:6333

Points are keyed by a UUID derived from the passage id and key, so loading the same
corpus twice is idempotent. The app names each collection after its point set
(`snapshot_collection`) and never deletes it. Only fixed error codes leave this module, as
`ollama.Failure`; passages and queries are never logged.
"""

import hashlib
import http.client
import json
import math
import os
import urllib.parse
import uuid

from .ollama import Failure

DEFAULT_URL = "http://127.0.0.1:6333"
LOOPBACK = {"127.0.0.1", "::1", "localhost"}
MAX_RESPONSE = 64 * 1024 * 1024
NAMESPACE = uuid.UUID("5d1f6a52-0d43-4c5c-9a3e-6f2b1f0c7a11")


def point_id(pid, key):
    """Deterministic point UUID. The pid is included so identical passage
    texts (same key) stay separate points instead of overwriting each other."""
    return str(uuid.uuid5(NAMESPACE, f"{type(pid).__name__}:{pid}\0{key}"))


class ExactStore:
    """Brute-force cosine over normalized vectors, as in embeddings.rank."""

    name = "exact"

    def __init__(self):
        self.matrix = []

    def load(self, items):
        """items: iterable of (passage_id, key, vector); key is unused here."""
        self.matrix = [(pid, vec) for pid, _key, vec in items]

    def search(self, query, limit=10):
        return sorted(
            ((pid, math.sumprod(query, v)) for pid, v in self.matrix),
            key=lambda p: -p[1],
        )[:limit]


class QdrantStore:
    name = "qdrant"

    def __init__(self, url=None, collection="lka_passages", timeout=30, exact=False):
        raw = url or os.environ.get("LKA_QDRANT_URL", "").strip() or DEFAULT_URL
        parsed = urllib.parse.urlsplit(raw)
        if (
            parsed.scheme != "http"
            or parsed.hostname not in LOOPBACK
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path.strip("/")
        ):
            raise Failure("vector_store_config")
        self.host = parsed.hostname
        self.port = parsed.port or 6333
        self.collection = collection
        self.timeout = timeout
        self.exact = exact

    def _send(self, method, path, body):
        """One HTTP request over a fresh loopback connection: (status, raw)."""
        conn = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        try:
            headers = {"Content-Type": "application/json"} if body else {}
            conn.request(method, path, body, headers)
            response = conn.getresponse()
            return response.status, response.read(MAX_RESPONSE + 1)
        except TimeoutError:
            raise Failure("vector_store_timeout") from None
        except (OSError, http.client.HTTPException):
            raise Failure("vector_store_unavailable") from None
        finally:
            conn.close()

    def _call(self, method, path, payload=None):
        body = None if payload is None else json.dumps(payload).encode()
        status, raw = self._send(method, path, body)
        if len(raw) > MAX_RESPONSE:
            raise Failure("vector_store_invalid")
        if status == 404:
            # A missing collection is an answer for GET/DELETE, an error otherwise.
            if method in ("GET", "DELETE"):
                return None
            raise Failure("vector_store_missing")
        if status != 200:
            raise Failure("vector_store_rejected")
        try:
            data = json.loads(raw)
        except ValueError:
            raise Failure("vector_store_invalid") from None
        if not isinstance(data, dict) or data.get("status") != "ok":
            raise Failure("vector_store_rejected")
        return data.get("result")

    def _base(self):
        return "/collections/" + urllib.parse.quote(self.collection, safe="")

    def info(self):
        """Collection info (status, indexed_vectors_count, config) or None."""
        result = self._call("GET", self._base())
        if result is not None and not isinstance(result, dict):
            raise Failure("vector_store_invalid")
        return result

    def recreate(self, dim):
        self._call("DELETE", self._base())
        self._call(
            "PUT",
            self._base(),
            {"vectors": {"size": dim, "distance": "Cosine"}},
        )

    def load(self, items, *, batch=256, recreate=True):
        items = list(items)
        if not items:
            raise Failure("vector_store_empty")
        if recreate:
            self.recreate(len(items[0][2]))
        for start in range(0, len(items), batch):
            points = [
                {
                    "id": point_id(pid, key),
                    "vector": list(vec),
                    "payload": {"pid": pid},
                }
                for pid, key, vec in items[start : start + batch]
            ]
            self._call("PUT", self._base() + "/points?wait=true", {"points": points})

    def ensure(self, items, *, batch=256):
        """Load items unless the collection already holds all of them.

        Never deletes, so other processes using the same collection keep
        working. Returns True if points were written.
        """
        items = list(items)
        if not items:
            raise Failure("vector_store_empty")
        if self.info() is None:
            try:
                self._call(
                    "PUT",
                    self._base(),
                    {"vectors": {"size": len(items[0][2]), "distance": "Cosine"}},
                )
            except Failure as exc:
                # Another process may have created it first.
                if str(exc) != "vector_store_rejected" or self.info() is None:
                    raise
        elif self.count() == len(items):
            return False
        self.load(items, batch=batch, recreate=False)
        return True

    def count(self):
        result = self._call("POST", self._base() + "/points/count", {"exact": True})
        if not isinstance(result, dict) or type(result.get("count")) is not int:
            raise Failure("vector_store_invalid")
        return result["count"]

    def search(self, query, limit=10):
        result = self._call(
            "POST",
            self._base() + "/points/query",
            {
                "query": list(query),
                "limit": limit,
                "with_payload": ["pid"],
                "params": {"exact": self.exact},
            },
        )
        points = result.get("points") if isinstance(result, dict) else None
        if not isinstance(points, list):
            raise Failure("vector_store_invalid")
        hits = []
        for point in points:
            try:
                pid, score = point["payload"]["pid"], point["score"]
            except (KeyError, TypeError):
                raise Failure("vector_store_invalid") from None
            # Passage ids are SQLite TEXT digests; tests also use ints.
            if type(pid) not in (int, str) or type(score) not in (int, float):
                raise Failure("vector_store_invalid")
            hits.append((pid, float(score)))
        return hits


def snapshot_collection(items):
    """Collection name derived from the exact point set (ids, model, texts).

    Different index snapshots never share a collection, and the same
    snapshot is reused instead of rebuilt.
    """
    digest = hashlib.sha256()
    for name in sorted(point_id(pid, key) for pid, key, _ in items):
        digest.update(name.encode())
    return "lka_" + digest.hexdigest()[:16]


def from_env(collection=None):
    kind = os.environ.get("LKA_VECTOR_STORE", "exact").strip() or "exact"
    if kind == "exact":
        return ExactStore()
    if kind == "qdrant":
        return QdrantStore(collection=collection or "lka_passages")
    raise Failure("vector_store_config")
