# Capture and OTLP mapping

`ToolObservation` is intentionally narrower than a general tracing event. It records only fields
needed by Core, Policy, Replay, and the published OTel normalizer.

| SDK input | Core output | OTLP JSON export | Deliberately excluded |
|---|---|---|---|
| `event_id` | `ToolCall.event_id` | Deterministic derived `spanId` | Raw framework run ID. |
| `timestamp` | UTC `ToolCall.timestamp` | `startTimeUnixNano` and `endTimeUnixNano` | Duration inference. |
| `actor` | `ToolCall.actor` | `agentproof.actor.id`, `agentproof.actor.kind` | Actor display name. |
| `tool` | `ToolCall.tool` | `gen_ai.tool.name`, resource `service.name` | Tool version and server name as payload attributes. |
| Side effect/capabilities/labels | Typed Core fields | Documented `agentproof.*` allowlist | Arbitrary attributes. |
| Outcome | `ToolCall.outcome` | OTLP status code `ERROR` only for failure | Error message or exception text. |
| Approval | `ToolCall.approval` | Not exported | Approval actor display name or approval ID. |

The SDK’s `sdk` object is fixed provenance, not caller-supplied attributes. `agentproof-otel` remains
responsible for decoding the resulting OTLP JSON and deciding which spans are eligible evidence.
