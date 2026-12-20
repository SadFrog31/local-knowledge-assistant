# Assistant evaluation

The [follow-up](../eval/application-v2/README.md) keeps AND and word matching as
the API default. Broader keyword retrieval, context fusion and the quote
coverage check stay experimental. The recorded Qwen comparison used OR, whose
main dev failure is answering impossible questions (16 of 22).
`lka ask "question" --backend lexical --operator AND` answers without a model. Model or
validation failures return `abstained: false`. See the
[evaluation index](../eval/README.md).

Optional Qdrant store (PR #6): `LKA_VECTOR_STORE=exact|qdrant`, exact is the
default; Compose profile `vector`. [vector-store-v1](../eval/vector-store-v1/README.md)
shows Qdrant matching exact ranking.

`tests/test_grounding.py` (offline, seeded, synthetic corpus): 4000 fuzzed
`validate()` choices, and AND/OR lexical answers checked byte for byte against
the cited file lines, with unanswerable questions abstaining. Mutations were
checked only in scratch copies.

Known limit: `evidence_for` shows the selector at most 4000 bytes of lines (each
counted as its length plus 12) from the top three hits, as a prefix of each hit.
Lines past that cannot be cited, so answers beyond the cap may be missed. Tests
pin this; the cap is unchanged.

Not run for this change: live Ollama
(`scripts/check_live.sh`), SQuAD evaluation, Qdrant, local container build,
`uv audit`.

Next (not started): a preregistered study of OR plus a calibrated answerability
check on fresh data.
