# Session handoff

M1 reviewed against docs/project.md. The CLI indexes local Markdown and Python with SQLite FTS5. Review fixes cover UTF-8 byte order marks, multiline decorators and a JSON search object with query_id, config and hits. Reindex older databases once to refresh passage boundaries. See docs/development.md for limitations.

Verified on Ubuntu WSL2 with Python 3.12.3 and SQLite 3.45.1. `uv run lka index tests/fixtures` refreshed four files into eight passages. Repeat indexing changed none. `uv run lka search "cache invalidation"` returned guide/cache.md lines 3–5. `uv run pytest -q` passed 10 tests. `uv run ruff check .` and `uv run ruff format --check .` passed.

M2 awaits approval. M0 verified RTX 3060 with 12,288 MiB VRAM and Windows Ollama 0.40.22 listing qwen-concise:latest and qwen3.5:9b. Windows loopback worked, direct WSL HTTP failed. No network changes or model calls.

Next, after approval, start a fresh session using docs/prompts.md Resume and the approved criteria. First verify local access through Windows interop while keeping Ollama on loopback.
