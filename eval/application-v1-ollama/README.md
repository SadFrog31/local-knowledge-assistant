# Qwen found more supported quotes but never abstained

**Keep the lexical default.** The [frozen protocol](../application-v1/protocol.md) requires improved token F1 without losing support or correct abstentions, with no errors or broken citations. Qwen answered every question, including all 30 labeled impossible. That regression rules out advancing this selector. Neither selector is reliable for unattended answers.

## Same questions, different selectors

Both runs used OR retrieval and up to three passages on the same 60-question project holdout from the public SQuAD 2.0 development file. See the [baseline](../application-v1/README.md) for attribution, licensing and split construction. The service defaults to AND outside this evaluation.

| Holdout metric | [Lexical](../application-v1/held.json) | [Qwen 3.5 9B](held.json) |
| --- | ---: | ---: |
| Answerable questions with the labeled file in the top three | 30/30 | 30/30 |
| Exact matches on answerable questions | 0/30 | 0/30 |
| Mean token F1 on answerable questions | 0.182 | 0.230 |
| Verbatim quotes with correct source lines | 48/48 | 60/60 |
| Quotes containing a reference span in the labeled file | 20/48 | 27/60 |
| False abstentions on answerable questions | 4/30 | 0/30 |
| Correct abstentions on impossible questions | 8/30 | 0/30 |
| Application errors | 0/60 | 0/60 |

Pairing by question ID, nine questions gained a supported quote and two lost one. Of 30 answerable questions, Qwen returned 27 supported quotes and three that failed the span check. On the other 30 questions, the impossible label applies to the original paragraph. It cannot rule out evidence elsewhere. Matching a span is a proxy for support. Python copies the selected lines, so verbatim text alone tells us little about relevance.

## Live run

The owner ran `LKA_OLLAMA_TRANSPORT=wsl bash scripts/check_live.sh data/squad.json` with the [local setup](../../docs/api.md#reading-model-evaluation-reports). The Windows preflight reported Ollama 0.40.22 and `qwen3.5:9b` Q4_K_M with digest prefix `56671c2ab938`. The tag was mutable. An RTX 3060 was visible, but GPU utilization during inference was unverified.

| Qwen measurement | [Development](dev.json) | [Holdout](held.json) |
| --- | ---: | ---: |
| Requests with timing and both token counts | 10/10 | 60/60 |
| Request latency p50 / p95 (ms) | 950.212 / 11176.602 | 1100.421 / 1467.521 |
| First selection token p50 / p95 (ms) | 515.181 / 10783.408 | 664.513 / 949.821 |
| Prompt / generated tokens | 4031 / 200 | 39456 / 1200 |

The application ran in-process through ASGI and contacted Windows Ollama over loopback. First-token timing measures the first selection content before quote validation. The results exclude an external HTTP client and Docker. Timing conditions differ from the lexical run. The separate development run returned five supported quotes in ten replies and abstained on zero of five impossible questions.

Run `bash verify.sh` to check the stored rows and comparison offline. The reports omit raw passages, prompts and selections, so independent verification of the original line choices would require more evidence. Use fresh questions for future tuning.
