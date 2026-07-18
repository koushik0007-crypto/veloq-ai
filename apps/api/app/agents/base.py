from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from app.schemas.agent import AgentIdentity, AgentInput, AgentOutput, AgentRole


@dataclass(slots=True)
class AgentContext:
    execution_id: UUID
    request_id: UUID
    input_payload: dict[str, Any]


class Agent(ABC):
    role: AgentRole

    def __init__(self, name: str | None = None) -> None:
        self.identity = AgentIdentity(role=self.role, name=name or self.role.value)

    @abstractmethod
    async def execute(self, agent_input: AgentInput) -> AgentOutput:
        raise NotImplementedError

    def build_context(self, agent_input: AgentInput) -> AgentContext:
        return AgentContext(
            execution_id=agent_input.execution_id,
            request_id=agent_input.request_id,
            input_payload=agent_input.payload,
        )

    def placeholder_output(self, agent_input: AgentInput, payload: dict[str, Any]) -> AgentOutput:
        return AgentOutput(
            execution_id=agent_input.execution_id,
            request_id=agent_input.request_id,
            agent=self.identity,
            status=str(payload.get("status", "placeholder")),
            payload=payload,
        )
