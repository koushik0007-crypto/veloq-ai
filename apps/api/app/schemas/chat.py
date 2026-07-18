from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.schemas.orchestration import OrchestrationEvent, OrchestrationResult
from app.schemas.memory import MemoryDecision


class ChatRequest(BaseModel):
    request_id: UUID = Field(default_factory=uuid4)
    message: str
    conversation_id: UUID | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    request_id: UUID
    execution_id: UUID
    answer: str
    timeline: list[OrchestrationEvent] = Field(default_factory=list)
    orchestration: OrchestrationResult
    memory_decision: MemoryDecision | None = None

