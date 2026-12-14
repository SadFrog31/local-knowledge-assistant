# Follow-up design

Use the [same public SQuAD 2.0 development file](../application-v1/README.md)
and exclude the first mixed paragraph of each article used in v1.
Use the next 15 mixed paragraphs, grouped into five three-section Markdown
files per article. Each section starts with a heading. From sections 1, 5,
9 and 13 take the first answerable and first impossible question.
Develop on articles 1–5. Score articles 6–35 once after fixing the methods.
Topics overlap with v1. Negatives are labeled relative to a paragraph
and another section may provide an answer.

Compare the unmodified API default, OR, OR with a 75% content-word
coverage check on the selected quote, and OR with context fusion with
and without that check. Use the lexical selector throughout. A live
model replication is separate. Fuse the top ten BM25 and top ten
context matches by reciprocal rank with offset 60, breaking ties in
favor of the earlier lexical entry. Report file hits at three, supported
quotes (correct section, intact citation and gold token span), false and
correct abstentions, and errors. Estimate uncertainty with 2,000 paired
article bootstrap samples, seed 42. A candidate may replace the default
only if it improves support without reducing correct abstentions on
development and repeats that result on the second split with zero errors.
Keep the default in a tie. No tuning on the second split.
