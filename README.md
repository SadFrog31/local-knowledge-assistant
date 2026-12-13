# Local Knowledge Assistant

**Should search match any keyword?** I added opt-in OR search to recover
passages hidden by extra words. I kept AND as the default after four
unsupported questions gained matches.

| Synthetic development | Recall@3 | MRR@10 | Unsupported with hits |
| --- | ---: | ---: | ---: |
| AND | 6/10 | 0.60 | 0/5 |
| OR | 10/10 | 1.00 | 4/5 |

“Which format does ledger export use?” OR puts `operations.md` lines 10–11
first. “Export ledger rows as CSV.” That passage also matches a question
about authorization without naming anyone. No answers were generated.

```bash
uv sync --locked  # once with Python 3.12
.venv/bin/python -m local_knowledge_assistant.lexical "$(mktemp -d)"
```

```text
Question → shared tokenizer → FTS5 AND / OR → BM25 top ten → paired JSON
```

[Exporter](src/local_knowledge_assistant/lexical.py) · [Tests](tests/test_lexical.py) · [Protocol](eval/lexical/protocol.md) · [Report](eval/lexical/report.md)

Use `lka search --operator OR "ledger export format"` with the development
index. [Check the lines](eval/lexical/corpus/operations.md#L10-L11).
The [offline checks](docs/development.md) regenerate the historical pair
from pinned source and compare current rankings separately. The current
exporter has a different implementation digest.

### Fresh comparison on reading room questions

I froze [18 new synthetic development questions](eval/lexical-v2/protocol.md)
before measuring either operator. [Saved rankings](eval/lexical-v2/report.json)
show the same trade-off on this small corpus.

| Search | Top-three hits | MRR@10 | Unsupported with hits |
| --- | ---: | ---: | ---: |
| AND | 6/12 | 0.500 | 0/6 |
| OR | 11/12 | 0.917 | 4/6 |

Run `.venv/bin/python -m local_knowledge_assistant.benchmark` from the
repository root. Add `--capture` for the release gate’s custom ranking
input. Use `--embeddings` for a separate three-way run with the pinned
local Nomic model. No embedding score is available for this suite.


## Local answers and the earlier embedding study

**Ask a question about your Markdown or Python files and jump straight to the lines that answer it.**

[Try it locally](#run-the-offline-demo) · [Follow one answer](docs/walkthrough.md) · [Explore the results](docs/evaluation.md#results-and-decision) · [Check privacy settings](docs/security.md)

When I ask how something works in a codebase, I usually want to open the file and check for myself. So I gave the local model a small job. It picks a few lines from the search results, and Python reads the actual words from the index. The answer comes with a file path and line numbers.

[![A cache question leads to guide/cache.md, line 4, which says “Discard expired entries before reading.”](docs/media/citation.svg)](tests/fixtures/guide/cache.md#L4)

That’s a visual summary of a [real CLI run](docs/development.md#m4-reproduction-record). You can [check the quote](tests/fixtures/guide/cache.md#L4) or [see the JSON](#ask-with-local-ollama).

## What did keyword search miss?

One question in my test set asks **“Who can hold my bags once I leave the room?”** The [hotel guide](eval/v1/corpus/hotel.md#L4) says “Leave suitcases with the concierge after departure.”

In this earlier experiment, SQLite FTS5 required every remaining query term (AND). The 28-hit gain is relative to that strict baseline. OR was never measured on these 80 questions. It missed that passage. A local embedding model put it first.

| SQLite FTS5 (strict AND) | Local embeddings | Difference |
| --- | --- | --- |
| **52 of 80** found | **80 of 80** found | **28 more questions** with evidence in the top three |

![Top-three retrieval on 80 synthetic questions. Embeddings recovered all 20 paraphrases and 8 Python cases that FTS5 missed. The engines tied on the other 52 questions.](docs/media/retrieval.svg)

**So why does the CLI still use FTS5?** I also asked 20 questions the documents couldn’t answer. Embeddings returned something for every one of them. Today, when FTS5 finds nothing, the CLI can skip the model call and say `not found`. Before switching, I want to test when the assistant should decline to answer.

These are retrieval results on a small synthetic corpus. A passage in the top three doesn’t tell us whether the final answer is correct. The [case walkthrough](docs/walkthrough.md#when-the-guide-has-no-answer) shows the difference. The [full report](docs/evaluation.md) includes latency, misses and the frozen evaluation criteria.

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
| Markdown search | [guide/cache.md, lines 3–5](tests/fixtures/guide/cache.md#L3-L5) |
| Python search | [store.py, lines 4–8](tests/fixtures/store.py#L4-L8) |
| Repeat index | 4 unchanged files, still 8 passages |
| Missing evidence | `{"answer":"not found","citations":[],"abstained":true,"model":null}` |

The warning about `broken.py` is intentional. When Python can’t parse a file, the indexer keeps it searchable as one passage.

**Using your own files?** The default index at `indexes/lka.sqlite` stores plaintext. [Check existing permissions](docs/security.md#local-storage) first. Use a separate database for each root, for example `uv run lka --db indexes/other.sqlite index PATH`. Pass the same `--db` before `search` or `ask`, and rerun indexing after edits.

Indexing reports skipped entry counts by reason. Add `--show-skips` after
`index` to include relative paths. A skipped directory counts once.
Helper modules such as `token_utils.py` are searchable. Review inputs
before indexing because filename filters cannot identify every secret.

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

Selections can vary. Use `uv run lka ask -` to read a private question from standard input. If the provider fails or the citation falls outside the supplied lines, the CLI returns a null answer, an error code and exit status 1.

## Under the hood

```mermaid
flowchart LR
    files["Markdown and Python"] --> index["Split by heading or definition"]
    index --> db[("SQLite FTS5")]
    question["Question"] --> rank["Rank with BM25"]
    db --> rank
    rank -->|No evidence| stop["Not found"]
    rank -->|Up to 3 passages| select["Ollama selects lines"]
    select --> check["Python validates the range"]
    check -->|Valid| quote["Quote and citation"]
    check -->|Invalid| error["Error"]
    select -->|Declines| stop
```

The [walkthrough](docs/walkthrough.md) links each step to the implementation. The [evaluation CLI](src/local_knowledge_assistant/evaluation.py) uses a separate temporary index to compare FTS5 with local embeddings.

## Verify the results

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run lka evaluate dev --baseline-only > /tmp/lka-base.json
```

The offline development baseline reached 65% Recall@3. For the full comparison, see the [pinned setup](docs/development.md#m3-evaluation), [held-out measurements](eval/results/held.json) and [dataset manifest](eval/v1/manifest.json).
