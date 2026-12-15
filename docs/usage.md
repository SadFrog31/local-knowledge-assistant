# Indexing, local answers and evaluation

## Run the offline demo

From the repository root on Ubuntu or WSL, use Git, uv, Python 3.12+ and SQLite FTS5. The first sync needs package access or a populated uv cache. You can try both searches without installing a model.

```bash
umask 077
uv sync --locked
uv run lka index tests/fixtures
uv run lka search "cache invalidation"
uv run lka search refresh_index
uv run lka index tests/fixtures
echo 'unicorns' | uv run lka ask -
```

| Step | What you should see |
| --- | --- |
| First index | 4 changed files, 8 passages |
| Markdown search | [guide/cache.md, lines 3–5](../tests/fixtures/guide/cache.md#L3-L5) |
| Python search | [store.py, lines 4–8](../tests/fixtures/store.py#L4-L8) |
| Repeat index | 4 unchanged files, still 8 passages |
| Missing evidence | `{"answer":"not found","citations":[],"abstained":true,"model":null}` |

The warning about `broken.py` is intentional. When Python can’t parse a file, the indexer keeps it searchable as one passage.

**Using your own files?** The default index at `indexes/lka.sqlite` stores plaintext. [Check existing permissions](security.md#local-storage) first. Use a separate database for each root, for example `uv run lka --db indexes/other.sqlite index PATH`. Pass the same `--db` before `search` or `ask`, and rerun indexing after edits.

Indexing reports skipped entry counts by reason. Add `--show-skips` after
`index` to include relative paths. A skipped directory counts once.
Helper modules such as `token_utils.py` are searchable. Review inputs
before indexing because filename filters cannot identify every secret.

## Ask without a model

`--backend lexical` uses the API's default selector. It quotes the line that
shares the most question words (at least half) and never calls a model.
Add `--operator OR` to match any term instead of all terms.

```bash
uv run lka ask --backend lexical "Discard expired entries"
```

This returns line 4 of `guide/cache.md`, as in the example below. The
selector skips headings, so “How does cache invalidation work?” returns
`not found`: only the heading shares those words.

## Ask with local Ollama

With `qwen3.5:9b` installed locally, run this after indexing the fixtures.
The default transport connects directly to 127.0.0.1 port 11434. Set
`LKA_OLLAMA_TRANSPORT=wsl` to use Windows curl from WSL for chat and
embeddings. There is no automatic fallback. The example below was
recorded using Windows Ollama.

```bash
uv run lka ask "How does cache invalidation work?"
```

Here’s the answer from one local run, with the metadata shortened for readability.

```json
{
  "answer": "Discard expired entries before reading.",
  "citations": [{"path": "guide/cache.md", "start": 4, "end": 4}],
  "abstained": false
}
```

Selections can vary. Use `uv run lka ask -` to read a private question from standard input. If the provider fails or the citation falls outside the supplied lines, the CLI returns a null answer, `abstained: false`, an error code and exit status 1. A failure is never reported as an abstention.

## Verify the results

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run lka evaluate dev --baseline-only > /tmp/lka-base.json
```

The offline development baseline reached 65% Recall@3. For the full comparison, see the [pinned setup](development.md#m3-evaluation), [held-out measurements](../eval/results/held.json) and [dataset manifest](../eval/v1/manifest.json).
