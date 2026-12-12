# Local Knowledge Assistant

A local-first retrieval-augmented generation (RAG) project for answering questions about Markdown documents and Python source code with verifiable citations.

**Status: specification and development workflow only. Application code, benchmarks, and demos are not implemented yet.**

## Problem and intended behavior

Developers need answers grounded in their own documentation and code without sending private files to an external model provider. This project will retrieve supporting passages, generate an answer locally, and cite the source path, line range, and indexed Git commit. Questions without sufficient evidence should return an explicit "not found" response.

## Planned architecture

```mermaid
flowchart TD
    F["Markdown and Python files"] --> I["Incremental indexer"]
    I --> S["SQLite passages and search indexes"]
    Q["CLI question"] --> R["Retriever"]
    S --> R
    R --> A["Answer generation via local Ollama"]
    A --> C["Answer with validated citations"]
```

Keyword retrieval will establish the first baseline. Embedding retrieval will be evaluated separately; hybrid search and reranking will require measured justification.

## Engineering focus

- Heading-aware Markdown and syntax-aware Python chunking with source line tracking.
- Content-hash indexing with explicit handling of changed, deleted, and renamed files.
- Separate evaluation of retrieval, citation correctness, answer quality, and abstention.
- Model-call metadata for latency, tokens, failures, and provider cost when available.
- Private content excluded from application traces.

These are planned capabilities, not claims about an existing implementation.

## Roadmap

| Milestone | Outcome | Status |
| --- | --- | --- |
| M0 | Confirm runtime, design, evaluation format, and acceptance criteria | Next |
| M1 | CLI ingestion and incremental SQLite FTS5 search | Planned |
| M2 | Local answering with validated citations and abstention | Planned |
| M3 | Compare keyword and embedding retrieval on a fixed evaluation split | Planned |
| M4 | Reproducible demo, verification instructions, and measured report | Planned |

## Development setup

The intended environment is Ubuntu in WSL with Ollama hosted on Windows. The exact model tag, available GPU memory, and WSL-to-Ollama connectivity must be verified before implementation. No cloud provider or paid API usage is enabled.

There are currently no application installation, execution, or test commands. They will be documented after the tooling exists and has been verified.

## Documentation

- [Technical specification](docs/project.md)
- [Development environment](docs/development.md)
- [Evaluation protocol and results status](docs/evaluation.md)
- [Current handoff](docs/status.md)
- [Codex instructions](AGENTS.md)
- [Reusable task prompts](docs/prompts.md)

## Results and limitations

No benchmark results are available yet. Local generation is hardware dependent, citations require validation, and an LLM can produce unsupported statements even when given relevant passages. Evaluation will report failures and limitations alongside successful cases.
