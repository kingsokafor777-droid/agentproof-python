"""Optional, payload-blind LangChain tool-lifecycle adapter."""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from agentproof_core import (
    ActorRef,
    Approval,
    DataClassification,
    EventOutcome,
    SideEffect,
    ToolRef,
)

from agentproof_python.sdk import RecorderStateError, ToolObservation, TraceRecorder

try:
    from langchain_core.callbacks.base import BaseCallbackHandler  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - exercised through the no-extra import boundary.

    class BaseCallbackHandler:  # type: ignore[no-redef]
        """Minimal fallback that keeps the default SDK dependency-free."""


@dataclass(frozen=True)
class ToolTemplate:
    """Caller-owned static metadata for a LangChain tool run; no payload fields are accepted."""

    event_id_prefix: str
    actor: ActorRef
    tool: ToolRef
    side_effect: SideEffect
    approval: Approval = field(default_factory=Approval)
    requested_capabilities: tuple[str, ...] = ()
    input_labels: tuple[DataClassification, ...] = ()
    output_labels: tuple[DataClassification, ...] = ()
    parent_event_id: str | None = None

    def observation(
        self, run_id: str, timestamp: datetime, outcome: EventOutcome
    ) -> ToolObservation:
        """Create a stable, non-payload observation identity for one framework run."""

        suffix = hashlib.sha256(run_id.encode("utf-8")).hexdigest()[:16]
        return ToolObservation(
            event_id=f"{self.event_id_prefix}.{suffix}",
            timestamp=timestamp,
            actor=self.actor,
            tool=self.tool,
            side_effect=self.side_effect,
            outcome=outcome,
            parent_event_id=self.parent_event_id,
            approval=self.approval,
            requested_capabilities=self.requested_capabilities,
            input_labels=self.input_labels,
            output_labels=self.output_labels,
        )


class LangChainToolCallback(BaseCallbackHandler):  # type: ignore[misc]
    """Record only configured tool lifecycle outcomes from a LangChain callback stream.

    The handler intentionally ignores serialized tool metadata, input strings, outputs, errors,
    tags, and callback kwargs. A run must have a caller-provided `ToolTemplate` before it can become
    AgentProof evidence.
    """

    raise_error = True
    run_inline = True
    ignore_llm = True
    ignore_chain = True
    ignore_agent = True
    ignore_retriever = True
    ignore_chat_model = True

    def __init__(
        self,
        recorder: TraceRecorder,
        templates: Mapping[str, ToolTemplate],
        *,
        clock: Callable[[], datetime],
    ) -> None:
        super().__init__()
        self._recorder = recorder
        self._templates = dict(templates)
        self._clock = clock
        self._active: dict[str, ToolTemplate] = {}

    @staticmethod
    def _run_key(run_id: Any) -> str:
        value = str(run_id)
        if not value:
            raise RecorderStateError("LangChain callback run_id must be a non-empty value.")
        return value

    def on_tool_start(
        self,
        serialized: Any,
        input_str: str,
        *,
        run_id: Any,
        parent_run_id: Any = None,
        **kwargs: Any,
    ) -> None:
        """Register a configured run without retaining serialized metadata or input content."""

        del serialized, input_str, parent_run_id, kwargs
        key = self._run_key(run_id)
        if key in self._active:
            raise RecorderStateError("A LangChain tool run may not start twice.")
        template = self._templates.get(key)
        if template is None:
            raise RecorderStateError("No explicit ToolTemplate exists for this LangChain tool run.")
        self._active[key] = template

    def _finish(self, run_id: Any, outcome: EventOutcome) -> None:
        key = self._run_key(run_id)
        template = self._active.pop(key, None)
        if template is None:
            raise RecorderStateError(
                "A LangChain terminal callback requires one active configured run."
            )
        self._recorder.record_tool(template.observation(key, self._clock(), outcome))

    def on_tool_end(
        self,
        output: Any,
        *,
        run_id: Any,
        parent_run_id: Any = None,
        **kwargs: Any,
    ) -> None:
        """Record a configured successful tool run while intentionally discarding its output."""

        del output, parent_run_id, kwargs
        self._finish(run_id, EventOutcome.SUCCEEDED)

    def on_tool_error(
        self,
        error: BaseException,
        *,
        run_id: Any,
        parent_run_id: Any = None,
        **kwargs: Any,
    ) -> None:
        """Record a configured failed tool run while intentionally discarding exception content."""

        del error, parent_run_id, kwargs
        self._finish(run_id, EventOutcome.FAILED)
