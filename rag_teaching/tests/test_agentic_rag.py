from src.schemas.documents import RetrievedChunk
from src.services.agents.agentic_rag import AgenticRAGService


def test_agentic_rag_blocks_low_relevance_without_llm():
    service = AgenticRAGService(
        retriever=lambda question, k, sources: [
            RetrievedChunk(content="无关内容", source="a.pdf", score=0.1)
        ],
        generator=lambda question, chunks: "不应该调用",
        threshold=0.4,
    )

    result = service.answer("摩擦起电是什么？")

    assert result["grounded"] is False
    assert result["sources"] == []
    assert "最高相关度" in result["answer"]
    assert any("相关性门控" in step for step in result["reasoning_steps"])


def test_agentic_rag_generates_with_citations_when_grounded():
    service = AgenticRAGService(
        retriever=lambda question, k, sources: [
            RetrievedChunk(content="摩擦起电的本质是电子转移。", source="physics.pdf", page=1, score=0.8)
        ],
        generator=lambda question, chunks: "摩擦起电的本质是电子转移。",
        threshold=0.4,
    )

    result = service.answer("摩擦起电是什么？", sources=["physics.pdf"])

    assert result["grounded"] is True
    assert result["scope"] == ["physics.pdf"]
    assert result["sources"][0]["source"] == "physics.pdf"
    assert result["retrieval_mode"] == "hybrid"
