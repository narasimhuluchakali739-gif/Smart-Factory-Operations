"""NVIDIA embedding API adapter with a local TF-IDF vector fallback."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from app.config import Settings, settings

logger = logging.getLogger("smart_factory.rag")


class Embedder:
    BASE_URL = "https://integrate.api.nvidia.com/v1"

    def __init__(self, config: Settings = settings) -> None:
        self.config = config
        self._client: Any = None
        self._vectorizer: TfidfVectorizer | None = None
        self._matrix: np.ndarray | None = None
        self._texts: list[str] = []
        self._force_local = False
        self.mode = "NVIDIA embeddings" if config.nim_enabled else "local TF-IDF"

    async def fit(self, texts: list[str]) -> np.ndarray:
        self._texts = texts
        if self.config.nim_enabled and not self._force_local:
            try:
                vectors = await self._nim_embeddings(texts, input_type="passage")
                self.mode = "NVIDIA embeddings"
                return vectors
            except Exception as exc:
                logger.warning("Embedding API failed, using local TF-IDF: %s", exc)
        self.mode = "local TF-IDF"
        return self._fit_local(texts)

    async def embed_query(self, text: str) -> np.ndarray:
        if self.mode == "NVIDIA embeddings" and self.config.nim_enabled:
            try:
                return (await self._nim_embeddings([text], input_type="query"))[0]
            except Exception as exc:
                logger.warning("Query embedding API failed, switching to local TF-IDF: %s", exc)
                self.mode = "local TF-IDF"
                self._force_local = True
                self._fit_local(self._texts)
        if self._vectorizer is None:
            raise RuntimeError("Embedder must be fitted before query")
        return self._vectorizer.transform([text]).toarray()[0].astype(np.float32)

    def _fit_local(self, texts: list[str]) -> np.ndarray:
        self._vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self._matrix = self._vectorizer.fit_transform(texts).toarray().astype(np.float32)
        return self._matrix

    async def _nim_embeddings(self, texts: list[str], input_type: str) -> np.ndarray:
        if self._client is None:
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(api_key=self.config.nvidia_api_key, base_url=self.BASE_URL, timeout=20.0)
        request = {"model": self.config.embed_model, "input": texts}
        if "nemotron-3.5-embed-1b" in self.config.embed_model:
            request["input_type"] = input_type
        response = await self._client.embeddings.create(**request)
        ordered = sorted(response.data, key=lambda item: item.index)
        return np.asarray([item.embedding for item in ordered], dtype=np.float32)
