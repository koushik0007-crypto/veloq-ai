from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID

from app.schemas.orchestration import OrchestrationEvent


class EventEmitter(ABC):
    @abstractmethod
    def emit(self, event: OrchestrationEvent) -> None:
        raise NotImplementedError


class InMemoryEventEmitter(EventEmitter):
    def __init__(self) -> None:
        self.events: list[OrchestrationEvent] = []

    def emit(self, event: OrchestrationEvent) -> None:
        self.events.append(event)


def build_event(
    execution_id: UUID,
    event_type: str,
    phase: str,
    message: str,
    payload: dict[str, Any],
    agent_name: str | None = None,
    duration_ms: int | None = None,
) -> OrchestrationEvent:
    return OrchestrationEvent(
        execution_id=execution_id,
        event_type=event_type,
        phase=phase,
        agent_name=agent_name,
        message=message,
        duration_ms=duration_ms,
        payload=payload,
    )
