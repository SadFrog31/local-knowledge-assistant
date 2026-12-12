# Technical specification

## Goal
Answer questions about Markdown documents and Python files using local inference and verifiable source citations. This is a standalone repository, adapted from the original five-project portfolio plan.

## Scope
Start with a CLI, explicit indexing commands, SQLite storage, and a keyword retrieval baseline. Avoid a web interface, generic agent framework, cloud fallback, and shared multi-project infrastructure in the MVP.

## Proposed components
- File discovery: configured roots and file exclusions; skip secrets, binary files, generated directories, and unsupported types.
- Chunking: Markdown headings and Python syntax-tree boundaries, preserving source-relative paths and line ranges.
- Indexing: content hashes, transactional updates, and invalidation for modified, deleted, or renamed files.
- Retrieval: SQLite FTS5 first; evaluate a SQLite vector extension and local embedding model later.
- Generation: an Ollama adapter with explicit configuration, timeouts, and normalized model-call metadata.
- Citations: validate identifiers and line ranges against retrieved passages; record the indexed commit and dirty-tree status.
- Evaluation: versioned cases and configs, separate retrieval and answer scoring, and a reproducible report.

Do not present a dirty working-tree passage as if its content were fully represented by a clean Git commit. Define behavior for non-Git inputs before implementation.

## Data contracts to define in M0
- Passage: identifier, relative path, source type, line range, content hash, content, and source revision metadata.
- Retrieval result: query identifier, ranked passage identifiers, scores, and retrieval configuration.
- Answer: response text, citations, abstention status, and model metadata.
- Evaluation case: question, answerability, expected source passages or facts, split, and provenance.

## Milestones and acceptance criteria

### M0 — implementation plan
Inspect the actual environment and existing files. Propose the package layout, tooling, source-revision policy, schemas, and a small public or synthetic fixture set. Identify executable acceptance checks for M1. Obtain approval before writing application code.

### M1 — ingestion and keyword retrieval
Index Markdown and Python fixtures and search them from a CLI. Demonstrate that unchanged inputs do not duplicate records and that modifications, deletions, and renames leave no stale passages. Verify path and line mappings and transactional behavior with tests. No generation model is required for this milestone.

### M2 — grounded local answers
Connect to the configured local Ollama endpoint without automatic cloud fallback. Return validated citations or explicit "not found" when evidence is insufficient. Test unsupported citations, absent evidence, provider failure, and retrieved prompt injection.

### M3 — measured retrieval comparison
Compare keyword and local embedding retrieval on the same frozen evaluation cases. Choose metrics and thresholds before held-out evaluation. Add hybrid retrieval or reranking only if measured results justify the complexity.

### M4 — reproducible delivery
Document a clean-checkout run, sample questions and output, architecture, trade-offs, results, and known failures. Report the exact model tag, quantization if known, hardware, corpus and dataset revisions, configuration, and test commands.

## Open decisions
- Exact installed Ollama model tag and available GPU memory.
- WSL access to the Windows-hosted Ollama endpoint.
- Dependency tooling and the later vector extension / embedding model.
- Dirty-tree and non-Git source citation policy.
- Quality thresholds after development-baseline inspection and before held-out evaluation.

## Constraints
No paid API calls or external transfer of private corpus content. No fabricated performance claims or token-level recovery claims.
