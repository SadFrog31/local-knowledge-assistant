# M3 retrieval protocol

## Frozen v1

[Manifest](../eval/v1/manifest.json) pins both JSONL splits and every synthetic source by SHA-256. The evaluator also pins the manifest hash. Each topic has one Python module and one Markdown document. Both engines search the same 60 files and 192 passages. The same question templates recur across topics, so this measures transfer to new topics within a narrow synthetic format. No independent human annotation was performed.

| Category | Development | Held out |
| --- | ---: | ---: |
| Exact phrase | 10 | 20 |
| Semantic paraphrase | 10 | 20 |
| Python implementation | 8 | 16 |
| Similar standard and compact sections | 8 | 16 |
| Instructions inside evidence | 4 | 8 |
| Absent information | 10 | 20 |

Development covers ten families and held-out covers twenty others. Each family contributes five cases. All sources are searchable in both splits. Before ranking, validate checksums, unique questions and IDs, family separation, counts and literal expected facts. Match evidence to a complete indexed passage by relative path, file SHA-256 and one-based inclusive lines. Stage a previous bakery policy and retired document in a temporary directory, then replace and remove them respectively before indexing the final snapshot. Reject stale references. Never change v1 to tune against held-out results. Use a fresh split and disclose prior exposure for future work.

## Measurement

- Use the existing ask tokenizer, stop list, FTS5 AND and BM25 ranking. Score before context clipping. Each vector query uses the original question. Both return at most ten passages.
- Recall@k is the mean fraction of evidence groups hit within k for each answerable question. Any listed alternative satisfies a group. V1 has one group per answerable question. MRR@10 averages the reciprocal of the first matching rank, zero on a miss. Failures count as misses. Empty successful results are counted separately.
- Rank all cases three times in file order after one warm-up per engine. Pool warm timings including unanswerable cases, use the median and nearest-rank p95, and report per-run spread. Query times include SQLite open or local query embedding, transport and ranking. Exclude indexing and report the first document batch separately. A fresh vector cache does not guarantee a cold Ollama process.
- Score the same cases across repeats. Repeats do not increase sample size. Compare paired changes and inspect disagreements. No model judge, generation or answer scoring. Retrieval on absent questions does not measure abstention. Retrieving injected text does not measure resistance to instructions.

## Preregistered decision

Require 80 held-out answerable and 20 absent cases, Recall@3 ≥ 85%, Recall@5 ≥ 90%, MRR@10 ≥ 0.70 and warm p95 ≤ 1,000 ms. Require valid references, no hidden failures and a complete error-free comparison for adoption. Promote embeddings only with ≥ 5 percentage points gain in Recall@3, ≤ 5 points loss on exact Recall@3 and ≤ 0.02 overall MRR loss. Otherwise keep FTS5. A negative comparison is a valid outcome.

## Results and decision

**Select local embeddings for the next retrieval integration.** All adoption gates passed. The existing search and ask commands retain FTS5. M3 tests retrieval only, and the current no-hit shortcut in ask would disappear with unconditional vector retrieval. Validate abstention before switching that path. There was no held-out retrieval advantage to investigate with hybrid ranking.

[Development report](../eval/results/dev.json) · [Held-out report](../eval/results/held.json) · [Frozen configuration](../eval/freeze.json) · [Reproduction steps](development.md#m3-evaluation)

| Split and engine | Recall@1 | Recall@3 | Recall@5 | MRR@10 | Empty per pass | Warm p50 / p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dev FTS5 | 65% | 65% | 65% | 0.6500 | 24/50 | 0.31 / 0.40 |
| Dev vector | 97.5% | 100% | 100% | 0.9875 | 0/50 | 67.23 / 99.38 |
| Held FTS5 | 65% | 65% | 65% | 0.6500 | 48/100 | 0.31 / 0.39 |
| Held vector | 100% | 100% | 100% | 1.0000 | 0/100 | 74.96 / 109.02 |

All three held passes agreed on quality. Warm p95 ranged from 0.36 to 0.44 ms for FTS5 and 100.03 to 113.17 ms for vectors. There were no call failures or invalid references. Of 80 paired questions, 28 improved at k=3 and 52 tied. None regressed. Exact recall stayed at 100%. Overall MRR increased by 0.35. No configuration tuning occurred between development and held evaluation.

| Held category | FTS5 hits at 3 | Vector hits at 3 |
| --- | ---: | ---: |
| Exact | 20/20 | 20/20 |
| Semantic | 0/20 | 20/20 |
| Python | 8/16 | 16/16 |
| Similar | 16/16 | 16/16 |
| Adversarial | 8/8 | 8/8 |

The strict AND query missed every paraphrase. For example, hotel luggage storage uses “suitcases” and “concierge” where the question uses “bags”. Extra words such as “formula” also caused Python misses even when a function name matched. The vector engine ranked the development laundry paraphrase second. On held absent cases FTS5 returned nothing 20/20 times while vectors always returned candidates. Without a confidence threshold those candidates can be irrelevant.

The 35-point gain applies to these templates and this baseline. Only 20 held topic families were sampled. Short sections, distinctive topics, repeated wording and one labeled passage per question make the task relatively easy. Three passes cannot establish generalization to real repositories, larger indexes or multi-passage questions.

### Runtime and overhead

Ubuntu WSL2, Intel Core i5-10400F, RTX 3060 (12,288 MiB, 10,963 MiB free at inspection), Windows Ollama 0.40.22, nomic-embed-text:latest F16, 768 dimensions. The freeze records exact model and source digests. The held snapshot update took 20.70 ms and used 90,112 bytes. Vector preparation added 2.23 s and 815,104 bytes for the SQLite cache. In-memory scan cost grows linearly with passage count.

The first development document batch took 56.28 s, with 60.40 s total vector preparation. The first held batch took 373 ms after the development run. No forced unload or controlled cold-start repetition was performed. Provider charge was USD 0. Electricity and compute costs were not measured. Ollama reported prompt counts and no output token counts for embedding calls.

## Follow-up: vector store (2026-12)

The linear in-memory scan was later measured at scale, and the dense
ranking was tried in Qdrant. See [vector-store-v1](../eval/vector-store-v1/README.md).

- Reading-room suite, live `nomic-embed-text` embeddings: Qdrant rankings
  match the exact in-process scan on all 18 questions (12/12 hits@3 and
  MRR@10 1.00 for both). Both also match 6/6 unsupported questions. AND
  matches 0/6 and OR 4/6. Moving to Qdrant does not change the
  abstention trade-off above.
- Synthetic scale study (synthetic vectors, loopback HTTP): p50 per query at
  10k, 100k and 500k vectors was 149 ms, 1,492 ms and 7,514 ms for the
  pure-Python exact scan. Qdrant HNSW took 2.7, 2.5 and 2.4 ms, with
  recall@10 of 1.000, 1.000 and 0.999.
- Not measured: recall on real embeddings at scale, or a vectorised
  in-process scan. The frozen v1 results above are unchanged.
