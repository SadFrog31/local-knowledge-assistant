# Lexical development protocol v1

The [suite](suite.json) fixes every ID, question and reviewed target before measurement.
Only the specified path and inclusive line range in the [catalog](catalog.json)
answers each supported question. Null means no passage supplies the requested
fact. For example, CSV establishes the export format but says nothing about
authorization. Catalog IDs hash the path, file SHA-256 and boundaries via the indexer.
Store, notes and cache are copies of synthetic tests/fixtures inputs. Operations
and all questions are new synthetic development material. No held cases.
Repeated topics and small counts preclude independent validation.

Use one fresh index, answer.candidates tokenization and stop words, FTS5
BM25, ascending score/path/start/id and ten results. Change only AND to OR.
For ten supported cases average first-target hits at ranks 1–3 and reciprocal
ranks through ten (zero for misses). For five unsupported questions count any
nonempty list. Compare individual transitions, including losses.

## Owner decision before measurement

Extra terms can hide useful evidence. Broader matches may waste inference
and impair abstention. PASS requires strictly more top-three hits, no decrease
in mean reciprocal rank and zero new unsupported hits, even if another clears.
Otherwise BLOCK. A returned passage alone cannot establish a false answer.
Keep AND pending independent held-out validation and regression review.
Compare local search latency descriptively with one warmup and 20 alternating
paired rounds per query, including preprocessing and connection overhead.
Timing is outside the deterministic verdict.
