# AgentProof Python architecture

## Purpose and non-goals

`agentproof-python` is a **local, typed capture SDK**. It builds strict `agentproof-core`
`WorkflowTrace` evidence from explicit tool-call observations, provides one bounded LangChain callback
adapter, and emits an in-memory OTLP JSON envelope that `agentproof-otel` can normalize. It does not
start an OpenTelemetry collector, install a tracer provider, configure an exporter, call an LLM,
execute a tool, make a network request, or evaluate a policy.

OpenTelemetry documents tracers and spans as application instrumentation primitives, while exporters
and collector connectivity are application configuration concerns.[1] [2] This repository therefore
does not own a global provider or endpoint. It produces a local interchange payload and leaves
transport to the host application.

## Public surface

| API | Responsibility | Security-relevant behavior |
|---|---|---|
| `TraceRecorder` | Owns one ordered, in-memory Core trace under construction. | Requires stable non-secret IDs; rejects mutation after `seal()`. |
| `ToolObservation` | Typed, payload-free event input. | Has no prompt, argument, result, response-body, header, or credential field. |
| `record_tool()` | Adds one observed tool event. | Sequences are assigned internally and parent IDs must already exist. |
| `capture_tool()` | Decorator/context adapter for Python callables. | Captures outcome only; never inspects arguments, return values, or exceptions. |
| `LangChainToolCallback` | Optional callback adapter for LangChain tool lifecycle hooks. | Requires caller-owned explicit tool metadata; never forwards callback payloads or serialized inputs. |
| `to_otlp_json()` | Creates one deterministic OTLP JSON export envelope. | Emits only the AgentProof mapping allowlist plus OTel identity/provenance fields. |
| `normalize_export()` | Thin handoff to the published `agentproof-otel` API. | Performs no second mapping policy; malformed output fails through the OTel normalizer. |

## Capture semantics

`TraceRecorder` is constructed with `trace_id`, `source`, a UTC `recorded_at`, and optional small
JSON-compatible metadata. A successful `record_tool()` call creates one `ToolCall` with a contiguous
sequence number, an explicit UTC timestamp, an optional earlier parent event, typed actor/tool/
approval/side-effect/label fields, and a small allowlisted `sdk` provenance object. No generated
timestamp or random identifier appears in deterministic fixture paths: callers supply values or a
test clock.

The recorder uses an explicit lifecycle:

```text
open -> event appended* -> sealed
             |                 |
             └-> invalid input  └-> all further writes fail closed
```

`seal()` returns an immutable `WorkflowTrace`. It may be called exactly once and exposes Core’s
canonical fingerprint only through the sealed trace. A recorder cannot reorder events, replace an
event, or infer whether a tool action was authorized or safe.

## Framework adapter boundary

The `langchain` extra is optional. When installed, `LangChainToolCallback` implements the stable
tool lifecycle callback names used by LangChain’s callback interface. It receives a user-supplied,
immutable mapping from tool run IDs to `ToolObservation` templates. `on_tool_start` records only the
template identity and timestamp; `on_tool_end` or `on_tool_error` finalizes the outcome. It never
serializes `input_str`, `output`, exception text, callback kwargs, run metadata, tags, or arbitrary
tool objects.

Unknown callbacks, duplicate terminal callbacks, absent templates, non-string run IDs, and terminal
events for unseen runs are diagnostics or explicit errors according to the documented local mode;
they are never converted into verified Core evidence. The adapter is a compatibility convenience,
not a LangChain security verdict or an execution wrapper.

## OpenTelemetry bridge

`to_otlp_json(trace)` creates the narrow OTLP JSON structure accepted by `agentproof-otel`:

| OTLP location | Value |
|---|---|
| Resource attributes | `service.name` from the Core source and fixed SDK provenance. |
| Scope | `agentproof.python`, version `0.1`. |
| Span IDs | Deterministic 32-hex/16-hex values derived from the Core trace/event identities. |
| Span name | The typed tool name, never arguments or user content. |
| Allowed attributes | `gen_ai.tool.name`, `agentproof.actor.*`, side effect, capabilities, and labels. |
| Status | `ERROR` only for `EventOutcome.FAILED`; otherwise `UNSET`. |

The bridge intentionally omits arbitrary Core attributes, approvals, display names, tool versions,
metadata, prompts, arguments, outputs, exception text, and sensitive values. `agentproof-otel`
remains the sole owner of OTLP decoding, semantic-key selection, and OTLP-to-Core normalization.

## Compatibility and privacy policy

The first release supports Python 3.10–3.13, `agentproof-core` 0.1.0, and the released
`agentproof-otel` 0.1.0 public APIs. It follows semantic versioning: additive optional fields and
helpers are minor changes; changes to exported trace content or capture behavior are major changes.
The optional LangChain adapter accepts the declared supported `langchain-core` range but is isolated
from the default runtime dependency set.

The SDK accepts **metadata**, not content. Callers must never pass secrets or end-user data as IDs,
names, capabilities, labels, or metadata. The package does not redact arbitrary input because it
does not accept payload-bearing parameters in the first place. It is the host application’s
responsibility to configure any external OpenTelemetry exporter securely.

## Release acceptance criteria

Release requires sealed deterministic recorder/OTLP fixtures; strict Core and OTel round-trip tests;
test coverage of closed-recorder, parent-order, callback correlation, and privacy failure paths;
Ruff, strict mypy, ≥95% branch coverage, build and metadata checks; immutable-pinned CI/CodeQL; and
no network, credentials, LLM, agent, tool, or collector activity in the test suite.

## References

[1]: https://opentelemetry.io/docs/languages/python/instrumentation/ "OpenTelemetry Python instrumentation"
[2]: https://opentelemetry.io/docs/specs/otel/trace/api/ "OpenTelemetry tracing API"
