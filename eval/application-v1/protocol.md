# Application evaluation v1

Freeze before scoring. Source: [SQuAD 2.0](https://rajpurkar.github.io/SQuAD-explorer/)
by Rajpurkar, Jia and Liang (2018), with Wikipedia contributors and
crowdworker questions, distributed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Use the public dev-v2.0.json (SHA-256
`80a5225e94905956a6446d296ca1093975c4d3b3260f1d6c8f68bc2ab77182d8`).
Do not distribute raw passages or questions here. The local transformation
selects a subset, splits sentences onto lines, and assigns filenames.
Retain attribution and the same license when sharing adapted data.

Use the first paragraph of each article with both a supported and
an impossible question. Take the first of each in source order. Articles
1–5 form development and 6–35 form the project holdout. Index each
split separately with one file per paragraph. Questions and labels
never enter the index. This is a project holdout from public development
data, not the hidden Stanford test set. An impossible label is relative
to its original paragraph, not a guarantee about every indexed file.

For each question send one request through the application with OR
retrieval for recall, using the same top-three evidence cap. Evaluate
the local lexical selector and optional Ollama selector separately.
The lexical selector ranks lines by unique query term coverage, then
fewer extra terms, then original order. Require at least half the query
terms after stop word removal. No fitting on holdout. Count requests
that fail as misses. Preserve any subsequent revisions separately.

- On supported questions measure gold file Recall@3, maximum normalized
  exact match and token F1 over reference spans. Lowercase, replace
  punctuation with spaces, remove English articles and split whitespace.
  Full-sentence quotes can contain a correct span while scoring poorly.
- Among returned answers, check verbatim citation integrity against
  source lines, then separately require the labeled file and contiguous
  normalized reference span in that quote for evidence support. This
  is a proxy for support, not an entailment judgment.
- Report correct abstentions on impossible questions and false abstentions
  on supported questions. Errors are never abstentions.
- Record wall latency and nearest-rank p50/p95 including errors. Model
  first-token timing begins at request admission. Count reported prompt
  and generated tokens only when available. Lexical inference uses no
  model. Keep in-process measurements distinct from network results.
- Adopt no model on these results alone. Require no errors or broken
  citations, improved F1 and no regression in support or abstention
  versus the lexical baseline before further evaluation.
