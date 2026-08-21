# AgentProof Python

`agentproof-python` is a typed, local-first SDK for constructing strict AgentProof Core workflow
traces from explicit **payload-free** tool observations. It includes an optional LangChain tool
lifecycle callback and deterministic OTLP JSON bridge for the published `agentproof-otel`
normalizer.

## What it does

| Capability | Boundary |
|---|---|
| Typed capture | Appends explicit actor, tool, side-effect, approval, capability, label, timestamp, and outcome fields to one immutable Core trace. |
| Python adapter | Decorator and context-manager helpers record only success/failure; they never inspect call arguments, returns, or exception text. |
| LangChain adapter | Optional callback handler records only caller-templated tool lifecycle outcomes. Tool input, output, errors, serialized metadata, tags, and kwargs are discarded. |
| OTLP bridge | Creates a deterministic in-memory OTLP JSON envelope compatible with `agentproof-otel`; no provider, collector, exporter endpoint, or network activity is configured. |

## Non-goals

The SDK does not execute tools, invoke models, run policies, redact arbitrary payloads, connect to a
collector, configure global OpenTelemetry state, claim authorization, or infer tool safety. It
accepts metadata, not user content; do not put secrets or end-user data in identifiers or metadata.

## Quick start

```python
from datetime import datetime, timezone

from agentproof_core import ActorKind, ActorRef, SideEffect, ToolRef
from agentproof_python import ToolObservation, TraceRecorder

recorder = TraceRecorder(
    trace_id="checkout-review",
    source="storefront",
    recorded_at=datetime(2026, 8, 21, tzinfo=timezone.utc),
)
recorder.record_tool(
    ToolObservation(
        event_id="inventory-read",
        timestamp=datetime(2026, 8, 21, tzinfo=timezone.utc),
        actor=ActorRef(actor_id="order-agent", kind=ActorKind.AGENT),
        tool=ToolRef(server_id="inventory", name="get_stock"),
        side_effect=SideEffect.READ,
    )
)
trace = recorder.seal()
```

The Core trace can be evaluated with `agentproof-policy`, replayed with `agentproof-replay`, or
converted locally with `to_otlp_json(trace)`. See [the architecture contract](docs/architecture.md),
[compatibility policy](docs/compatibility.md), and [threat model](docs/threat-model.md).

## Installation

The default runtime requires `agentproof-core`. The `langchain` and `otel` extras are opt-in.

```shell
pip install agentproof-python
pip install "agentproof-python[langchain,otel]"
```

Until AgentProof packages are distributed through a package index, install released foundational
repositories from their reviewed release commits as shown in the CI workflow. Do not replace an
immutable dependency pin with a moving branch reference in security-sensitive CI.

## Local CLI

```shell
agentproof-python validate fixtures/safe-python.trace.json
agentproof-python otel-json fixtures/safe-python.trace.json --output trace.otlp.json
```

The CLI reads and writes local UTF-8 files only.

## Development

```shell
python -m pip install "git+https://github.com/kingsokafor777-droid/agentproof-core.git@0c7f149bce6402cd4b91b08010a5a800b21f5d71"
python -m pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
```

The test suite is deterministic and offline. It uses no credentials, OpenTelemetry collector,
agent/model runtime, or live tool.

## License

Apache-2.0. See [LICENSE](LICENSE).
