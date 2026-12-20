"""OpenAI-compatible NVIDIA NIM client with JSON parsing and deterministic fallback."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from typing import Any

from app.config import Settings, settings

logger = logging.getLogger("smart_factory.llm")


class LLMClient:
    BASE_URL = "https://integrate.api.nvidia.com/v1"

    def __init__(self, config: Settings = settings) -> None:
        self.config = config
        self._client: Any = None
        self._disabled_reason: str | None = None

    @property
    def mode(self) -> str:
        return "REAL NIM" if self.config.nim_enabled and self._disabled_reason is None else "MOCK"

    def startup_message(self) -> str:
        if self.config.nim_enabled:
            return f"REAL NIM enabled with model {self.config.llm_model}"
        if self.config.nvidia_api_key and self.config.mock_mode:
            return "MOCK mode enabled by MOCK_MODE"
        return "MOCK mode because NVIDIA_API_KEY is not configured"

    async def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        fallback: Callable[[], dict[str, Any]],
    ) -> dict[str, Any]:
        if not self.config.nim_enabled or self._disabled_reason:
            logger.info("LLM call mode=MOCK model=%s reason=%s", self.config.llm_model,
                        self._disabled_reason or "NIM credentials unavailable or MOCK_MODE enabled")
            return fallback()
        for attempt in range(self.config.llm_retries + 1):
            try:
                client = self._get_client()
                response = await client.chat.completions.create(
                    model=self.config.llm_model,
                    messages=[{"role": "system", "content": system_prompt},
                              {"role": "user", "content": user_prompt}],
                    response_format={"type": "json_object"},
                    temperature=0.2,
                    max_tokens=600,
                )
                content = response.choices[0].message.content or "{}"
                result = json.loads(content)
                if not isinstance(result, dict):
                    raise ValueError("NIM response must be a JSON object")
                logger.info("LLM call mode=REAL NIM model=%s attempt=%d", self.config.llm_model, attempt + 1)
                return result
            except Exception as exc:
                logger.warning("NIM call failed attempt=%d/%d error=%s", attempt + 1,
                               self.config.llm_retries + 1, exc)
                if attempt >= self.config.llm_retries:
                    self._disabled_reason = str(exc)
                    logger.warning("LLM call mode=MOCK fallback=deterministic")
                    return fallback()
                await asyncio.sleep(0.15 * (attempt + 1))
        return fallback()

    def _get_client(self) -> Any:
        if self._client is None:
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(api_key=self.config.nvidia_api_key,
                                       base_url=self.BASE_URL, timeout=20.0)
        return self._client


llm_client = LLMClient()
