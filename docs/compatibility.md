# Compatibility policy

AgentProof Python 0.1 supports Python 3.10–3.13 and `agentproof-core` 0.1.x. The optional OTLP
handoff supports the published `agentproof-otel` 0.1.x public API. The optional LangChain handler is
tested as a callback-shape adapter and declared for `langchain-core` 0.3 through 1.x compatibility;
the default package installs neither framework nor OpenTelemetry library.

The SDK uses semantic versioning. New optional helpers are minor releases. Any change to the fields
captured into Core traces, the OTLP bridge allowlist, event ordering, callback correlation, or privacy
boundary is a breaking change and requires a major release. Security fixes may be backported only
when they do not alter evidence semantics.

The SDK writes a static `sdk` provenance object. It does not guarantee equivalence with a host’s
OpenTelemetry provider, exporter, sampler, propagation configuration, or framework version.
