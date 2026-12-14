"""Local read-only HTTP API. The client cannot choose paths or provider URLs."""

import asyncio
import json
import logging
import os
import sqlite3
from pathlib import Path
from time import perf_counter
from typing import Literal
from uuid import uuid4

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import ClientDisconnect

from . import embeddings, ollama, service
from .hybrid import ContextIndex

LOG = logging.getLogger("lka.requests")
LOG.setLevel(logging.INFO)
if not LOG.handlers:
    LOG.addHandler(logging.StreamHandler())
LOG.propagate = False
BODY_LIMIT = 4096


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    question: str = Field(
        min_length=1, max_length=512, description="At most 512 UTF-8 bytes"
    )
    operator: Literal["AND", "OR"] = "AND"
    stream: bool = False


def problem(status, code, rid):
    return {"status": status, "error": code, "request_id": rid}


async def parse(request):
    if (
        request.headers.get("content-type", "").split(";")[0].strip().lower()
        != "application/json"
    ):
        return 415, "expected_json"
    data = bytearray()
    async for part in request.stream():
        if len(data) + len(part) > BODY_LIMIT:
            return 413, "body_too_large"
        data.extend(part)
    try:
        query = Query.model_validate_json(data)
        if not query.question.strip() or len(query.question.encode()) > 512:
            return 422, "invalid_question"
        return 200, query
    except (ValidationError, UnicodeError):
        return 422, "invalid_query"


class Admission:
    """Hold a slot until ASGI completes the response, including streamed bodies."""

    def __init__(self, app, capacity):
        self.app = app
        self.slots = asyncio.Semaphore(capacity)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] != "/ask":
            return await self.app(scope, receive, send)
        if self.slots.locked():
            rid = uuid4().hex
            payload = problem(429, "busy", rid)
            LOG.info(json.dumps(payload))
            return await JSONResponse(
                payload, 429, {"X-Request-ID": rid, "Retry-After": "1"}
            )(scope, receive, send)
        async with self.slots:
            return await self.app(scope, receive, send)


def create_app(
    db, *, backend="lexical", capacity=4, timeout=120, hybrid=False, guard=False
):
    if (
        hybrid not in (False, True, "nomic")
        or backend not in ("lexical", "ollama")
        or not 1 <= capacity <= 64
        or not 0 < timeout <= 600
    ):
        raise ValueError("Invalid server configuration")
    context = (
        ContextIndex(db, service.words, dense=hybrid == "nomic") if hybrid else None
    )
    app = FastAPI(title="Local Knowledge Assistant", version="1.0", redoc_url=None)
    app.add_middleware(Admission, capacity=capacity)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/ready")
    async def ready():
        try:
            async with asyncio.timeout(min(timeout, 5)):
                await asyncio.to_thread(service.retrieve, db, "readiness", "AND")
                if context:
                    await asyncio.to_thread(context.check_snapshot, db)
                    if context.dense:
                        await asyncio.to_thread(embeddings.verify)
                if backend == "ollama":
                    async with service.client() as http:
                        await service.check_model(http)
        except (sqlite3.Error, OSError, TimeoutError, ollama.Failure, httpx.HTTPError):
            return JSONResponse({"status": "unavailable"}, 503)
        return {"status": "ready", "backend": backend}

    @app.post(
        "/ask",
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {"application/json": {"schema": Query.model_json_schema()}},
            }
        },
        responses={200: {"content": {"text/event-stream": {}}}},
    )
    async def ask(request: Request):
        rid = uuid4().hex
        start = perf_counter()
        headers = {"X-Request-ID": rid, "Cache-Control": "no-store"}
        trace = {
            "backend": backend,
            "model": None,
            "provider_usd": 0,
            "first_token_ms": None,
            "prompt_eval_count": None,
            "eval_count": None,
        }

        def log(status, code):
            LOG.info(
                json.dumps(
                    {
                        "request_id": rid,
                        "status": status,
                        "outcome": code,
                        "elapsed_ms": service.elapsed(start),
                        **trace,
                    }
                )
            )

        def reject(status, code):
            log(status, code)
            return JSONResponse(problem(status, code, rid), status, headers)

        try:
            async with asyncio.timeout(min(timeout, 5)):
                status, query = await parse(request)
        except TimeoutError:
            return reject(408, "body_timeout")
        except ClientDisconnect:
            return reject(499, "disconnected")
        if status != 200:
            return reject(status, query)

        async def events():
            outcome = "cancelled"
            status = 499
            try:
                async with (
                    asyncio.timeout_at(
                        asyncio.get_running_loop().time()
                        + timeout
                        - (perf_counter() - start)
                    ),
                ):
                    paths, hits, evidence = await asyncio.to_thread(
                        service.retrieve, db, query.question, query.operator, context
                    )
                    yield "retrieved", {"count": len(paths), "request_id": rid}
                    choice = None
                    if evidence and backend == "ollama":
                        trace["model"] = ollama.MODEL
                        async for kind, value in service.model_events(
                            query.question, evidence, trace, start
                        ):
                            if kind == "selection":
                                choice = value
                            else:
                                yield kind, value
                    elif evidence:
                        choice = service.lexical(query.question, evidence)
                    output = service.result(choice, hits, evidence, paths, trace)
                    if (
                        guard
                        and output["answer"]
                        and not service.sufficient(query.question, output["answer"])
                    ):
                        output.update(answer=None, citations=[], abstained=True)
                    output.update(request_id=rid, latency_ms=service.elapsed(start))
                    if query.stream and output["answer"]:
                        answer = output["answer"]
                        for i in range(0, len(answer), 64):
                            yield "delta", {"text": answer[i : i + 64]}
                    status = 200
                    outcome = "abstained" if output["abstained"] else "answered"
                    yield "result", output
                    return
            except TimeoutError:
                status, outcome = 504, "deadline_exceeded"
            except (sqlite3.Error, OSError):
                status, outcome = 503, "index_unavailable"
            except httpx.HTTPError:
                status, outcome = 503, "provider_unavailable"
            except ollama.Failure as exc:
                status, outcome = (
                    503 if str(exc) == "model_unavailable" else 502,
                    str(exc),
                )
            finally:
                log(status, outcome)
            yield "error", problem(status, outcome, rid)

        async def stream():
            async for kind, value in events():
                yield f"event: {kind}\ndata: {json.dumps(value)}\n\n"

        if query.stream:
            return StreamingResponse(
                stream(), headers=headers, media_type="text/event-stream"
            )
        async for kind, value in events():
            if kind in ("result", "error"):
                response = value
        return JSONResponse(response, response.get("status", 200), headers)

    return app


app = create_app(
    Path(os.getenv("LKA_DB", "indexes/lka.sqlite")),
    hybrid={"0": False, "1": True, "nomic": "nomic"}[os.getenv("LKA_HYBRID", "0")],
    guard=os.getenv("LKA_GUARD") == "1",
    backend=os.getenv("LKA_BACKEND", "lexical"),
    capacity=int(os.getenv("LKA_CAPACITY", "4")),
    timeout=float(os.getenv("LKA_TIMEOUT", "120")),
)
