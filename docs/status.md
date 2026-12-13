# Application v1

The [API guide](api.md) covers Compose, WSL and native HTTP. Direct
loopback and the lexical selector are defaults. Model mode requires
a trusted local GGUF tag. The application keeps unvalidated model
selection tokens out of the quote stream.

[Live comparison](../eval/application-v1-ollama/README.md) under protocol
50befab. Owner ran Qwen 3.5 9B via WSL. Both splits match the lexical
case IDs and saved summaries recompute. Holdout support rose from 20
to 27 quotes, F1 from 0.182 to 0.230. Correct abstentions fell from
8/30 to zero. Keep lexical. Preserve both runs and use fresh cases for
tuning. Sandbox ASGI tests used a temporary 1 ms polling cap.

[Hosted CI at 90b2c3d](https://github.com/SadFrog31/local-knowledge-assistant/actions/runs/49075305335)
passed offline verification and the Compose SSE smoke check.
The [WSL host run](../eval/application-v1-http/README.md) verified Compose
health and the streamed citation, then completed 200/200 lexical HTTP
requests at concurrency four with 9.034 ms p95. The new CI step runs
the client inside the container and awaits hosted verification. Keep
the profile link pinned until new evidence is available on GitHub.
