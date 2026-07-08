from __future__ import annotations

from collections.abc import Callable
from typing import Any

from src.schemas.documents import RetrievedChunk

EvalItem = dict[str, Any]
Retriever = Callable[[str, int, list[str] | None], list[RetrievedChunk]]


def evaluate_retrieval(
    eval_set: list[EvalItem],
    retriever: Retriever,
    k: int,
    threshold: float,
    sources: list[str] | None = None,
) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    ranks: list[int | None] = []
    grounded_count = 0

    for item in eval_set:
        question = str(item["question"])
        keywords = [str(keyword) for keyword in item["keywords"]]
        results = retriever(question, k, sources)
        top_score = results[0].score if results else 0.0
        hit_rank = _find_hit_rank(results, keywords)
        ranks.append(hit_rank)
        if top_score >= threshold:
            grounded_count += 1

        items.append({
            "question": question,
            "keywords": keywords,
            "hit_rank": hit_rank,
            "top_score": round(top_score, 4),
            "top_source": results[0].source if results else None,
            "grounded": top_score >= threshold,
        })

    total = len(eval_set) or 1
    return {
        "total": len(eval_set),
        "top_k": k,
        "hit@1": _ratio(ranks, lambda rank: rank == 1, total),
        "hit@3": _ratio(ranks, lambda rank: rank is not None and rank <= 3, total),
        f"hit@{k}": _ratio(ranks, lambda rank: rank is not None and rank <= k, total),
        "mrr": round(sum(1.0 / rank for rank in ranks if rank) / total, 4),
        "grounded_rate": round(grounded_count / total, 4),
        "misses": [item["question"] for item, rank in zip(eval_set, ranks) if rank is None],
        "items": items,
    }


def _find_hit_rank(results: list[RetrievedChunk], keywords: list[str]) -> int | None:
    for rank, chunk in enumerate(results, 1):
        if all(keyword in chunk.content for keyword in keywords):
            return rank
    return None


def _ratio(ranks: list[int | None], predicate, total: int) -> float:
    return round(sum(1 for rank in ranks if predicate(rank)) / total, 4)
