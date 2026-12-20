import asyncio

from app.config import Settings
from app.llm.client import LLMClient
from app.rag.embedder import Embedder
from app.rag.retriever import KnowledgeRetriever


def test_rag_retrieves_relevant_maintenance_document_with_tfidf():
    async def scenario():
        retriever = KnowledgeRetriever(knowledge_dir="knowledge_base", top_k=2,
                                       embedder=Embedder(Settings(_env_file=None, nvidia_api_key=None)))
        results = await retriever.retrieve("bearing vibration lubrication wear")
        assert retriever.embedder.mode == "local TF-IDF"
        assert results
        assert results[0]["source"] == "bearing_wear.md"

    asyncio.run(scenario())


def test_llm_client_uses_deterministic_fallback_without_api_key():
    async def scenario():
        client = LLMClient(Settings(_env_file=None, nvidia_api_key=None))
        result = await client.complete_json("system", "question", lambda: {"action": "safe fallback"})
        assert result == {"action": "safe fallback"}
        assert client.mode == "MOCK"
        assert "NVIDIA_API_KEY" in client.startup_message()

    asyncio.run(scenario())
