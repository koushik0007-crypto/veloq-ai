from __future__ import annotations

import json
from uuid import UUID

from app.ai import AIMessage, AIProvider, AIProviderError, memory_messages, memory_extraction_messages
from app.agents.base import Agent
from app.core.config import settings
from app.schemas.agent import AgentInput, AgentOutput, AgentRole
from app.schemas.memory import MemoryCreateRequest, MemoryRetrieveRequest, MemoryUpdateRequest
from app.services.memory import MemoryService, build_memory_service


class MemoryAgent(Agent):
    role = AgentRole.memory

    def __init__(self, memory_service: MemoryService | None = None, ai_provider: AIProvider | None = None, name: str | None = None) -> None:
        super().__init__(name=name)
        self.memory_service = memory_service or build_memory_service()
        self.ai_provider = ai_provider

    async def execute(self, agent_input: AgentInput) -> AgentOutput:
        context = self.build_context(agent_input)
        payload = agent_input.payload
        action = payload.get("action", "retrieve")

        if action == "write":
            memory_payload = MemoryCreateRequest.model_validate(payload["memory"])
            result = self.memory_service.create_memory(memory_payload)
            response = {"action": "write", "decision": result.decision, "record": result.record.model_dump() if result.record else None, "execution_id": str(context.execution_id)}
        elif action == "update":
            memory_id = UUID(str(payload["memory_id"]))
            update_payload = MemoryUpdateRequest.model_validate(payload["memory"])
            record = self.memory_service.update_memory(memory_id, update_payload)
            response = {"action": "update", "record": record.model_dump(), "execution_id": str(context.execution_id)}
        elif action == "extract":
            text = str(payload.get("text", "")) or str(payload.get("request", {}).get("message", ""))
            response = await self._extract(text=text, execution_id=str(context.execution_id))
        else:
            query = str(payload.get("query", "")) or str(payload.get("request", {}).get("message", ""))
            upstream_summary = str(payload.get("upstream", {}).get("planner", {}).get("summary", "no planner context"))
            response = await self._retrieve(query=query, upstream_summary=upstream_summary, execution_id=str(context.execution_id))

        return self.placeholder_output(agent_input, response)

    async def _retrieve(self, query: str, upstream_summary: str, execution_id: str) -> dict[str, object]:
        provider = self.ai_provider
        if provider is None:
            retrieve_payload = MemoryRetrieveRequest.model_validate({"query": query, "kinds": [], "limit": 5, "minimum_confidence": 0.0})
            result = self.memory_service.retrieve_memories(retrieve_payload)
            return {"action": "retrieve", "result": result.model_dump(), "summary": settings.ai_fallback_summary, "status": "fallback", "execution_id": execution_id}

        try:
            completion = await provider.complete(
                model=settings.ai_model,
                messages=[AIMessage(**message) for message in memory_messages(query, upstream_summary)],
                temperature=0.0,
            )
            parsed = self._parse_completion(completion.content)
            retrieve_payload = MemoryRetrieveRequest.model_validate(parsed)
            result = self.memory_service.retrieve_memories(retrieve_payload)
            response = {
                "action": "retrieve",
                "result": result.model_dump(),
                "summary": parsed.get("summary", settings.ai_fallback_summary),
                "status": parsed.get("status", "completed"),
                "model": completion.model,
                "latency_ms": completion.latency_ms,
                "execution_id": execution_id,
            }
            if completion.usage is not None:
                response["usage"] = {
                    "input_tokens": completion.usage.input_tokens,
                    "output_tokens": completion.usage.output_tokens,
                    "total_tokens": completion.usage.total_tokens,
                }
            return response
        except AIProviderError as exc:
            retrieve_payload = MemoryRetrieveRequest.model_validate({"query": query, "kinds": [], "limit": 5, "minimum_confidence": 0.0})
            result = self.memory_service.retrieve_memories(retrieve_payload)
            return {"action": "retrieve", "result": result.model_dump(), "summary": settings.ai_fallback_summary, "status": "fallback", "error": str(exc), "execution_id": execution_id}
        except Exception as exc:
            retrieve_payload = MemoryRetrieveRequest.model_validate({"query": query, "kinds": [], "limit": 5, "minimum_confidence": 0.0})
            result = self.memory_service.retrieve_memories(retrieve_payload)
            return {"action": "retrieve", "result": result.model_dump(), "summary": settings.ai_fallback_summary, "status": "fallback", "error": str(exc), "execution_id": execution_id}

    def _parse_completion(self, content: str) -> dict[str, object]:
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            return {"query": content.strip() or settings.ai_fallback_query, "kinds": [], "limit": 5, "minimum_confidence": 0.0, "summary": settings.ai_fallback_summary, "status": "fallback"}

        if isinstance(parsed, dict):
            parsed.setdefault("query", settings.ai_fallback_query)
            parsed.setdefault("kinds", [])
            parsed.setdefault("limit", 5)
            parsed.setdefault("minimum_confidence", 0.0)
            parsed.setdefault("summary", settings.ai_fallback_summary)
            parsed.setdefault("status", "completed")
            return parsed

        return {"query": settings.ai_fallback_query, "kinds": [], "limit": 5, "minimum_confidence": 0.0, "summary": settings.ai_fallback_summary, "status": "fallback"}

    async def _extract(self, text: str, execution_id: str) -> dict[str, object]:
        provider = self.ai_provider
        if provider is None:
            return {
                "action": "extract",
                "memories": [],
                "summary": settings.ai_fallback_summary,
                "status": "fallback",
                "execution_id": execution_id,
            }

        try:
            completion = await provider.complete(
                model=settings.ai_model,
                messages=[AIMessage(**msg) for msg in memory_extraction_messages(text)],
                temperature=0.0,
            )

            try:
                parsed = json.loads(completion.content)
            except json.JSONDecodeError:
                parsed = {"memories": [], "status": "fallback"}

            memories = parsed.get("memories", [])
            if not isinstance(memories, list):
                memories = []

            stored_memories = []
            for mem_data in memories:
                if not isinstance(mem_data, dict):
                    continue
                try:
                    create_req = MemoryCreateRequest.model_validate(mem_data)
                    res = self.memory_service.create_memory(create_req)
                    if res.record:
                        stored_memories.append(res.record.model_dump())
                except Exception:
                    continue

            response = {
                "action": "extract",
                "memories": stored_memories,
                "summary": f"Extracted {len(stored_memories)} memories",
                "status": parsed.get("status", "completed"),
                "model": completion.model,
                "latency_ms": completion.latency_ms,
                "execution_id": execution_id,
            }
            if completion.usage is not None:
                response["usage"] = {
                    "input_tokens": completion.usage.input_tokens,
                    "output_tokens": completion.usage.output_tokens,
                    "total_tokens": completion.usage.total_tokens,
                }
            return response
        except AIProviderError as exc:
            return {
                "action": "extract",
                "memories": [],
                "summary": settings.ai_fallback_summary,
                "status": "fallback",
                "error": str(exc),
                "execution_id": execution_id,
            }
        except Exception as exc:
            return {
                "action": "extract",
                "memories": [],
                "summary": settings.ai_fallback_summary,
                "status": "fallback",
                "error": str(exc),
                "execution_id": execution_id,
            }
