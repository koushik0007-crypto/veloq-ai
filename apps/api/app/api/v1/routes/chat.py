from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.orchestration import OrchestrationRequest
from app.orchestration import Orchestrator

router = APIRouter(prefix="/chat", tags=["chat"])


def get_orchestrator(request: Request) -> Orchestrator:
    orchestrator = getattr(request.app.state, "orchestrator", None)
    if orchestrator is None:
        raise HTTPException(status_code=500, detail="orchestrator unavailable")
    return orchestrator


@router.post("", response_model=ChatResponse)
async def chat(payload: ChatRequest, request: Request) -> ChatResponse:
    orchestrator = get_orchestrator(request)
    orchestration_request = OrchestrationRequest(request_id=payload.request_id, input={"message": payload.message, "conversation_id": str(payload.conversation_id) if payload.conversation_id else None, "metadata": payload.metadata})
    result = await orchestrator.run(orchestration_request)
    answer = f"{result.summary.get('action', {}).get('summary', 'deterministic placeholder response')}"
    return ChatResponse(request_id=payload.request_id, execution_id=result.execution_id, answer=answer, timeline=result.events, orchestration=result)
