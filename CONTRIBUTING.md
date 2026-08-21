# Contributing

Contributions must preserve AgentProof Python’s local-first, payload-free SDK boundary. Do not add
network clients, global OpenTelemetry configuration, automatic payload capture, tool execution,
credential handling, or implicit framework inference.

Run `ruff check .`, `ruff format --check .`, `mypy`, and `pytest` before proposing a change. Every
new capture field, adapter behavior, or exported OTLP attribute requires deterministic tests and a
documented compatibility assessment.
