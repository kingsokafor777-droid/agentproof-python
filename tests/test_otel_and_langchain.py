from __future__ import annotations

from datetime import timedelta

import pytest
from agentproof_core import EventOutcome

from agentproof_python import LangChainToolCallback, RecorderStateError, ToolTemplate, to_otlp_json


def test_otlp_bridge_is_deterministic_payload_minimized_and_normalizable(
    recorder, observation
) -> None:
    recorder.record_tool(observation)
    trace = recorder.seal()
    first = to_otlp_json(trace)
    second = to_otlp_json(trace)

    assert first == second
    resource = first["resourceSpans"][0]["resource"]["attributes"]
    assert {attribute["key"] for attribute in resource} == {
        "service.name",
        "agentproof.sdk.name",
        "agentproof.sdk.version",
    }
    span = first["resourceSpans"][0]["scopeSpans"][0]["spans"][0]
    keys = {attribute["key"] for attribute in span["attributes"]}
    assert keys == {
        "gen_ai.tool.name",
        "agentproof.actor.id",
        "agentproof.actor.kind",
        "agentproof.side_effect",
        "agentproof.requested_capabilities",
        "agentproof.input_labels",
        "agentproof.output_labels",
    }
    assert "input-secret" not in str(first)

    from agentproof_otel import normalize_otlp

    result = normalize_otlp(first)
    assert result.traces[0].events[0].tool.name == observation.tool.name
    assert result.traces[0].events[0].actor.actor_id == observation.actor.actor_id


def test_otlp_bridge_preserves_only_earlier_parent_event(recorder, observation) -> None:
    recorder.record_tool(observation)
    recorder.record_tool(
        observation.__class__(
            event_id="inventory-child",
            timestamp=observation.timestamp + timedelta(seconds=1),
            actor=observation.actor,
            tool=observation.tool,
            side_effect=observation.side_effect,
            parent_event_id="inventory-read",
            outcome=EventOutcome.FAILED,
        )
    )
    spans = to_otlp_json(recorder.seal())["resourceSpans"][0]["scopeSpans"][0]["spans"]
    assert "parentSpanId" not in spans[0]
    assert spans[1]["parentSpanId"] == spans[0]["spanId"]
    assert spans[1]["status"]["code"] == 2


def test_langchain_callback_discards_callback_payloads_and_correlates_lifecycle(
    recorder, observation
) -> None:
    template = ToolTemplate(
        event_id_prefix="langchain.inventory",
        actor=observation.actor,
        tool=observation.tool,
        side_effect=observation.side_effect,
        requested_capabilities=observation.requested_capabilities,
    )
    callback = LangChainToolCallback(
        recorder,
        {"run-one": template, "run-two": template},
        clock=lambda: observation.timestamp,
    )
    callback.on_tool_start({"name": "contains-secret"}, "input-secret", run_id="run-one")
    callback.on_tool_end("output-secret", run_id="run-one")
    callback.on_tool_start({}, "input-secret", run_id="run-two")
    callback.on_tool_error(RuntimeError("exception-secret"), run_id="run-two")
    trace = recorder.seal()

    assert [event.outcome for event in trace.events] == [
        EventOutcome.SUCCEEDED,
        EventOutcome.FAILED,
    ]
    rendered = trace.model_dump_json()
    assert "secret" not in rendered
    assert "run-one" not in rendered


def test_langchain_callback_fails_closed_for_unknown_duplicate_and_unstarted_runs(
    recorder, observation
) -> None:
    template = ToolTemplate(
        event_id_prefix="langchain.inventory",
        actor=observation.actor,
        tool=observation.tool,
        side_effect=observation.side_effect,
    )
    callback = LangChainToolCallback(
        recorder, {"run-one": template}, clock=lambda: observation.timestamp
    )
    with pytest.raises(RecorderStateError, match="No explicit"):
        callback.on_tool_start({}, "content", run_id="unknown")
    with pytest.raises(RecorderStateError, match="active configured"):
        callback.on_tool_end("content", run_id="run-one")
    callback.on_tool_start({}, "content", run_id="run-one")
    with pytest.raises(RecorderStateError, match="start twice"):
        callback.on_tool_start({}, "content", run_id="run-one")
    callback.on_tool_end("content", run_id="run-one")
    with pytest.raises(RecorderStateError, match="active configured"):
        callback.on_tool_error(RuntimeError("content"), run_id="run-one")
