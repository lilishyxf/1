from __future__ import annotations

from typing import Any

try:
    from pydantic import BaseModel, Field
except ImportError:  # pragma: no cover - fallback for minimal local smoke tests
    class BaseModel:
        def __init__(self, **data: Any):
            for key, value in data.items():
                setattr(self, key, value)

        def model_dump(self) -> dict[str, Any]:
            return dict(self.__dict__)

    def Field(default: Any = None, **_: Any) -> Any:
        return default


class AskRequest(BaseModel):
    question: str
    sources: list[str] | None = None
    retrieval_mode: str = "hybrid"


class RetrieveRequest(BaseModel):
    question: str
    sources: list[str] | None = None
    k: int | None = None


class SourceCitation(BaseModel):
    source: str
    page: int | None = None
    sheet: str | None = None
    row_range: str | None = None
    score: float
    retrieval_mode: str = "hybrid"


class AskResponse(BaseModel):
    answer: str
    grounded: bool
    scope: list[str] | None = None
    sources: list[SourceCitation] | list[dict[str, Any]] = Field(default_factory=list)
    retrieval_mode: str = "hybrid"
    top_score: float = 0.0
    reasoning_steps: list[str] = Field(default_factory=list)


class IngestRequest(BaseModel):
    path: str


class IngestResponse(BaseModel):
    ok: bool
    sources: list[str] = Field(default_factory=list)
    chunks: int = 0
    error: str | None = None


class HealthResponse(BaseModel):
    status: str
    retrieval: str
    supported_formats: list[str]
    version: str


class RecallTestResponse(BaseModel):
    question: str
    results: list[SourceCitation] | list[dict[str, Any]] = Field(default_factory=list)


class RetrieveResponse(BaseModel):
    question: str
    retrieval_mode: str = "hybrid"
    results: list[SourceCitation] | list[dict[str, Any]] = Field(default_factory=list)
