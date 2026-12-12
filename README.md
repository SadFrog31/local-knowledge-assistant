# Local Knowledge Assistant

Search Markdown and Python files locally and ask questions with line-level citations. A Python CLI indexes changes in SQLite FTS5. For answers, a local Ollama model selects a source span and Python reconstructs the quote from indexed text.

**Retrieval result** — On 80 answerable synthetic held-out questions, local embeddings found the expected passage in the top three for 80 questions and FTS5 for 52. Embeddings also returned candidates for all 20 unanswerable questions. The evaluation CLI compares both engines. Search and ask retain FTS5 pending abstention testing.

[Measured results](docs/evaluation.md#results-and-decision) · [Reproduction guide](docs/development.md) · [Security review](docs/security.md)

## Run the offline demo

Start in a fresh checkout containing [the evaluation freeze](eval/freeze.json). Use Ubuntu or WSL with Git, uv, Python 3.12+ and SQLite FTS5. The first sync needs package access or a populated uv cache. The demo uses synthetic inputs and needs no model.

```bash
umask 077
uv sync --locked
uv run lka index tests/fixtures
uv run lka search "cache invalidation"
uv run lka search refresh_index
uv run lka index tests/fixtures
echo 'unicorns' | uv run lka ask -
```

| Step | Observed output |
| --- | --- |
| First index | 4 changed, 0 unchanged, 0 removed, 8 passages |
| Markdown search | One hit in [guide/cache.md, lines 3–5](tests/fixtures/guide/cache.md#L3-L5) |
| Python search | One hit in [store.py, lines 4–8](tests/fixtures/store.py#L4-L8) |
| Repeat index | 0 changed, 4 unchanged, 0 removed, 8 passages |
| Missing evidence | `{"answer":"not found","citations":[],"abstained":true,"model":null}` |

The syntax warning for `broken.py` demonstrates whole-file fallback. Results include passage hashes and Git provenance when available. Run indexing again after edits. Use a distinct database per root, for example `uv run lka --db indexes/other.sqlite index PATH`. Pass the same `--db` before search or ask.

The default index at `indexes/lka.sqlite` contains plaintext. The shell setting above restricts newly created files in that shell. [Check existing permissions](docs/security.md#local-storage) before indexing private documents.

## Ask with Windows Ollama

Enable WSL interop and start Windows Ollama with local `qwen3.5:9b` installed. After indexing the fixtures, run

```bash
uv run lka ask "How does cache invalidation work?"
```

The live run returned the following fields, abbreviated to show the citation.

```json
{
  "answer": "Discard expired entries before reading.",
  "citations": [{"path": "guide/cache.md", "start": 4, "end": 4}],
  "abstained": false
}
```

Check the [original line](tests/fixtures/guide/cache.md#L4). Model selection can vary. Use `uv run lka ask -` with standard input for sensitive questions. A provider failure or invalid citation returns a null answer, an error code and exit status 1.

## Architecture and trade-offs

1. **Index** — Filter paths and file types, hash source bytes and split Markdown at headings and Python at top-level definitions. Apply modifications and removals in a SQLite transaction. Git metadata distinguishes matching committed files from local edits.
2. **Retrieve** — Search joins quoted terms with AND and ranks by BM25. Ask first removes common question words, then supplies up to three passages within a 4,000-byte budget. Strict matching is fast and misses paraphrases.
3. **Answer** — Windows curl sends evidence to loopback Ollama. The model selects a contiguous range or abstains. The CLI rejects unknown labels and unseen lines. Valid excerpts can still be irrelevant, malicious or stale.
4. **Evaluate** — A separate temporary index compares the ask baseline with exact cosine search over local 768-dimensional vectors. Held-out warm p95 was 0.39 ms for FTS5 and 109.02 ms for embeddings. Scanning every vector is practical for this 192-passage experiment. Larger corpora remain untested.

## Verify the delivery

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run lka evaluate dev --baseline-only > /tmp/lka-base.json
```

The development baseline scored 65% Recall@3. The [full benchmark instructions](docs/development.md#m3-evaluation) specify the pinned environment and local embedding model. The [protocol](docs/evaluation.md) explains the frozen splits, thresholds, failure cases and limitations. No answer-quality benchmark has been run.

See the [technical specification](docs/project.md), [handoff](docs/status.md) and [repository instructions](AGENTS.md).
