# Does a correct citation make a correct answer?

**48 of 48 quotes matched the source text. Only 20 of 48 also contained a reference answer in the expected file.** The lexical baseline often finds a sentence about the right topic but cannot tell when it lacks the requested fact.

These are results for a deterministic line selector using OR retrieval. No LLM ran. The [frozen protocol](protocol.md) defines the split, scoring and decision criteria. The dataset comes from [Stanford SQuAD 2.0](https://rajpurkar.github.io/SQuAD-explorer/) under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Crowdworkers wrote the questions about Wikipedia passages. Our 60-question project holdout uses 30 articles from Stanford’s public development file. It is separate from the five articles used in development.

## Measurements

| Metric | [Development](dev.json) | [Project holdout](held.json) |
| --- | ---: | ---: |
| Supported questions with the right file in top three | 5/5 | 30/30 |
| Exact answer matches on supported questions | 0/5 | 0/30 |
| Mean token F1 on supported questions | 0.104 | 0.182 |
| Verbatim quotes with correct line references | 9/9 | 48/48 |
| Returned quotes with reference span in the labeled file | 4/9 | 20/48 |
| Correct abstentions on impossible questions | 0/5 | 8/30 |
| False abstentions on supported questions | 1/5 | 4/30 |
| Application errors | 0/10 | 0/60 |
| In-process latency p50 / p95 | 1.991 / 3.261 ms | 1.852 / 2.082 ms |

Of the 30 supported holdout questions, the selector abstained on four and returned six quotes that failed the support check. On 22 impossible questions it quoted a passage anyway. The unanswerable labels apply to the original paragraph. An alternative document may contain relevant information. The span check can miss paraphrases or accept a misleading quote containing the right words. Exact match and F1 penalize the extra words in whole sentences.

**Decision.** Keep this as a reproducible baseline. Do not rely on it for unsupervised answers. Before considering a different selector, compare support and abstention alongside span accuracy. This small, balanced subset cannot estimate production accuracy.

## Runtime and load

The [load sample](load.json) used four concurrent clients and 200 requests on three repeated demo queries. All 200 returned HTTP 200. Median latency was 5.61 ms and p95 was 8.178 ms. The load check measures response completion and shape. It does not grade the answers.

Both runs used Python 3.12.3, the repository lock, HTTPX ASGI transport and local SQLite inside a restricted Linux environment. The environment blocked socket writes, so the test harness limited event-loop polling waits to 1 ms. Timing includes that workaround. These figures exclude network transfer, Docker and inference. [Captured SSE](demo.sse) shows the demo response. Both local Ollama routes failed readiness. Token counts and first-token latency are unavailable. No live model comparison or improvement is claimed.

## Repeat the evaluation

From the repository root, install the locked environment and download the exact public file. The evaluator checks its SHA-256 before indexing. Keep downloaded text and new reports outside version control.

```bash
uv sync --locked
source .venv/bin/activate
mkdir -p data
curl -fL https://rajpurkar.github.io/SQuAD-explorer/dataset/dev-v2.0.json -o data/squad.json
run=$(mktemp -d)
python -m local_knowledge_assistant.application_eval data/squad.json dev --operator OR > "$run/dev.json"
python -m local_knowledge_assistant.application_eval data/squad.json held --operator OR > "$run/held.json"
python -m local_knowledge_assistant.load --in-process --requests 200 --concurrency 4 > "$run/load.json"
```

Append `--backend ollama` to an evaluation command for a separately recorded local model run. Check readiness and the [model setup](../../docs/api.md#local-ollama) first. Do not tune against these holdout outcomes. Future changes require fresh questions. For a live network load check, start the demo and omit `--in-process`.

For a single WSL command after setup, use `bash scripts/check_live.sh data/squad.json` from the repository root. Set `LKA_OLLAMA_TRANSPORT=direct` for native loopback. The script creates a fresh temporary directory and stops on a failed readiness probe or evaluation error. Do not publish partial files as completed reports.
