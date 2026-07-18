from __future__ import annotations

import json
from typing import Any

from app.ai import AIMessage, AIProvider, AIProviderError, planner_messages
from app.agents.base import Agent
from app.core.config import settings
from app.schemas.agent import AgentInput, AgentOutput, AgentRole


class PlannerAgent(Agent):
    role = AgentRole.planner

    def __init__(self, ai_provider: AIProvider | None = None, name: str | None = None) -> None:
        super().__init__(name=name)
        self.ai_provider = ai_provider

    async def execute(self, agent_input: AgentInput) -> AgentOutput:
        context = self.build_context(agent_input)
        request_text = str(agent_input.payload.get("request", {}).get("message", ""))
        upstream = agent_input.payload.get("upstream", {})
        memory_summary = str(upstream.get("memory", {}).get("summary", "no memory context"))
        provider = self.ai_provider

        if provider is None:
            return self.placeholder_output(agent_input, self._fallback_payload(request_text, memory_summary, reason="provider missing"))

        try:
            completion = await provider.complete(
                model=settings.ai_model,
                messages=[AIMessage(**message) for message in planner_messages(request_text, memory_summary)],
                temperature=0.1,
            )
            payload = self._parse_completion(completion.content)
            payload["model"] = completion.model
            payload["latency_ms"] = completion.latency_ms
            if completion.usage is not None:
                payload["usage"] = {
                    "input_tokens": completion.usage.input_tokens,
                    "output_tokens": completion.usage.output_tokens,
                    "total_tokens": completion.usage.total_tokens,
                }
            payload.setdefault("execution_id", str(context.execution_id))
            payload.setdefault("memory_summary", memory_summary)
            return AgentOutput(
                execution_id=agent_input.execution_id,
                request_id=agent_input.request_id,
                agent=self.identity,
                status=str(payload.get("status", "completed")),
                payload=payload,
            )
        except AIProviderError as exc:
            return self.placeholder_output(agent_input, self._fallback_payload(request_text, memory_summary, reason=str(exc)))
        except Exception as exc:
            return self.placeholder_output(agent_input, self._fallback_payload(request_text, memory_summary, reason=str(exc)))

    def _parse_completion(self, content: str) -> dict[str, Any]:
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            return {
                "summary": content.strip() or "Planner returned no content.",
                "plan": ["review request", "use retrieved memory", "prepare response"],
                "answer": content.strip() or "I could not produce a structured plan.",
                "status": "fallback",
            }

        if isinstance(parsed, dict):
            return parsed

        return {
            "summary": "Planner returned an unexpected payload.",
            "plan": ["review request", "use retrieved memory", "prepare response"],
            "answer": "Planner output was not structured as expected.",
            "status": "fallback",
        }

    def _fallback_payload(self, request_text: str, memory_summary: str, reason: str) -> dict[str, Any]:
        return {
            "plan": ["review request", "use memory context", "prepare response"],
            "summary": f"Fallback plan for {request_text[:80]}",
            "answer": settings.ai_fallback_answer,
            "memory_summary": memory_summary,
            "status": "fallback",
            "error": reason,
        }
