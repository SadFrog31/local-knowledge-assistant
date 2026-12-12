# Session handoff

M1 complete. The Python CLI indexes local Markdown and Python and searches SQLite FTS5. See README.md and docs/development.md for commands and revision rules.

Verified on Ubuntu WSL2 with Python 3.12.3, SQLite 3.45.1 and uv 0.11.29. `uv sync --locked` succeeded. `uv run lka index tests/fixtures` indexed four files into eight passages. Repeating it changed none. `uv run lka search "cache invalidation"` returned guide/cache.md lines 3–5. Seven pytest tests and both Ruff checks passed, including temporary-copy tests for incremental updates and rollback.

M1 skips symlinks and uses explicit exclusions independent of Git. Review corpus contents because filename filters cannot detect all secrets. Heading-free Markdown and malformed Python remain searchable. No benchmarks or generation yet.

M0 verified RTX 3060 with 12,288 MiB VRAM and Windows Ollama 0.40.22 with `qwen-concise:latest` and `qwen3.5:9b`. Windows loopback worked, WSL localhost failed and the gateway timed out. Networking unchanged.

Next, propose M2 for approval and resolve local Ollama connectivity before inference.
