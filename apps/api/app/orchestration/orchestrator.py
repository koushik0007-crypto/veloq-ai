from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from time import perf_counter
from uuid import UUID, uuid4

from app.agents import ActionAgent, MemoryAgent, PlannerAgent, build_ai_provider
from app.agents.base import Agent
from app.ai.provider import AIProvider
from app.core.config import settings
from app.schemas.agent import AgentHandoff, AgentIdentity, AgentInput
from app.schemas.orchestration import OrchestrationEvent, OrchestrationRequest, OrchestrationResult, OrchestrationStep
from app.orchestration.events import EventEmitter, InMemoryEventEmitter, build_event
from app.orchestration.logging import ExecutionLogger, ExecutionRecord, get_execution_logger, utc_now
from app.services.memory import MemoryService, build_memory_service


@dataclass(slots=True)
class OrchestrationPipeline:
    memory: MemoryAgent = field(default_factory=MemoryAgent)
    planner: PlannerAgent = field(default_factory=PlannerAgent)
    action: ActionAgent = field(default_factory=ActionAgent)


class Orchestrator:
    def __init__(self, pipeline: OrchestrationPipeline | None = None, emitter: EventEmitter | None = None, logger: ExecutionLogger | None = None) -> None:
        self.pipeline = pipeline or OrchestrationPipeline()
        self.emitter = emitter or InMemoryEventEmitter()
        self.logger = logger or get_execution_logger()
        self.last_events: list[OrchestrationEvent] = []

    async def run(self, request: OrchestrationRequest) -> OrchestrationResult:
        execution_id = uuid4()
        started_at = perf_counter()
        if hasattr(self.emitter, "events"):
            self.emitter.events = []
        self.emitter.emit(build_event(execution_id, "orchestration_started", "started", "Orchestration started", {"request_id": str(request.request_id), "message": request.input.get("message", "")}, agent_name="orchestrator"))

        memory_output = await self._run_agent("memory", self.pipeline.memory, execution_id, request)
        planner_output = await self._run_agent("planner", self.pipeline.planner, execution_id, request, upstream={"memory": memory_output.payload})
        action_output = await self._run_agent("action", self.pipeline.action, execution_id, request, upstream={"memory": memory_output.payload, "planner": planner_output.payload})

        steps = [
            OrchestrationStep(name="memory", output=memory_output, handoff=self._handoff(memory_output.agent, planner_output.agent, execution_id, request.request_id, "memory to planner")),
            OrchestrationStep(name="planner", output=planner_output, handoff=self._handoff(planner_output.agent, action_output.agent, execution_id, request.request_id, "planner to action")),
            OrchestrationStep(name="action", output=action_output),
        ]

        duration_ms = int((perf_counter() - started_at) * 1000)
        final_summary = {
            "message": request.input.get("message", ""),
            "memory": memory_output.payload,
            "planner": planner_output.payload,
            "action": action_output.payload,
        }
        self.emitter.emit(build_event(execution_id, "orchestration_completed", "completed", "Orchestration completed", {"request_id": str(request.request_id), "status": "completed"}, agent_name="orchestrator", duration_ms=duration_ms))
        events = self._event_snapshot()
        result = OrchestrationResult(
            execution_id=execution_id,
            request_id=request.request_id,
            status="completed",
            steps=steps,
            summary=final_summary,
            events=events,
        )
        self.emitter.emit(build_event(execution_id, "response_ready", "response", "Response ready", {"request_id": str(request.request_id), "timeline_length": len(events) + 1}, agent_name="orchestrator"))
        result.events = self._event_snapshot()
        self.last_events = list(result.events)
        return result

    async def _run_agent(self, step_name: str, agent: Agent, execution_id: UUID, request: OrchestrationRequest, upstream: dict[str, object] | None = None):
        agent_input = AgentInput(
            execution_id=execution_id,
            request_id=request.request_id,
            agent=agent.identity,
            payload={"request": request.input, "upstream": upstream or {}},
        )
        self.emitter.emit(build_event(execution_id, f"{step_name}_started", "started", f"{step_name.title()} started", {"step": step_name}, agent_name=agent.identity.name))
        started_clock = datetime.now(UTC).isoformat()
        started_at = perf_counter()
        self.emitter.emit(build_event(execution_id, f"{step_name}_thinking", "thinking", f"{step_name.title()} thinking", {"step": step_name}, agent_name=agent.identity.name))
        output = await agent.execute(agent_input)
        duration_ms = int((perf_counter() - started_at) * 1000)
        finished_at = datetime.now(UTC).isoformat()
        summary = {"keys": sorted(output.payload.keys())}
        if "latency_ms" in output.payload:
            summary["ai_latency_ms"] = output.payload["latency_ms"]
        if "usage" in output.payload:
            summary["ai_usage"] = output.payload["usage"]
        if "error" in output.payload:
            summary["error"] = output.payload["error"]
        self.logger.log(
            ExecutionRecord(
                execution_id=execution_id,
                request_id=request.request_id,
                agent_name=agent.identity.name,
                step_name=step_name,
                status=output.status,
                started_at=started_clock,
                finished_at=finished_at,
                payload_summary=summary,
            )
        )
        self.emitter.emit(build_event(execution_id, f"{step_name}_completed", "completed", f"{step_name.title()} completed", {"step": step_name, "status": output.status}, agent_name=agent.identity.name, duration_ms=duration_ms))
        return output

    def _handoff(self, from_agent: AgentIdentity, to_agent: AgentIdentity, execution_id: UUID, request_id: UUID, summary: str) -> AgentHandoff:
        handoff = AgentHandoff(
            from_agent=from_agent,
            to_agent=to_agent,
            execution_id=execution_id,
            request_id=request_id,
            summary=summary,
            payload={"from": from_agent.name, "to": to_agent.name},
        )
        self.emitter.emit(build_event(execution_id, "handoff_created", "transition", "Handoff created", handoff.payload, agent_name=to_agent.name))
        return handoff

    def _event_snapshot(self) -> list[OrchestrationEvent]:
        events = getattr(self.emitter, "events", [])
        return list(events)


def build_orchestrator(memory_service: MemoryService | None = None, ai_provider: AIProvider | None = None) -> Orchestrator:
    provider = ai_provider or build_ai_provider()
    pipeline = OrchestrationPipeline(
        memory=MemoryAgent(memory_service=memory_service or build_memory_service(), ai_provider=provider),
        planner=PlannerAgent(ai_provider=provider),
        action=ActionAgent(),
    )
    return Orchestrator(pipeline=pipeline)
