"""Opt-in Windows loopback streaming from a WSL host, outside Compose."""

import asyncio
from contextlib import suppress

import httpx

from . import ollama


class CurlStream(httpx.AsyncByteStream):
    def __init__(self, process):
        self.process = process

    async def __aiter__(self):
        while data := await self.process.stdout.read(16384):
            yield data
        code = await self.process.wait()
        if code == 28:
            raise TimeoutError
        if code:
            raise ollama.Failure("provider_http_error")

    async def aclose(self):
        if self.process.returncode is None:
            with suppress(ProcessLookupError):
                self.process.kill()
            await self.process.communicate()


class WindowsLoopback(httpx.AsyncBaseTransport):
    async def handle_async_request(self, request):
        if (request.method, str(request.url)) not in {
            ("GET", ollama.BASE + "tags"),
            ("POST", ollama.BASE + "chat"),
        }:
            raise ollama.Failure("invalid_endpoint")
        post = request.method == "POST"
        args = [
            ollama.CURL,
            "-q",
            "--noproxy",
            "*",
            "--silent",
            "--fail",
            "--no-buffer",
            "--max-time",
            "120" if post else "5",
        ]
        if post:
            args.extend(["-H", "Content-Type: application/json", "--data-binary", "@-"])
        try:
            proc = await asyncio.create_subprocess_exec(
                *args,
                str(request.url),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
        except OSError:
            raise ollama.Failure("transport_unavailable") from None
        stream = CurlStream(proc)
        try:
            if post:
                proc.stdin.write(request.content)
                await proc.stdin.drain()
            proc.stdin.close()
            return httpx.Response(200, stream=stream)
        except (OSError, asyncio.CancelledError) as exc:
            await stream.aclose()
            if isinstance(exc, asyncio.CancelledError):
                raise
            raise ollama.Failure("transport_unavailable") from None
