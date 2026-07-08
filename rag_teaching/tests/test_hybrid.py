try:
    from langchain_core.documents import Document
except ImportError:
    class Document:
        def __init__(self, page_content, metadata):
            self.page_content = page_content
            self.metadata = metadata

from src.schemas.documents import RetrievedChunk
from src.services.retrieval.hybrid import HybridRetriever


def test_hybrid_merges_vector_and_keyword_results_by_source_and_content():
    doc = Document(page_content="摩擦起电的本质是电子转移。", metadata={"source": "physics.pdf", "page": 1})
    vector_results = [(doc, 0.7)]
    bm25_results = [
        RetrievedChunk(
            content=doc.page_content,
            source="physics.pdf",
            page=1,
            score=3.0,
            retrieval_mode="bm25",
        )
    ]

    retriever = HybridRetriever(vector_search=lambda question, k, sources: vector_results)

    results = retriever.merge("摩擦起电", vector_results, bm25_results, k=3)

    assert len(results) == 1
    assert results[0].source == "physics.pdf"
    assert results[0].retrieval_mode == "hybrid"
    assert 0 < results[0].score <= 1


def test_hybrid_retrieve_uses_source_filter():
    seen = {}

    def vector_search(question, k, sources):
        seen["sources"] = sources
        return []

    retriever = HybridRetriever(vector_search=vector_search, bm25_factory=lambda: None)
    results = retriever.retrieve("问题", k=5, sources=["a.pdf"])

    assert seen["sources"] == ["a.pdf"]
    assert results == []


def test_hybrid_retrieve_expands_chinese_academic_query():
    seen = {}

    def vector_search(question, k, sources):
        seen["question"] = question
        return []

    retriever = HybridRetriever(vector_search=vector_search, bm25_factory=lambda: None)
    retriever.retrieve("\u8fd9\u4efd\u82f1\u6587\u8bb2\u4e49\u91cc\u68af\u5ea6\u4e0b\u964d\u7684\u6838\u5fc3\u6b65\u9aa4\u662f\u4ec0\u4e48\uff1f", k=3)

    assert "lecture note" in seen["question"]
    assert "gradient descent" in seen["question"]


def test_hybrid_retrieve_expands_chinese_engineering_lab_query():
    seen = {}

    def vector_search(question, k, sources):
        seen["question"] = question
        return []

    retriever = HybridRetriever(vector_search=vector_search, bm25_factory=lambda: None)
    retriever.retrieve("\u55b7\u5634\u7279\u6027\u6d4b\u8bd5\u6307\u5bfc\u4e66\u91cc\u7684\u5b9e\u9a8c\u76ee\u7684\u548c\u6d4b\u91cf\u53c2\u6570\u662f\u4ec0\u4e48\uff1f", k=3)

    assert "nozzle" in seen["question"]
    assert "handbook" in seen["question"]
    assert "measured parameters" in seen["question"]
