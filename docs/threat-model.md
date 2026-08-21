# Threat model

## Assets

The protected assets are ordered Core event identity, timestamps, parent edges, typed side-effect and
approval observations, capability/label classifications, and deterministic OTLP bridge output.

## Threats and controls

| Threat | Control |
|---|---|
| Payload disclosure through SDK capture | `ToolObservation` has no prompt, argument, result, response, header, credential, or exception-text field. |
| Trace mutation after evaluation starts | The recorder is append-only and sealing exposes an immutable Core `WorkflowTrace`. |
| Parent-edge forgery | Parent IDs must already exist before an event is appended. |
| Callback correlation confusion | LangChain runs require caller-owned templates, one start, and one terminal callback; unknown or duplicate lifecycle events fail closed. |
| Collector or SaaS side effect | The OTLP bridge is in-memory JSON only and never configures an endpoint, provider, or exporter. |
| Semantic drift | `agentproof-otel` owns OTLP decoding and mapping; this SDK emits only its documented allowlist. |

## Non-security claims

The SDK does not prove that an observed tool call occurred, that an approval was genuine, that a
framework callback is complete, or that host OpenTelemetry telemetry was exported. It records only
the typed observations provided by the host application.
