try:
    from langchain_core.documents import Document
except ImportError:
    class Document:
        def __init__(self, page_content, metadata):
            self.page_content = page_content
            self.metadata = metadata

from src.services.retrieval.bm25 import BM25Retriever


def test_bm25_prefers_exact_education_terms():
    docs = [
        Document(page_content="摩擦起电的本质是电子转移。", metadata={"source": "a.pdf", "page": 1}),
        Document(page_content="细胞分裂包括有丝分裂。", metadata={"source": "b.pdf", "page": 2}),
    ]
    retriever = BM25Retriever.from_documents(docs)

    results = retriever.search("摩擦起电", k=2)

    assert results[0].source == "a.pdf"
    assert results[0].score > 0
    assert results[0].retrieval_mode == "bm25"
