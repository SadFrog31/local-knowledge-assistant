# Harbor reading room · lexical development v2

Freeze these synthetic documents, questions and metrics before retrieval.
This is a new development comparison, independent of the historical 80
questions and the 15-case development gate. The same author wrote the
documents and questions. Some topics recur. No held-out claim.

One file per passage. Use one fresh index, the assistant's candidates
tokenizer, BM25 and deterministic tie breaking. Change only AND to OR.
Optionally run the existing digest-checked Nomic embedding path on the
same documents and questions, without a score cutoff. Record the first
ten file IDs in order. Among answerable cases count expected files at
ranks 1–3 and average reciprocal ranks through ten (a miss contributes
zero). Separately count unsupported questions with any match. No model
answers or abstention measured. No threshold tuning or default switch.
