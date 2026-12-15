# Assistant evaluation

The [follow-up](../eval/application-v2/README.md) covers the API default,
broader keyword retrieval, context fusion and a quote coverage check.
Keep AND and word matching. The optional features remain experimental.
The recorded Qwen comparison used OR. No new model run was performed.

Local verification passed 100 tests and reproduced the frozen retrieval
reports with a temporary 1 ms selector polling cap in the sandbox.
[Earlier hosted CI](https://github.com/SadFrog31/local-knowledge-assistant/actions/runs/49115802348)
covered the previous main revision. The new changes have only run locally.

The [development failure replay](../eval/application-v2/README.md#development-failure-replay) distinguishes section misses from selection errors. Retrieval defaults and frozen reports are unchanged.
