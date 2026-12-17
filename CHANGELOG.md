# Changelog

Dates are commit dates. Evaluation details are in [eval/README.md](eval/README.md).

## Planned (not started)

- Evaluate the Qdrant branch on a larger real corpus (the current check uses 12 passages).
- Improve recall of the default AND search without losing abstention (currently 21/120 supported, 108/120 correct declines).

## 2026-12-17

- Added an optional Qdrant vector store for the dense branch. Same top-10 ranking as the in-process scan; synthetic scale study up to 500k vectors.

## 2026-12-15

- Replayed development failures by section and selection error.
- CLI answers offline; failures are reported as errors; evaluations indexed.

## 2026-12-14

- Evaluated default and hybrid retrieval on 240 fresh SQuAD questions; checked quote coverage; added the API demo.

## 2026-12-13

- Froze lexical development cases and release criteria; added opt-in OR search.
- Reproduced lexical evidence offline in CI.
- Added native Ollama support and explanations for skipped files.
- Served evidence through a bounded FastAPI + SSE API with optional Ollama; added load tests and container checks.
- Recorded a Qwen abstention regression (it answered all 30 impossible questions).

## 2026-12-12

- First version: incremental Markdown and Python indexing with SQLite FTS5.
- Local Ollama answers with validated source spans and abstention.
- Compared FTS5 with local embeddings on frozen cases.
