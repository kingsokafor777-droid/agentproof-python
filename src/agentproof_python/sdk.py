"""Typed, payload-free construction of immutable AgentProof Core workflow traces."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime
from functools import wraps
from typing import Any, ParamSpec, TypeVar

from agentproof_core import (
    ActorRef,
    Approval,
    DataClassification,
    EventOutcome,
    SideEffect,
    ToolCall,
    ToolRef,
    WorkflowTrace,
)

_P = ParamSpec("_P")
_T = TypeVar("_T")


class RecorderStateError(RuntimeError):
    """Raised when the append-only local trace recorder would lose evidence integrity."""


@dataclass(frozen=True)
class ToolObservation:
    """One typed, payload-free tool observation to append to a local workflow trace."""

    event_id: str
    timestamp: datetime
    actor: ActorRef
    tool: ToolRef
    side_effect: SideEffect
    outcome: EventOutcome = EventOutcome.SUCCEEDED
    parent_event_id: str | None = None
    approval: Approval = field(default_factory=Approval)
    requested_capabilities: tuple[str, ...] = ()
    input_labels: tuple[DataClassification, ...] = ()
    output_labels: tuple[DataClassification, ...] = ()

    def as_tool_call(self, sequence: int) -> ToolCall:
        """Build the strict Core event without accepting payload or arbitrary attributes."""

        return ToolCall(
            event_id=self.event_id,
            sequence=sequence,
            timestamp=self.timestamp,
            actor=self.actor,
            tool=self.tool,
            outcome=self.outcome,
            side_effect=self.side_effect,
            parent_event_id=self.parent_event_id,
            approval=self.approval,
            requested_capabilities=self.requested_capabilities,
            input_labels=self.input_labels,
            output_labels=self.output_labels,
            attributes={"sdk": {"adapter": "agentproof-python", "adapter_version": "0.1"}},
        )


class TraceRecorder:
    """Append-only local recorder that seals one immutable Core workflow trace."""

    def __init__(
        self,
        *,
        trace_id: str,
        source: str,
        recorded_at: datetime,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._trace_id = trace_id
        self._source = source
        self._recorded_at = recorded_at
        self._metadata = {} if metadata is None else metadata.copy()
        self._events: list[ToolCall] = []
        self._event_ids: set[str] = set()
        self._sealed: WorkflowTrace | None = None

    @property
    def is_sealed(self) -> bool:
        """Return whether this recorder has already exposed immutable Core evidence."""

        return self._sealed is not None

    def record_tool(self, observation: ToolObservation) -> ToolCall:
        """Append one observed event after enforcing Core-compatible local ordering."""

        if self._sealed is not None:
            raise RecorderStateError(
                "A sealed recorder cannot accept additional tool observations."
            )
        if observation.event_id in self._event_ids:
            raise RecorderStateError(f"Duplicate event_id: {observation.event_id}")
        if (
            observation.parent_event_id is not None
            and observation.parent_event_id not in self._event_ids
        ):
            raise RecorderStateError("parent_event_id must refer to an earlier recorded event.")
        event = observation.as_tool_call(sequence=len(self._events) + 1)
        self._events.append(event)
        self._event_ids.add(event.event_id)
        return event

    @contextmanager
    def capture(self, observation: ToolObservation) -> Iterator[None]:
        """Record a success or failure outcome without reading call payloads or exception text."""

        try:
            yield
        except BaseException:
            self.record_tool(replace(observation, outcome=EventOutcome.FAILED))
            raise
        else:
            self.record_tool(observation)

    def decorate(
        self, observation: ToolObservation
    ) -> Callable[[Callable[_P, _T]], Callable[_P, _T]]:
        """Return a payload-blind decorator that appends exactly one observation per call."""

        def decorator(function: Callable[_P, _T]) -> Callable[_P, _T]:
            @wraps(function)
            def wrapped(*args: _P.args, **kwargs: _P.kwargs) -> _T:
                with self.capture(observation):
                    return function(*args, **kwargs)

            return wrapped

        return decorator

    def seal(self) -> WorkflowTrace:
        """Return and memoize the immutable Core trace.

        A second seal is intentionally idempotent.
        """

        if self._sealed is None:
            if not self._events:
                raise RecorderStateError(
                    "A recorder requires at least one observed tool event to seal."
                )
            metadata = {
                **self._metadata,
                "sdk": {"adapter": "agentproof-python", "adapter_version": "0.1"},
            }
            self._sealed = WorkflowTrace(
                trace_id=self._trace_id,
                source=self._source,
                recorded_at=self._recorded_at,
                events=tuple(self._events),
                metadata=metadata,
            )
        return self._sealed
