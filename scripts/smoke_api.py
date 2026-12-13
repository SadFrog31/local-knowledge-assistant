"""Check the running Compose demo without third-party dependencies."""

import json
from urllib.request import ProxyHandler, Request, build_opener

BASE = "http://127.0.0.1:8000"
http = build_opener(ProxyHandler({}))


def check():
    with http.open(BASE + "/ready", timeout=10) as response:
        assert json.load(response)["backend"] == "lexical"
    request = Request(
        BASE + "/ask",
        data=json.dumps(
            {"question": "Discard expired entries", "stream": True}
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    with http.open(request, timeout=10) as response:
        assert response.headers.get_content_type() == "text/event-stream"
        frames = [
            frame.splitlines()
            for frame in response.read().decode().strip().split("\n\n")
        ]
    assert frames[0][0] == "event: retrieved" and frames[-1][0] == "event: result"
    output = json.loads(frames[-1][1].removeprefix("data: "))
    parts = [
        json.loads(line.removeprefix("data: "))["text"]
        for kind, line in frames
        if kind == "event: delta"
    ]
    assert (
        "".join(parts) == output["answer"] == "Discard expired entries before reading."
    )
    citation = output["citations"][0]
    assert (
        citation["path"] == "guide/cache.md"
        and citation["start"] == citation["end"] == 4
    )
    print("Validated the streamed quote and citation")


if __name__ == "__main__":
    check()
