from __future__ import annotations

from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class AgentRole(str, Enum):
    orchestrator = "orchestrator"
    memory = "memory"
    planner = "planner"
    action = "action"
    workspace = "workspace"


class AgentIdentity(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    role: AgentRole
    name: str


class AgentInput(BaseModel):
    execution_id: UUID = Field(default_factory=uuid4)
    request_id: UUID = Field(default_factory=uuid4)
    agent: AgentIdentity
    payload: dict[str, Any] = Field(default_factory=dict)


class AgentOutput(BaseModel):
    execution_id: UUID
    request_id: UUID
    agent: AgentIdentity
    status: str = "placeholder"
    payload: dict[str, Any] = Field(default_factory=dict)


class AgentHandoff(BaseModel):
    from_agent: AgentIdentity
    to_agent: AgentIdentity
    execution_id: UUID
    request_id: UUID
    summary: str
    payload: dict[str, Any] = Field(default_factory=dict)
