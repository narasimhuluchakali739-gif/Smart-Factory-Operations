"""Markdown loader, chunker, and cosine-similarity knowledge retriever."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

import numpy as np

from app.config import settings
from app.rag.embedder import Embedder

logger = logging.getLogger("smart_factory.rag")


class KnowledgeRetriever:
    def __init__(self, knowledge_dir: str | Path = "knowledge_base", top_k: int | None = None,
                 embedder: Embedder | None = None) -> None:
        self.knowledge_dir = Path(knowledge_dir)
        self.top_k = top_k or settings.rag_top_k
        self.embedder = embedder or Embedder()
        self.chunks: list[dict[str, str]] = []
        self.vectors: np.ndarray | None = None

    def load_documents(self) -> list[dict[str, str]]:
        self.chunks = []
        for path in sorted(self.knowledge_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            parts = [part.strip() for part in re.split(r"\n(?=##? )", text) if part.strip()]
            for index, part in enumerate(parts):
                self.chunks.append({"source": path.name, "chunk": str(index + 1), "text": part})
        return self.chunks

    async def initialize(self) -> None:
        if not self.chunks:
            self.load_documents()
        if not self.chunks:
            raise FileNotFoundError(f"No Markdown maintenance documents found in {self.knowledge_dir}")
        self.vectors = await self.embedder.fit([item["text"] for item in self.chunks])
        logger.info("RAG ready chunks=%d mode=%s", len(self.chunks), self.embedder.mode)

    async def retrieve(self, query: str, top_k: int | None = None) -> list[dict[str, Any]]:
        if self.vectors is None:
            await self.initialize()
        assert self.vectors is not None
        mode_before_query = self.embedder.mode
        query_vector = await self.embedder.embed_query(query)
        if mode_before_query != self.embedder.mode:
            self.vectors = await self.embedder.fit([item["text"] for item in self.chunks])
            query_vector = await self.embedder.embed_query(query)
        assert self.vectors is not None
        matrix_norms = np.linalg.norm(self.vectors, axis=1)
        query_norm = np.linalg.norm(query_vector)
        denom = np.maximum(matrix_norms * query_norm, 1e-12)
        scores = self.vectors @ query_vector / denom
        count = top_k or self.top_k
        order = np.argsort(scores)[::-1][:count]
        return [{**self.chunks[int(index)], "score": float(scores[index])} for index in order]
