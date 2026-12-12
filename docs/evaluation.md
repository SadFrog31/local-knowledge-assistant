# Evaluation protocol

**Status: proposed protocol; no evaluation has been run.**

## Separate questions
1. Retrieval: did the expected passage appear, and how high was it ranked?
2. Citations: do paths, line ranges, and revisions identify the indexed evidence?
3. Answering: are expected facts supported, without unsupported additions?
4. Abstention: does the system decline questions lacking evidence?

## Proposed dataset
Use a small public or synthetic corpus with answerable and unanswerable questions, duplicate or similar documents, updated and deleted sources, and adversarial instructions inside retrieved text. Record corpus revision, question provenance, expected passages and facts, and development / held-out split. Avoid duplicates leaking across splits.

## Proposed measurements
- Retrieval: Recall@k and reciprocal rank with explicit expected-passage matching rules.
- Answering: fact support and completeness using written human-review labels initially.
- Citation validity and unsupported-citation rate.
- Abstention correctness for answerable and unanswerable cases.
- Retrieval and generation latency reported separately.
- Input/output tokens when the runtime reports them; otherwise mark unavailable.
- Known provider API charge separately from hardware and electricity costs.

Define metrics, minimum sample sizes, and release thresholds before the held-out run. Do not treat a tiny dataset as a precise estimate of general quality.

## Reproducibility
Record model identifiers, runtime versions, prompts, generation parameters, retrieval configuration, dataset and corpus revisions, hardware, cache conditions, and relevant commands. Repeat nondeterministic runs when needed and report spread and failures. Freeze held-out cases and disclose any later tuning against them.

## Results
No results, savings, or quality claims are available. Add a comparison table only after real runs, with links to reproducible configuration and sanitized reports.
