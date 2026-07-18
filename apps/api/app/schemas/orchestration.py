from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.schemas.agent import AgentHandoff, AgentOutput


class OrchestrationRequest(BaseModel):
    request_id: UUID = Field(default_factory=uuid4)
    input: dict[str, Any] = Field(default_factory=dict)


class OrchestrationStep(BaseModel):
    name: str
    output: AgentOutput
    handoff: AgentHandoff | None = None


class OrchestrationEvent(BaseModel):
    event_id: UUID = Field(default_factory=uuid4)
    execution_id: UUID
    event_type: str
    phase: str
    agent_name: str | None = None
    message: str
    duration_ms: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class OrchestrationResult(BaseModel):
    execution_id: UUID
    request_id: UUID
    status: str
    steps: list[OrchestrationStep] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)
    events: list[OrchestrationEvent] = Field(default_factory=list)
