"""Show two real in-process responses against the bundled demo corpus."""

import asyncio
import json
import tempfile
from pathlib import Path

import httpx

from local_knowledge_assistant.api import create_app
from local_knowledge_assistant.index import index


async def demo(db):
    index(Path("eval/lexical/corpus").resolve(), db)
    transport = httpx.ASGITransport(app=create_app(db))
    async with httpx.AsyncClient(
        transport=transport, base_url="http://127.0.0.1"
    ) as client:
        for question in (
            "What should I do with expired entries?",
            "Who owns the cache?",
        ):
            response = await client.post("/ask", json={"question": question})
            response.raise_for_status()
            body = response.json()
            print(
                json.dumps(
                    {
                        "question": question,
                        "answer": body["answer"],
                        "abstained": body["abstained"],
                        "citations": body["citations"],
                    }
                )
            )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        asyncio.run(demo(Path(work) / "demo.sqlite"))
