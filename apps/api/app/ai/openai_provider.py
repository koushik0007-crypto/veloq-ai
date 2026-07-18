from __future__ import annotations

from collections.abc import Sequence
from time import perf_counter

from openai import AsyncOpenAI

from app.ai.provider import AIProvider
from app.ai.types import AICompletion, AIMessage, AIProviderError, AIUsage


class OpenAIProvider(AIProvider):
    def __init__(self, api_key: str) -> None:
        if not api_key.strip():
            raise AIProviderError("OpenAI API key is missing")
        self._client = AsyncOpenAI(api_key=api_key)

    async def complete(self, *, model: str, messages: Sequence[AIMessage], temperature: float = 0.0) -> AICompletion:
        started_at = perf_counter()
        try:
            response = await self._client.responses.create(
                model=model,
                input=[{"role": message.role, "content": message.content} for message in messages],
                temperature=temperature,
            )
        except Exception as exc:  # pragma: no cover - surfaced via fallback logging
            raise AIProviderError(str(exc)) from exc

        content = getattr(response, "output_text", "") or ""
        usage = getattr(response, "usage", None)
        return AICompletion(
            model=model,
            content=content.strip(),
            latency_ms=int((perf_counter() - started_at) * 1000),
            usage=AIUsage(
                input_tokens=getattr(usage, "input_tokens", None),
                output_tokens=getattr(usage, "output_tokens", None),
                total_tokens=getattr(usage, "total_tokens", None),
            ) if usage is not None else None,
            raw=response,
        )
