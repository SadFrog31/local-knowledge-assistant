# Assistant evaluation

The [follow-up](../eval/application-v2/README.md) covers the API default,
broader keyword retrieval, context fusion and a quote coverage check.
Keep AND and word matching. The optional features remain experimental.
The recorded Qwen comparison used OR. No new model run was performed.
The [development failure replay](../eval/application-v2/README.md#development-failure-replay)
shows OR's main failure is answering impossible questions (16 of 22 dev failures).

`lka ask` now accepts `--backend lexical` and `--operator`, so the CLI can
answer without a model like the API. Model or validation failures now
return `abstained: false` instead of counting as abstentions. The
[evaluation index](../eval/README.md) separates current and frozen studies.

Local `bash verify.sh` passed 110 tests and reproduced the frozen reports.
[Hosted CI](https://github.com/SadFrog31/local-knowledge-assistant/actions/runs/49501553498)
passed on d3a4fa5 (review/portfolio-improvements), including the network-isolated
replay and the container loopback checks.
Next: a preregistered study of OR plus a calibrated answerability check on fresh data.
