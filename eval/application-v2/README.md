# How often does the assistant have enough evidence?

## Rechecking the original headline

[Default replay](default.json) against the original 60 questions. The
request omitted the operator, just as a new API client would. This
diagnostic uses previously scored data. The two OR rows come from the
[original comparison](../application-v1-ollama/README.md).

| Search and selector | File in top 3 /30 | Supported /30 | False abstentions /30 | Correct abstentions /30 |
|---|---:|---:|---:|---:|
| AND + word matching (default) | 10 | 8 | 20 | 27 |
| OR + word matching | 30 | 20 | 4 | 8 |
| OR + Qwen 3.5 9B | 30 | 27 | 0 | 0 |

## Failure analysis

In the [original development run](../application-v1-ollama/dev.json)
Qwen selected a valid quote on all five impossible questions. Verification
establishes that a line exists. It cannot establish that the line answers
the question. For example, a passage about complexity theory can share
most of the words in a question about a “complexity principle.” A small
change in terminology or date can change the answer. The saved rows omit
quote text, so the exact cause of each model error remains unknown.

The follow-up tests whether rejecting quotes that cover fewer than three
quarters of the distinct content words helps. This is a conservative
proxy for evidence sufficiency. It can miss paraphrases or accept a
sentence that repeats the premise without answering it.

## New paragraphs and competing evidence

[Design](protocol.md) · [Development](dev.json) · [Held results and paired intervals](held.json)

All five configurations used the word-matching selector. Development
used 40 questions. The default supported 4/20 and correctly declined
15/20. OR and hybrid each scored 14 and 4 respectively. With the check
both scored 5 and 12. None met the replacement rule.

The second split had 450 passages in 150 files and 240 questions, balanced
by answerability. Counts in each column are out of 120. All 1,200 requests
completed without errors.

| Method | File in top 3 | Supported | False abstentions | Correct abstentions |
|---|---:|---:|---:|---:|
| AND (default) | 23 | 21 | 97 | 108 |
| OR | 113 | 87 | 18 | 35 |
| OR + check | 113 | 47 | 69 | 86 |
| OR + context fusion | 109 | 83 | 20 | 38 |
| OR + context fusion + check | 109 | 44 | 72 | 87 |

**Keep AND for conservative use.** It misses most answerable questions.
OR gained 66 supported quotes (95% paired bootstrap interval +54 to +77)
and lost 73 correct abstentions (−84 to −61). Adding the check to OR
recovered 51 correct abstentions but lost 40 supported quotes. Context
fusion gave no clear advantage. These intervals reflect variation across
30 articles, with repeated topics from v1. The source labels apply to the
original paragraphs, so some negatives may be answerable elsewhere.
Support requires an intact quote from the correct section containing a
gold span. That mechanical test can still accept misleading context.

## Replay

Follow the [dataset setup and licensing notes](../application-v1/README.md).
In the activated environment run these commands from the repository root.

```bash
python -m local_knowledge_assistant.application_eval data/squad.json held
python -m local_knowledge_assistant.followup data/squad.json dev
python -m local_knowledge_assistant.followup data/squad.json held
```

Add `--operator OR` to the first command for the original broad search.
The recorded default run used a sandbox polling workaround. Ignore timings.
A separate follow-up with `--backend ollama` requires a trusted local model
and remains unmeasured. Use new questions for any further tuning.

## Development failure replay

From the repository root, replay the lexical pipeline on the development
split only. Each output row includes ranked ranges, lines visible to the
selector and the selected citation. The output contains dataset text, so
keep it local.

```bash
for op in AND OR; do
  python -m local_knowledge_assistant.dev_failures data/squad.json --operator "$op" |
    python -c 'import json,sys,collections; print(collections.Counter(json.loads(line)["failure"] for line in sys.stdin))'
done
```

AND missed 16 labeled sections and answered 5 impossible questions.
OR missed 1 section, declined 2 answerable questions, selected 3 unsupported
quotes and answered 16 impossible questions. These categories report the
first observed failure, with labels relative to the original paragraph.

| Case ID prefix | Search | Observation and likely cause |
|---|---|---|
| 56e1a0dc | AND | No passage for the function-problem question. The source lacks “typically” and “restated”. |
| 570d2556 | OR | The correct Victoria file ranked first, but the retrieved section covered politics. “Strongest” matched the wrong topic. |
| 57094a79 | OR | The right section was visible. Misspellings of Premier League contributed to a best overlap of 3 out of 8 terms, below half. |
| 56de1563 | OR | The selected line describes 1082 while the label expects 1185. The question leaves which attack unspecified. |
| 5ad01f0f | AND | The quote ranks counties within a state. The question asks for a national ranking. Term overlap missed the scope difference. |
