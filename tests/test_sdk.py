from __future__ import annotations

from datetime import timedelta

import pytest
from agentproof_core import EventOutcome, SideEffect

from agentproof_python import RecorderStateError, ToolObservation


def test_recorder_assigns_ordered_events_and_seals_immutable_trace(recorder, observation) -> None:
    first = recorder.record_tool(observation)
    recorder.record_tool(
        ToolObservation(
            event_id="inventory-write",
            timestamp=observation.timestamp + timedelta(seconds=1),
            actor=observation.actor,
            tool=observation.tool,
            side_effect=SideEffect.WRITE,
            parent_event_id=first.event_id,
        )
    )
    trace = recorder.seal()

    assert [event.sequence for event in trace.events] == [1, 2]
    assert trace.events[1].parent_event_id == "inventory-read"
    assert trace.metadata["sdk"]["adapter"] == "agentproof-python"
    assert recorder.seal() is trace
    with pytest.raises(RecorderStateError, match="sealed"):
        recorder.record_tool(observation)


def test_recorder_rejects_empty_duplicate_and_forward_parent_observations(
    recorder, observation
) -> None:
    with pytest.raises(RecorderStateError, match="at least one"):
        recorder.seal()
    with pytest.raises(RecorderStateError, match="earlier"):
        recorder.record_tool(
            ToolObservation(
                event_id="child",
                timestamp=observation.timestamp,
                actor=observation.actor,
                tool=observation.tool,
                side_effect=observation.side_effect,
                parent_event_id="absent",
            )
        )
    recorder.record_tool(observation)
    with pytest.raises(RecorderStateError, match="Duplicate"):
        recorder.record_tool(observation)


def test_context_and_decorator_capture_outcome_without_payload_capture(
    recorder, observation
) -> None:
    with recorder.capture(observation):
        ignored_payload = {"arguments": "secret", "result": "secret"}
        assert ignored_payload
    failed = ToolObservation(
        event_id="inventory-fail",
        timestamp=observation.timestamp + timedelta(seconds=1),
        actor=observation.actor,
        tool=observation.tool,
        side_effect=observation.side_effect,
    )
    with pytest.raises(RuntimeError, match="untrusted"), recorder.capture(failed):
        raise RuntimeError("untrusted exception detail")

    @recorder.decorate(
        ToolObservation(
            event_id="inventory-decorated",
            timestamp=observation.timestamp + timedelta(seconds=2),
            actor=observation.actor,
            tool=observation.tool,
            side_effect=observation.side_effect,
        )
    )
    def read(secret: str) -> str:
        return secret

    assert read("not-captured") == "not-captured"
    trace = recorder.seal()
    assert [event.outcome for event in trace.events] == [
        EventOutcome.SUCCEEDED,
        EventOutcome.FAILED,
        EventOutcome.SUCCEEDED,
    ]
    assert "secret" not in trace.model_dump_json()
    assert "untrusted exception detail" not in trace.model_dump_json()
