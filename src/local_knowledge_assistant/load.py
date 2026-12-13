"""Bounded local application load test. Only use the bundled demo corpus."""

import argparse
import asyncio
import json
import tempfile
from collections import Counter
from pathlib import Path
from time import perf_counter

import httpx

from .api import create_app
from .application_eval import BASE, percentiles
from .index import index
from .service import elapsed

QUESTIONS = ("Discard expired entries", "keep ten entries", "unicorns")


def response_status(response: httpx.Response) -> str:
    """Check the quote or abstention shape without storing response content."""
    if response.status_code != 200:
        return str(response.status_code)
    try:
        result = response.json()
    except (ValueError, RecursionError):
        return "invalid"
    match result:
        case {"abstained": True, "answer": None, "citations": []}:
            return "200"
        case {
            "abstained": False,
            "answer": str(answer),
            "citations": [{"path": str(path), "start": start, "end": end}],
        } if (
            answer.strip()
            and path.strip()
            and type(start) is int
            and type(end) is int
            and 1 <= start <= end
        ):
            return "200"
    return "invalid"


async def load(client, requests, concurrency):
    if (await client.get("/ready")).status_code != 200:
        raise RuntimeError("Server is not ready")
    todo = iter(range(requests))
    counts = Counter()
    times = []
    ok_times = []

    async def worker():
        for i in todo:
            start = perf_counter()
            try:
                response = await client.post(
                    "/ask", json={"question": QUESTIONS[i % len(QUESTIONS)]}
                )
                status = response_status(response)
            except httpx.HTTPError:
                status = "failed"
            ms = elapsed(start)
            times.append(ms)
            if status == "200":
                ok_times.append(ms)
            counts[status] += 1

    start = perf_counter()
    await asyncio.gather(*(worker() for _ in range(concurrency)))
    duration = perf_counter() - start
    return {
        "requests": requests,
        "concurrency": concurrency,
        "seconds": duration,
        "successful_per_second": len(ok_times) / duration,
        "statuses": dict(counts),
        "error_rate": 1 - len(ok_times) / requests,
        "latency_ms": percentiles(times),
        "success_latency_ms": percentiles(ok_times),
    }


async def run(args):
    with tempfile.TemporaryDirectory() as tmp:
        transport = None
        if args.in_process:
            db = Path(tmp) / "load.db"
            index(Path("eval/lexical/corpus"), db)
            transport = httpx.ASGITransport(app=create_app(db))
        async with httpx.AsyncClient(
            base_url=BASE, transport=transport, trust_env=False, timeout=130
        ) as client:
            return await load(client, args.requests, args.concurrency)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument(
        "--in-process", action="store_true", help="lexical ASGI, no listener"
    )
    args = parser.parse_args()
    if not 1 <= args.concurrency <= min(args.requests, 64) or args.requests > 10000:
        parser.error("Use 1–10000 requests and 1–64 workers, at most one per request")
    report = asyncio.run(run(args))
    report["transport"] = "ASGI in-process" if args.in_process else "HTTP loopback"
    print(json.dumps(report, indent=2))
    if report["error_rate"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
