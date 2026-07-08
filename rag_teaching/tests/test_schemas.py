from src.schemas.documents import RetrievedChunk
from src.schemas.api import AskRequest, AskResponse


def test_retrieved_chunk_defaults_are_api_friendly():
    chunk = RetrievedChunk(content="摩擦起电", source="physics.pdf", score=0.8)

    assert chunk.page is None
    assert chunk.retrieval_mode == "hybrid"
    assert chunk.to_source_dict() == {
        "source": "physics.pdf",
        "page": None,
        "score": 0.8,
        "retrieval_mode": "hybrid",
    }


def test_ask_models_accept_minimal_payload():
    request = AskRequest(question="摩擦起电是什么？")
    response = AskResponse(
        answer="资料中没有找到相关内容",
        grounded=False,
        scope=None,
        sources=[],
        retrieval_mode="hybrid",
        reasoning_steps=["没有检索到高相关片段"],
    )

    assert request.sources is None
    assert response.grounded is False
