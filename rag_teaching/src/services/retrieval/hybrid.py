from __future__ import annotations

from collections.abc import Callable
from typing import Any

import config
from src.schemas.documents import RetrievedChunk
from src.services.retrieval.bm25 import BM25Retriever
from src.services.retrieval.query_expansion import expand_query
from src.services.retrieval.rerank import KeywordReranker

VectorSearch = Callable[[str, int, list[str] | None], list[tuple[Any, float]]]
BM25Factory = Callable[[], BM25Retriever | None]

_bm25_cache: BM25Retriever | None = None
_bm25_cache_count: int | None = None


class HybridRetriever:
    """Fuse Chroma semantic retrieval and local BM25 keyword retrieval."""

    def __init__(
        self,
        vector_search: VectorSearch | None = None,
        bm25_factory: BM25Factory | None = None,
        vector_weight: float = config.HYBRID_VECTOR_WEIGHT,
        bm25_weight: float = config.HYBRID_BM25_WEIGHT,
        reranker: KeywordReranker | None = None,
    ):
        self.vector_search = vector_search or self._default_vector_search
        self.bm25_factory = bm25_factory or self._default_bm25_factory
        self.vector_weight = vector_weight
        self.bm25_weight = bm25_weight
        self.reranker = reranker or KeywordReranker()

    def retrieve(
        self,
        question: str,
        k: int = config.TOP_K,
        sources: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        fetch_k = max(k * 4, k + 8)
        retrieval_query = expand_query(question)
        vector_results = self.vector_search(retrieval_query, fetch_k, sources)
        bm25 = self.bm25_factory()
        bm25_results = bm25.search(retrieval_query, k=fetch_k, sources=sources) if bm25 else []
        return self.merge(retrieval_query, vector_results, bm25_results, k=k)

    def merge(
        self,
        question: str,
        vector_results: list[tuple[Any, float]],
        bm25_results: list[RetrievedChunk],
        k: int,
    ) -> list[RetrievedChunk]:
        merged: dict[tuple[Any, ...], RetrievedChunk] = {}
        scores: dict[tuple[Any, ...], float] = {}

        for rank, (doc, raw_score) in enumerate(vector_results, 1):
            chunk = self._from_vector_doc(doc, raw_score)
            key = self._key(chunk)
            merged.setdefault(key, chunk)
            scores[key] = scores.get(key, 0.0) + self.vector_weight * self._bounded_score(raw_score)

        for rank, chunk in enumerate(bm25_results, 1):
            key = self._key(chunk)
            merged.setdefault(key, chunk)
            scores[key] = scores.get(key, 0.0) + self.bm25_weight * self._bm25_score(chunk.score)

        if not scores:
            return []
        fused: list[RetrievedChunk] = []
        for key, score in scores.items():
            chunk = merged[key]
            fused.append(RetrievedChunk(
                content=chunk.content,
                source=chunk.source,
                page=chunk.page,
                sheet=chunk.sheet,
                row_range=chunk.row_range,
                score=round(self._bounded_score(score), 4),
                retrieval_mode="hybrid",
                metadata=chunk.metadata,
            ))
        ranked = sorted(fused, key=lambda item: item.score, reverse=True)
        return self.reranker.rerank(question, ranked, k=k)

    def _from_vector_doc(self, doc: Any, score: float) -> RetrievedChunk:
        metadata = dict(getattr(doc, "metadata", {}) or {})
        return RetrievedChunk(
            content=getattr(doc, "page_content", "") or "",
            source=metadata.get("source", "未知来源"),
            page=metadata.get("page"),
            sheet=metadata.get("sheet"),
            row_range=metadata.get("row_range"),
            score=score,
            retrieval_mode="vector",
            metadata=metadata,
        )

    def _rank_score(self, rank: int) -> float:
        return 1.0 / (rank + 60)

    def _bounded_score(self, score: float) -> float:
        return max(0.0, min(float(score), 1.0))

    def _bm25_score(self, score: float) -> float:
        score = max(float(score), 0.0)
        return score / (score + 5.0) if score else 0.0

    def _key(self, chunk: RetrievedChunk) -> tuple[Any, ...]:
        return (
            chunk.source,
            chunk.page,
            chunk.sheet,
            chunk.row_range,
            chunk.content,
        )

    def _default_vector_search(self, question: str, k: int, sources: list[str] | None):
        import vectorstore

        return vectorstore.search_with_score(question, k=k, sources=sources)

    def _default_bm25_factory(self) -> BM25Retriever:
        global _bm25_cache, _bm25_cache_count

        import vectorstore

        count = vectorstore.collection_count()
        if _bm25_cache is None or _bm25_cache_count != count:
            _bm25_cache = BM25Retriever.from_documents(vectorstore.get_all_documents())
            _bm25_cache_count = count
        return _bm25_cache
