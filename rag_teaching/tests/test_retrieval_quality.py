from src.schemas.documents import RetrievedChunk
from src.services.evaluation.retrieval_quality import evaluate_retrieval


def test_evaluate_retrieval_reports_hit_and_mrr():
    def retriever(question, k, sources):
        if question == "命中问题":
            return [
                RetrievedChunk(content="无关片段", source="a.pdf", score=0.7),
                RetrievedChunk(content="正确答案 关键词", source="b.pdf", score=0.6),
            ]
        return [RetrievedChunk(content="无关片段", source="a.pdf", score=0.2)]

    report = evaluate_retrieval(
        eval_set=[
            {"question": "命中问题", "keywords": ["关键词"]},
            {"question": "未命中问题", "keywords": ["不存在"]},
        ],
        retriever=retriever,
        k=3,
        threshold=0.4,
    )

    assert report["total"] == 2
    assert report["hit@1"] == 0.0
    assert report["hit@3"] == 0.5
    assert report["mrr"] == 0.25
    assert report["grounded_rate"] == 0.5
    assert report["items"][0]["hit_rank"] == 2
