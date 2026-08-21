"""Deterministic, local OTLP JSON bridge for the published AgentProof OTel normalizer."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

from agentproof_core import EventOutcome, WorkflowTrace


def _hex_identifier(value: str, length: int) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:length]


def _unix_nanos(value: datetime) -> int:
    normalized = value.astimezone(timezone.utc)
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    delta = normalized - epoch
    return ((delta.days * 86_400 + delta.seconds) * 1_000_000_000) + (delta.microseconds * 1_000)


def _string_attribute(key: str, value: str) -> dict[str, Any]:
    return {"key": key, "value": {"stringValue": value}}


def _string_array_attribute(key: str, values: tuple[str, ...]) -> dict[str, Any]:
    return {
        "key": key,
        "value": {"arrayValue": {"values": [{"stringValue": value} for value in values]}},
    }


def to_otlp_json(trace: WorkflowTrace) -> dict[str, Any]:
    """Create an in-memory OTLP JSON envelope without a provider, exporter, or network I/O."""

    raw_trace_id = _hex_identifier(f"trace:{trace.trace_id}", 32)
    span_ids = {
        event.event_id: _hex_identifier(f"span:{event.event_id}", 16) for event in trace.events
    }
    spans: list[dict[str, Any]] = []
    for event in trace.events:
        timestamp_nanos = str(_unix_nanos(event.timestamp))
        attributes = [
            _string_attribute("gen_ai.tool.name", event.tool.name),
            _string_attribute("agentproof.actor.id", event.actor.actor_id),
            _string_attribute("agentproof.actor.kind", event.actor.kind.value),
            _string_attribute("agentproof.side_effect", event.side_effect.value),
            _string_array_attribute(
                "agentproof.requested_capabilities", event.requested_capabilities
            ),
            _string_array_attribute(
                "agentproof.input_labels", tuple(label.value for label in event.input_labels)
            ),
            _string_array_attribute(
                "agentproof.output_labels", tuple(label.value for label in event.output_labels)
            ),
        ]
        span: dict[str, Any] = {
            "traceId": raw_trace_id,
            "spanId": span_ids[event.event_id],
            "name": event.tool.name,
            "kind": 1,
            "startTimeUnixNano": timestamp_nanos,
            "endTimeUnixNano": timestamp_nanos,
            "attributes": attributes,
            "status": {"code": 2 if event.outcome == EventOutcome.FAILED else 0},
        }
        if event.parent_event_id is not None:
            span["parentSpanId"] = span_ids[event.parent_event_id]
        spans.append(span)
    return {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        _string_attribute("service.name", trace.source),
                        _string_attribute("agentproof.sdk.name", "agentproof-python"),
                        _string_attribute("agentproof.sdk.version", "0.1"),
                    ]
                },
                "scopeSpans": [
                    {"scope": {"name": "agentproof.python", "version": "0.1"}, "spans": spans}
                ],
            }
        ]
    }


def normalize_export(trace: WorkflowTrace) -> Any:
    """Normalize the local export through the optional published AgentProof OTel dependency."""

    try:
        from agentproof_otel import normalize_otlp
    except ImportError as error:
        raise RuntimeError(
            "normalize_export requires the agentproof-python[otel] extra with "
            "agentproof-otel installed."
        ) from error
    return normalize_otlp(to_otlp_json(trace))
