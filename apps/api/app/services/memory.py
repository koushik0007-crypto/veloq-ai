from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import UTC, datetime
from math import sqrt
from typing import Any
from uuid import UUID, uuid4

from app.schemas.memory import (
    MemoryCreateRequest,
    MemoryImportance,
    MemoryKind,
    MemoryListResult,
    MemoryRecord,
    MemoryRetrieveMatch,
    MemoryRetrieveRequest,
    MemoryRetrieveResult,
    MemoryUpdateRequest,
    MemoryWritePolicy,
    MemoryWriteResult,
)


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed_text(self, text: str) -> list[float]:
        raise NotImplementedError


class NoopEmbeddingProvider(EmbeddingProvider):
    def embed_text(self, text: str) -> list[float]:
        return []


class MemoryRepository(ABC):
    @abstractmethod
    def list(self) -> list[MemoryRecord]:
        raise NotImplementedError

    @abstractmethod
    def get(self, memory_id: UUID) -> MemoryRecord | None:
        raise NotImplementedError

    @abstractmethod
    def save(self, record: MemoryRecord) -> MemoryRecord:
        raise NotImplementedError

    @abstractmethod
    def delete(self, memory_id: UUID) -> MemoryRecord | None:
        raise NotImplementedError


class InMemoryMemoryRepository(MemoryRepository):
    def __init__(self) -> None:
        self._records: dict[UUID, MemoryRecord] = {}

    def list(self) -> list[MemoryRecord]:
        return sorted(self._records.values(), key=lambda record: record.updated_at, reverse=True)

    def get(self, memory_id: UUID) -> MemoryRecord | None:
        return self._records.get(memory_id)

    def save(self, record: MemoryRecord) -> MemoryRecord:
        self._records[record.id] = record
        return record

    def delete(self, memory_id: UUID) -> MemoryRecord | None:
        return self._records.pop(memory_id, None)


@dataclass(slots=True)
class MemoryService:
    repository: MemoryRepository
    embedding_provider: EmbeddingProvider

    def create_memory(self, payload: MemoryCreateRequest) -> MemoryWriteResult:
        existing = self._find_duplicate(payload.kind, payload.title, payload.content, payload.external_key)
        if payload.policy is MemoryWritePolicy.ignore and existing is not None:
            return MemoryWriteResult(policy_applied=MemoryWritePolicy.ignore, record=existing, decision="duplicate ignored")

        if payload.policy is MemoryWritePolicy.update and existing is not None:
            updated = self._apply_update(existing, payload.model_dump(exclude={"policy"}))
            return MemoryWriteResult(policy_applied=MemoryWritePolicy.update, record=updated, decision="existing memory updated")

        record = MemoryRecord(**payload.model_dump(exclude={"policy", "embedding", "confidence"}, exclude_none=True), embedding=payload.embedding, confidence=self._normalize_confidence(payload.confidence))
        self.repository.save(record)
        return MemoryWriteResult(policy_applied=MemoryWritePolicy.store, record=record, decision="memory stored")

    def get_memory(self, memory_id: UUID) -> MemoryRecord:
        record = self.repository.get(memory_id)
        if record is None:
            raise KeyError(str(memory_id))
        return record

    def list_memories(self, kinds: list[MemoryKind] | None = None) -> MemoryListResult:
        records = self.repository.list()
        if kinds:
            records = [record for record in records if record.kind in kinds]
        return MemoryListResult(items=records)

    def update_memory(self, memory_id: UUID, payload: MemoryUpdateRequest) -> MemoryRecord:
        existing = self.get_memory(memory_id)
        updated = self._apply_update(existing, payload.model_dump(exclude_unset=True))
        return self.repository.save(updated)

    def delete_memory(self, memory_id: UUID) -> MemoryRecord:
        removed = self.repository.delete(memory_id)
        if removed is None:
            raise KeyError(str(memory_id))
        return removed

    def retrieve_memories(self, payload: MemoryRetrieveRequest) -> MemoryRetrieveResult:
        query_tokens = self._tokenize(payload.query)
        query_embedding = self._safe_embed(payload.query)
        matches: list[MemoryRetrieveMatch] = []

        for record in self.repository.list():
            if payload.kinds and record.kind not in payload.kinds:
                continue
            if record.confidence < payload.minimum_confidence:
                continue

            score, reason = self._score_record(record, query_tokens, query_embedding)
            if score <= 0:
                continue
            matches.append(MemoryRetrieveMatch(record=record, score=score, reason=reason))

        matches.sort(key=lambda match: (match.score, match.record.updated_at), reverse=True)
        return MemoryRetrieveResult(query=payload.query, matches=matches[: payload.limit])

    def confidence_score(self, record: MemoryRecord, query: str | None = None) -> float:
        query_tokens = self._tokenize(query or record.content)
        query_embedding = self._safe_embed(query or record.content)
        score, _ = self._score_record(record, query_tokens, query_embedding)
        return round(min(1.0, max(record.confidence, score)), 4)

    def _apply_update(self, existing: MemoryRecord, update: dict[str, Any]) -> MemoryRecord:
        updates = {key: value for key, value in update.items() if value is not None and key not in {"embedding"}}
        embedding = update.get("embedding", existing.embedding)
        confidence = update.get("confidence", existing.confidence)
        now = datetime.now(UTC)
        record = existing.model_copy(update={**updates, "embedding": embedding, "confidence": self._normalize_confidence(confidence), "updated_at": now, "revision": existing.revision + 1})
        return record

    def _find_duplicate(self, kind: MemoryKind, title: str, content: str, external_key: str | None) -> MemoryRecord | None:
        normalized_title = self._normalize_text(title)
        normalized_content = self._normalize_text(content)
        for record in self.repository.list():
            if external_key and record.external_key == external_key:
                return record
            if record.kind == kind and self._normalize_text(record.title) == normalized_title:
                return record
            if record.kind == kind and self._normalize_text(record.content) == normalized_content:
                return record
        return None

    def _score_record(self, record: MemoryRecord, query_tokens: set[str], query_embedding: list[float]) -> tuple[float, str]:
        content_tokens = self._tokenize(record.title + " " + record.content + " " + " ".join(record.tags))
        token_overlap = len(query_tokens & content_tokens) / max(1, len(query_tokens | content_tokens))
        embedding_score = self._cosine_similarity(query_embedding, record.embedding or [])
        if embedding_score is None:
            embedding_score = 0.0
        importance_weight = {
            MemoryImportance.low: 0.85,
            MemoryImportance.medium: 1.0,
            MemoryImportance.high: 1.1,
            MemoryImportance.critical: 1.2,
        }[record.importance]
        confidence_weight = 0.5 + (record.confidence * 0.5)
        score = min(1.0, round(((token_overlap * 0.6) + (embedding_score * 0.4)) * importance_weight * confidence_weight, 4))
        if score <= 0:
            return 0.0, "no relevance"
        if embedding_score > token_overlap:
            reason = "embedding similarity"
        elif token_overlap > 0:
            reason = "token overlap"
        else:
            reason = "confidence and importance"
        return score, reason

    def _safe_embed(self, text: str) -> list[float]:
        try:
            return self.embedding_provider.embed_text(text)
        except Exception:
            return []

    def _normalize_confidence(self, value: float | None) -> float:
        if value is None:
            return 0.5
        return min(1.0, max(0.0, value))

    def _normalize_text(self, value: str) -> str:
        return " ".join(value.lower().split())

    def _tokenize(self, value: str) -> set[str]:
        return {token for token in self._normalize_text(value).replace("/", " ").replace("_", " ").split() if token}

    def _cosine_similarity(self, left: list[float], right: list[float]) -> float | None:
        if not left or not right or len(left) != len(right):
            return None
        left_norm = sqrt(sum(value * value for value in left))
        right_norm = sqrt(sum(value * value for value in right))
        if left_norm == 0 or right_norm == 0:
            return None
        return sum(l * r for l, r in zip(left, right)) / (left_norm * right_norm)


def build_memory_service() -> MemoryService:
    return MemoryService(repository=InMemoryMemoryRepository(), embedding_provider=NoopEmbeddingProvider())
