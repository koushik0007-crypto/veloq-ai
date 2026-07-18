from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from time import perf_counter
from typing import Any

from app.ai.types import AICompletion, AIMessage, AIProviderError, AIUsage


class AIProvider(ABC):
    @abstractmethod
    async def complete(self, *, model: str, messages: Sequence[AIMessage], temperature: float = 0.0) -> AICompletion:
        raise NotImplementedError


@dataclass(slots=True)
class NullAIProvider(AIProvider):
    reason: str = "AI provider unavailable"

    async def complete(self, *, model: str, messages: Sequence[AIMessage], temperature: float = 0.0) -> AICompletion:
        raise AIProviderError(self.reason)


def completion_usage(raw_usage: Any | None) -> AIUsage | None:
    if raw_usage is None:
        return None

    input_tokens = getattr(raw_usage, "input_tokens", None)
    output_tokens = getattr(raw_usage, "output_tokens", None)
    total_tokens = getattr(raw_usage, "total_tokens", None)
    if input_tokens is None and output_tokens is None and total_tokens is None:
        return None

    return AIUsage(input_tokens=input_tokens, output_tokens=output_tokens, total_tokens=total_tokens)


def measure_latency_ms(started_at: float) -> int:
    return int((perf_counter() - started_at) * 1000)
