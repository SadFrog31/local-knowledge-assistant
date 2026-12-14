"""Shared evidence selection, bounded local model stream and validated answers."""

import json
import os
import re
from time import perf_counter

import httpx

from . import ollama
from .answer import STOP, candidates, evidence_for, validate
from .wsl import WindowsLoopback

BASE = ollama.BASE
MAX_BYTES = 1024 * 1024


def elapsed(start):
    return round((perf_counter() - start) * 1000, 3)


def words(text):
    return [w for w in re.findall(r"\w+", text.casefold()) if w not in STOP]


def terms(text):
    return set(words(text))


def sufficient(question, quote):
    wanted = terms(question)
    return bool(wanted) and 4 * len(wanted & terms(quote)) >= 3 * len(wanted)


def lexical(question, evidence):
    wanted = terms(question)
    best = (0, 0)
    choice = None
    for source, lines in evidence.items():
        for number, line in lines.items():
            if line.lstrip().startswith("#"):
                continue
            words = terms(line)
            score = (len(wanted & words), -len(words - wanted))
            if wanted and score[0] * 2 >= len(wanted) and score > best:
                best = score
                choice = {"source": source, "start": int(number), "end": int(number)}
    return choice


def client():
    transport = os.getenv("LKA_OLLAMA_TRANSPORT", "direct")
    if transport not in {"wsl", "direct"}:
        raise ollama.Failure("invalid_transport")
    return httpx.AsyncClient(
        transport=WindowsLoopback() if transport == "wsl" else None,
        base_url=BASE,
        trust_env=False,
        timeout=None,
        headers={"Accept-Encoding": "identity"},
    )


async def chunks(response):
    if response.status_code != 200:
        raise ollama.Failure("provider_http_error")
    size = 0
    async for data in response.aiter_bytes():
        size += len(data)
        if size > MAX_BYTES:
            raise ollama.Failure("provider_too_large")
        yield data


def obj(raw):
    try:
        value = json.loads(raw)
    except (ValueError, RecursionError):
        raise ollama.Failure("invalid_response") from None
    if not isinstance(value, dict):
        raise ollama.Failure("invalid_response")
    return value


async def check_model(http):
    async with http.stream("GET", "tags") as response:
        raw = b"".join([part async for part in chunks(response)])
    ollama.verify_tags(obj(raw))


async def frames(response):
    buf = b""
    async for data in chunks(response):
        lines = (buf + data).split(b"\n")
        buf = lines.pop()
        for line in lines:
            if line.strip():
                yield obj(line)
    if buf.strip():
        yield obj(buf)


async def model_events(question, evidence, trace, start):
    async with client() as http:
        await check_model(http)
        payload = ollama.selection_payload(question, evidence, stream=True)
        async with http.stream("POST", "chat", json=payload) as response:
            parts = []
            done = False
            async for row in frames(response):
                if (
                    done
                    or row.get("model") != ollama.MODEL
                    or type(row.get("done")) is not bool
                    or "error" in row
                ):
                    raise ollama.Failure("invalid_response")
                message = row.get("message")
                if not isinstance(message, dict) or not isinstance(
                    message.get("content"), str
                ):
                    raise ollama.Failure("invalid_response")
                content = message["content"]
                if content:
                    if not parts:
                        trace["first_token_ms"] = elapsed(start)
                        yield (
                            "model_started",
                            {"first_token_ms": trace["first_token_ms"]},
                        )
                    parts.append(content)
                done = row["done"]
                if done:
                    if row.get("done_reason") not in (None, "stop"):
                        raise ollama.Failure("incomplete_generation")
                    for key in ("prompt_eval_count", "eval_count"):
                        n = row.get(key)
                        if type(n) is int and n >= 0:
                            trace[key] = n
            if not done:
                raise ollama.Failure("incomplete_generation")
            yield "selection", obj("".join(parts))


def retrieve(db, question, operator, context=None):
    rows = candidates(db, question, operator)
    rows = context.fuse(question, rows, db) if context else rows[:3]
    hits, evidence = evidence_for(rows)
    return [h["path"] for h in rows], hits, evidence


def result(choice, hits, evidence, paths, trace):
    selected = validate(choice, hits, evidence) if choice is not None else None
    return {
        "answer": selected[0] if selected else None,
        "citations": [selected[1]] if selected else [],
        "abstained": selected is None,
        "retrieved": paths,
        "usage": trace,
    }
