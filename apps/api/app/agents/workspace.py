from __future__ import annotations

from app.agents.base import Agent
from app.ai.prompts import action_summary
from app.schemas.agent import AgentInput, AgentOutput, AgentRole


class WorkspaceAgent(Agent):
    role = AgentRole.action

    async def execute(self, agent_input: AgentInput) -> AgentOutput:
        context = self.build_context(agent_input)
        request_text = str(agent_input.payload.get("request", {}).get("message", ""))
        upstream = agent_input.payload.get("upstream", {})
        planner_summary = str(upstream.get("planner", {}).get("summary", "no planner context"))
        memory_summary = str(upstream.get("memory", {}).get("summary", "no memory context"))
        return AgentOutput(
            execution_id=agent_input.execution_id,
            request_id=agent_input.request_id,
            agent=self.identity,
            status="completed",
            payload={
                "action": "deterministic",
                "summary": action_summary(request_text, planner_summary, memory_summary),
                "planner_summary": planner_summary,
                "memory_summary": memory_summary,
                "result": "deterministic action complete",
                "execution_id": str(context.execution_id),
            },
        )
