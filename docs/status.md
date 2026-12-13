# Application v1

The [API guide](api.md) covers Compose, WSL and native HTTP. Direct
loopback and the lexical selector are defaults. Model mode requires
a trusted local GGUF tag. The application keeps unvalidated model
selection tokens out of the quote stream.

Protocol 50befab precedes the SQuAD runs. On the [60-case holdout](../eval/application-v1/README.md)
the deterministic lexical baseline produced 48 exact source quotes,
20 supported by the reference span and file, with 8/30 correct
abstentions. No live model or container result is claimed.

The restricted local environment denied Docker socket access, live
loopback and WSL interop. In-process ASGI tests and timing used
a temporary 1 ms selector polling cap because socket wakeups were
unavailable. The container job checks the real loopback response in CI.
Keep v1 sealed. Use new questions for any tuning.
