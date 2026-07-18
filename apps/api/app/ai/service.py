from __future__ import annotations

from app.ai.openai_provider import OpenAIProvider
from app.ai.provider import AIProvider, NullAIProvider
from app.core.config import Settings, settings


def build_ai_provider(app_settings: Settings | None = None) -> AIProvider:
    config = app_settings or settings
    if config.ai_provider == "openai" and config.openai_api_key.strip():
        return OpenAIProvider(config.openai_api_key)
    return NullAIProvider()
