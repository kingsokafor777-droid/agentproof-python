from datetime import datetime, timezone

import pytest
from agentproof_core import ActorKind, ActorRef, SideEffect, ToolRef

from agentproof_python import ToolObservation, TraceRecorder


@pytest.fixture
def recorded_at() -> datetime:
    return datetime(2026, 8, 21, tzinfo=timezone.utc)


@pytest.fixture
def observation(recorded_at: datetime) -> ToolObservation:
    return ToolObservation(
        event_id="inventory-read",
        timestamp=recorded_at,
        actor=ActorRef(actor_id="order-agent", kind=ActorKind.AGENT),
        tool=ToolRef(server_id="inventory", name="get_stock"),
        side_effect=SideEffect.READ,
        requested_capabilities=("inventory.read",),
    )


@pytest.fixture
def recorder(recorded_at: datetime) -> TraceRecorder:
    return TraceRecorder(trace_id="checkout-review", source="storefront", recorded_at=recorded_at)
