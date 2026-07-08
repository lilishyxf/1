from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Iterable

import config
from src.schemas.documents import RetrievedChunk

_ASCII_TOKEN = re.compile(r"[A-Za-z0-9_]+")
_CJK_CHAR = re.compile(r"[\u4e00-\u9fff]")


def tokenize(text: str) -> list[str]:
    """Tokenize mixed Chinese/ASCII text for lightweight educational BM25."""
    text = text.lower()
    tokens = _ASCII_TOKEN.findall(text)
    cjk_chars = _CJK_CHAR.findall(text)
    tokens.extend(cjk_chars)
    tokens.extend("".join(pair) for pair in zip(cjk_chars, cjk_chars[1:]))
    return tokens


class BM25Retriever:
    def __init__(self, entries: list[dict[str, Any]], k1: float = config.BM25_K1, b: float = config.BM25_B):
        self.entries = entries
        self.k1 = k1
        self.b = b
        self.avg_doc_len = (
            sum(entry["length"] for entry in entries) / len(entries)
            if entries else 0.0
        )
        self.idf = self._build_idf(entries)

    @classmethod
    def from_documents(cls, docs: Iterable[Any]) -> "BM25Retriever":
        entries: list[dict[str, Any]] = []
        for doc in docs:
            content = getattr(doc, "page_content", "") or ""
            metadata = dict(getattr(doc, "metadata", {}) or {})
            tokens = tokenize(content)
            entries.append({
                "content": content,
                "metadata": metadata,
                "tokens": Counter(tokens),
                "length": len(tokens),
            })
        return cls(entries)

    def search(
        self,
        query: str,
        k: int = 5,
        sources: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        query_tokens = tokenize(query)
        if not query_tokens or not self.entries:
            return []

        source_set = set(sources or [])
        scored: list[RetrievedChunk] = []
        for entry in self.entries:
            metadata = entry["metadata"]
            if source_set and metadata.get("source") not in source_set:
                continue

            score = self._score_entry(query_tokens, entry)
            if score <= 0:
                continue
            scored.append(self._to_chunk(entry, score))

        return sorted(scored, key=lambda chunk: chunk.score, reverse=True)[:k]

    def _build_idf(self, entries: list[dict[str, Any]]) -> dict[str, float]:
        total_docs = len(entries)
        doc_freq: Counter[str] = Counter()
        for entry in entries:
            doc_freq.update(set(entry["tokens"]))
        return {
            token: math.log(1 + (total_docs - freq + 0.5) / (freq + 0.5))
            for token, freq in doc_freq.items()
        }

    def _score_entry(self, query_tokens: list[str], entry: dict[str, Any]) -> float:
        score = 0.0
        frequencies: Counter[str] = entry["tokens"]
        doc_len = entry["length"] or 1
        avg_len = self.avg_doc_len or 1

        for token in query_tokens:
            freq = frequencies.get(token, 0)
            if not freq:
                continue
            idf = self.idf.get(token, 0.0)
            numerator = freq * (self.k1 + 1)
            denominator = freq + self.k1 * (1 - self.b + self.b * doc_len / avg_len)
            score += idf * numerator / denominator
        return score

    def _to_chunk(self, entry: dict[str, Any], score: float) -> RetrievedChunk:
        metadata = entry["metadata"]
        return RetrievedChunk(
            content=entry["content"],
            source=metadata.get("source", "未知来源"),
            page=metadata.get("page"),
            sheet=metadata.get("sheet"),
            row_range=metadata.get("row_range"),
            score=score,
            retrieval_mode="bm25",
            metadata=metadata,
        )
