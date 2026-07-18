from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class AIMessage:
    role: str
    content: str


@dataclass(slots=True)
class AIUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(slots=True)
class AICompletion:
    model: str
    content: str
    latency_ms: int
    usage: AIUsage | None = None
    raw: Any | None = None


class AIProviderError(RuntimeError):
    pass
