from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class MemoryKind(str, Enum):
    user_profile = "user_profile"
    person = "person"
    project = "project"
    preference = "preference"
    task = "task"
    long_term = "long_term"


class MemoryWritePolicy(str, Enum):
    store = "store"
    update = "update"
    ignore = "ignore"


class MemoryImportance(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class MemoryBase(BaseModel):
    kind: MemoryKind
    title: str
    content: str
    source: str | None = None
    reference_id: str | None = None
    tags: list[str] = Field(default_factory=list)
    importance: MemoryImportance = MemoryImportance.medium
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    metadata: dict[str, Any] = Field(default_factory=dict)
    external_key: str | None = None


class MemoryCreateRequest(MemoryBase):
    policy: MemoryWritePolicy = MemoryWritePolicy.store
    embedding: list[float] | None = None


class MemoryUpdateRequest(BaseModel):
    title: str | None = None
    content: str | None = None
    source: str | None = None
    reference_id: str | None = None
    tags: list[str] | None = None
    importance: MemoryImportance | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    metadata: dict[str, Any] | None = None
    external_key: str | None = None
    embedding: list[float] | None = None
    policy: MemoryWritePolicy = MemoryWritePolicy.update


class MemoryRecord(MemoryBase):
    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    embedding: list[float] | None = None
    revision: int = 1


class MemoryWriteResult(BaseModel):
    policy_applied: MemoryWritePolicy
    record: MemoryRecord | None = None
    decision: str


class MemoryRetrieveRequest(BaseModel):
    query: str
    kinds: list[MemoryKind] = Field(default_factory=list)
    limit: int = Field(default=5, ge=1, le=100)
    minimum_confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class MemoryRetrieveMatch(BaseModel):
    record: MemoryRecord
    score: float
    reason: str


class MemoryRetrieveResult(BaseModel):
    query: str
    matches: list[MemoryRetrieveMatch] = Field(default_factory=list)


class MemoryListResult(BaseModel):
    items: list[MemoryRecord] = Field(default_factory=list)


class MemoryResponse(BaseModel):
    record: MemoryRecord


class MemoryDecision(BaseModel):
    importance: int = Field(..., ge=0, le=100)
    category: str
    keywords: list[str] = Field(default_factory=list)
    decision: str  # "store" or "ignore"
    explanation: str

