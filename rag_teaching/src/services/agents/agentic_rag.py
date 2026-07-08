from __future__ import annotations

from collections.abc import Callable

import config
from src.schemas.documents import RetrievedChunk
from src.services.generation.rag_service import RAGGenerationService
from src.services.retrieval.hybrid import HybridRetriever

Retriever = Callable[[str, int, list[str] | None], list[RetrievedChunk]]
Generator = Callable[[str, list[RetrievedChunk]], str]


class AgenticRAGService:
    """Deterministic RAG workflow with visible reasoning steps."""

    def __init__(
        self,
        retriever: Retriever | None = None,
        generator: Generator | None = None,
        threshold: float = config.RELEVANCE_THRESHOLD,
        top_k: int = config.TOP_K,
    ):
        hybrid = HybridRetriever()
        generation = RAGGenerationService()
        self.retriever = retriever or hybrid.retrieve
        self.generator = generator or generation.generate
        self.threshold = threshold
        self.top_k = top_k

    def answer(self, question: str, sources: list[str] | None = None) -> dict:
        scope = list(sources) if sources else None
        reasoning_steps = ["识别为课程资料问答请求"]

        if not question or not question.strip():
            reasoning_steps.append("问题为空，未进入检索")
            return {
                "answer": "请先输入一个具体问题。",
                "grounded": False,
                "scope": scope,
                "sources": [],
                "retrieval_mode": "hybrid",
                "top_score": 0.0,
                "reasoning_steps": reasoning_steps,
            }

        chunks = self.retriever(question, self.top_k, scope)
        reasoning_steps.append(f"使用混合检索召回 {len(chunks)} 个片段")
        top_score = chunks[0].score if chunks else 0.0

        if not chunks or top_score < self.threshold:
            where = f"所选的 {len(scope)} 个文件里" if scope else "知识库里"
            reasoning_steps.append(
                f"相关性门控未通过：最高相关度 {top_score:.2f}，阈值 {self.threshold:.2f}"
            )
            return {
                "answer": (
                    f"{where}没有找到与该问题相关的内容"
                    f"（最高相关度 {top_score:.2f}，低于阈值 {self.threshold:.2f}）。"
                    + ("\n可以尝试多勾选几个文件，或换个更贴近资料的问法。" if scope else "")
                ),
                "grounded": False,
                "scope": scope,
                "sources": [],
                "retrieval_mode": "hybrid",
                "top_score": round(top_score, 4),
                "reasoning_steps": reasoning_steps,
            }

        reasoning_steps.append(
            f"相关性门控通过：最高相关度 {top_score:.2f}，阈值 {self.threshold:.2f}"
        )
        answer = self.generator(question, chunks)
        reasoning_steps.append(f"基于 {len(chunks)} 个高相关片段生成教学讲解")

        return {
            "answer": answer,
            "grounded": True,
            "scope": scope,
            "sources": [chunk.to_source_dict() for chunk in chunks],
            "retrieval_mode": "hybrid",
            "top_score": round(top_score, 4),
            "reasoning_steps": reasoning_steps,
        }


def default_agent() -> AgenticRAGService:
    return AgenticRAGService()
