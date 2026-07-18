from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from app.schemas.memory import (
    MemoryCreateRequest,
    MemoryListResult,
    MemoryRecord,
    MemoryRetrieveRequest,
    MemoryRetrieveResult,
    MemoryUpdateRequest,
    MemoryWriteResult,
)
from app.services.memory import MemoryService

router = APIRouter(prefix="/memory", tags=["memory"])


def get_memory_service(request: Request) -> MemoryService:
    service = getattr(request.app.state, "memory_service", None)
    if service is None:
        raise HTTPException(status_code=500, detail="memory service unavailable")
    return service


@router.post("/records", response_model=MemoryWriteResult)
def create_memory(payload: MemoryCreateRequest, request: Request) -> MemoryWriteResult:
    return get_memory_service(request).create_memory(payload)


@router.get("/records", response_model=MemoryListResult)
def list_memories(request: Request) -> MemoryListResult:
    return get_memory_service(request).list_memories()


@router.get("/records/{memory_id}", response_model=MemoryRecord)
def get_memory(memory_id: UUID, request: Request) -> MemoryRecord:
    try:
        return get_memory_service(request).get_memory(memory_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="memory not found") from exc


@router.patch("/records/{memory_id}", response_model=MemoryRecord)
def update_memory(memory_id: UUID, payload: MemoryUpdateRequest, request: Request) -> MemoryRecord:
    try:
        return get_memory_service(request).update_memory(memory_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="memory not found") from exc


@router.delete("/records/{memory_id}")
def delete_memory(memory_id: UUID, request: Request) -> dict[str, str]:
    try:
        get_memory_service(request).delete_memory(memory_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="memory not found") from exc
    return {"status": "deleted"}


@router.post("/retrieve", response_model=MemoryRetrieveResult)
def retrieve_memories(payload: MemoryRetrieveRequest, request: Request) -> MemoryRetrieveResult:
    return get_memory_service(request).retrieve_memories(payload)
