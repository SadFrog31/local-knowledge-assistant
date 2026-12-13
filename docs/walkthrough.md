# What happens between a question and a quote?

[Back to the README](../README.md) · [Run the demo](usage.md#run-the-offline-demo) · [Read the evaluation](evaluation.md)

Try the cache example with two commands. The first shows what the search engine found. The second shows what the model chose to quote. Run them after indexing the fixtures, with local Ollama available for the second command. For Windows Ollama from WSL, set `LKA_OLLAMA_TRANSPORT=wsl`.

```bash
uv run lka search "cache invalidation"
uv run lka ask "How does cache invalidation work?"
```

![The search covers lines 3 through 5. The answer quotes only line 4.](media/citation.svg)

## Why did the search return three lines?

Open [the cache guide](../tests/fixtures/guide/cache.md#L3-L6). Line 3 is a heading, line 4 contains the answer, and line 5 is blank. The next heading starts on line 6. The [chunker](../src/local_knowledge_assistant/chunking.py) keeps the entire section together, so searching for the heading also finds the sentence underneath it.

The [indexer](../src/local_knowledge_assistant/index.py) records the source path, file hash, line range and Git metadata. Edit the file and run the indexer again. Its passages get new identifiers. A deleted file loses its passages in the same transaction.

## How does the model choose a line?

The [answer code](../src/local_knowledge_assistant/answer.py) removes common question words before searching. Here that leaves `cache invalidation`. Up to three results share a 4,000-byte budget. Only complete lines go to [Ollama](../src/local_knowledge_assistant/ollama.py).

```mermaid
sequenceDiagram
    participant C as CLI
    participant S as SQLite
    participant M as Local Ollama
    C->>S: Search for cache invalidation
    S-->>C: guide/cache.md, lines 3 to 5
    C->>M: Question and numbered lines under label S1
    M-->>C: S1, start 4, end 4
    Note over C: Check the label and range
    Note over C: Copy line 4 from the indexed passage
```

The model can pick a range or decline. If it invents a label like `S9`, the CLI rejects the selection. If it picks a real but misleading sentence, the range check can still pass. That’s why the citation is useful to the reader even after validation. The [answer tests](../tests/test_answer.py) cover both a valid selection and an invented citation prompted by a document.

## When the guide has no answer

The [hotel fixture](../eval/v1/corpus/hotel.md) is eight lines long. It covers checkout, luggage and rates. There’s no mention of a pool.

| Held-out case | FTS5 | Local embeddings |
| --- | --- | --- |
| Who can hold my bags once I leave the room? | No match | Ranked the concierge passage first |
| What are the hotel pool hours? | No match | Returned candidates despite the missing information |

The second question is paraphrased here. See the [original cases](../eval/v1/held.jsonl#L1-L5) and [recorded ranks and empty-result counts](../eval/results/held.json).

The [embedding retriever](../src/local_knowledge_assistant/embeddings.py) ranks all 192 passages by cosine similarity and takes the ten closest. Even when every passage is a poor match, one still comes first. The next experiment is to test whether the assistant can decline the pool question while still answering the luggage question.

## What does that extra recall cost?

| Warm retrieval on the same machine | Median | 95th percentile |
| --- | ---: | ---: |
| SQLite FTS5 | 0.31 ms | 0.39 ms |
| Local embeddings | 74.96 ms | 109.02 ms |

The embedding times include sending the question to local Ollama and scanning the vectors. Neither row includes answer generation. The [measurement notes](evaluation.md#runtime-and-overhead) explain the hardware, first-batch delay and index sizes.
