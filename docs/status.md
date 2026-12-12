# Session handoff

M4 delivery and local security review complete. README covers the offline demo, local answer and measured trade-offs. See docs/development.md for exact reproduction details and docs/security.md for scope and risks.

M3 and M4 shipped together in local commit 4bb7f70. A clean clone passed the offline checks. The frozen v1 comparison used 192 synthetic passages. Held Recall@3 was 52/80 for FTS5 and 80/80 for local embeddings.

`uv sync --locked`, indexing, both searches, repeat indexing and no-hit abstention passed. Windows Ollama qwen3.5:9b cited guide/cache.md line 4 in one live check. `uv run pytest -q` passed 46 tests. Both Ruff checks passed. `uv run lka evaluate dev --baseline-only` reproduced 65% Recall@3. Frozen M3 sources unchanged. Held scores verified from saved ranks.

Existing index was 0644. Use umask 077 before new indexes and review existing permissions. Search and ask retain FTS5. Embeddings returned candidates for every absent question.

README and docs/walkthrough.md now illustrate the cited answer and held retrieval results. Verified both SVG renders, local links and 46 tests.

Next, scope abstention evaluation before integrating embeddings into ask. Use fresh held cases for future tuning.
