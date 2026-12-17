# Evaluation index

Start with the **current** study. The others are kept unchanged as the
record behind earlier decisions. Never edit or regenerate a frozen report
to match newer code; start a new directory with its own protocol instead.

| Directory | Status | Question it answers | Data |
|---|---|---|---|
| [application-v2](application-v2/README.md) | **Current** | How often do the default (AND) and broader (OR) search, hybrid search and the quote check have enough evidence? Includes the [development failure replay](application-v2/README.md#development-failure-replay). | 240 fresh SQuAD 2.0 questions (public, local copy in `data/`) |
| [application-v1-ollama](application-v1-ollama/README.md) | Historical | Does Qwen 3.5 9B select better quotes than the lexical selector? | Same 60 questions as application-v1 |
| [application-v1](application-v1/README.md) | Historical | Does a valid citation contain the answer? Lexical selector, OR. | 60 SQuAD 2.0 questions, [protocol](application-v1/protocol.md) |
| [application-v1-http](application-v1-http/README.md) | Historical | Latency of the lexical API over loopback HTTP in Docker | 200 synthetic requests |
| [vector-store-v1](vector-store-v1/README.md) | Current | Does ranking the dense path in a local Qdrant change results compared with exact in-process ranking? | Frozen lexical-v2 suite (18 questions) |
| [lexical-v2](lexical-v2/protocol.md) | Frozen, checked by `verify.sh` | AND vs OR (and optional embeddings) on a new synthetic corpus | Synthetic |
| [lexical](lexical/protocol.md) | Frozen, checked by `verify.sh` | 15-case AND vs OR development gate | Synthetic |
| [v1](v1/manifest.json) + [results](results/) | Frozen (M3) | Strict AND vs local embeddings, dev and held-out splits | 150 synthetic questions (50 development, 100 held out), [protocol and results](../docs/evaluation.md) |

[freeze.json](freeze.json) pins the M3 environment and source hashes.
[summarize.py](summarize.py) rewrites `results/` when given a full M3
report, so redirect its output to a temporary file when comparing.

## Reading the metrics

- **Supported** is the main quality measure: a verbatim quote from the
  labeled source that contains a reference answer.
- **Exact match** compares the whole quote with a SQuAD reference answer.
  Quotes are complete lines (usually a sentence) while references are short
  phrases, so this stays near zero by design. It is reported for
  completeness, not as a target.
- **Correct abstentions** count impossible questions that returned no
  answer. A model or validation failure is an error, not an abstention.
- Development splits may guide changes. Held-out splits are scored once
  after the protocol is frozen and are never used for tuning.
