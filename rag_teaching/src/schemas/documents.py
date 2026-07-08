from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class RetrievedChunk:
    """Normalized retrieval result shared by vector, BM25, and hybrid retrieval."""

    content: str
    source: str
    score: float
    page: int | None = None
    sheet: str | None = None
    row_range: str | None = None
    retrieval_mode: str = "hybrid"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_source_dict(self) -> dict[str, Any]:
        source = {
            "source": self.source,
            "page": self.page,
            "score": round(float(self.score), 4),
            "retrieval_mode": self.retrieval_mode,
        }
        if self.sheet:
            source["sheet"] = self.sheet
        if self.row_range:
            source["row_range"] = self.row_range
        return source
