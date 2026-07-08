from __future__ import annotations

import config
from src.schemas.api import AskRequest, IngestRequest, RetrieveRequest

SUPPORTED_FORMATS = [
    "pdf",
    "docx",
    "pptx",
    "xlsx",
    "csv",
    "txt",
    "md",
    "png",
    "jpg",
    "jpeg",
    "webp",
    "bmp",
    "tif",
    "tiff",
    "mp3",
    "wav",
    "m4a",
    "mp4",
    "mov",
    "mkv",
]


def health() -> dict:
    return {
        "status": "ok",
        "retrieval": "hybrid",
        "supported_formats": SUPPORTED_FORMATS,
        "version": config.API_VERSION,
    }


def ingest(request: IngestRequest) -> dict:
    from src.services.ingestion.loaders import ingest_path

    return ingest_path(request.path)


def list_sources() -> dict:
    import vectorstore

    return {"sources": vectorstore.list_sources()}


def ask(request: AskRequest) -> dict:
    from src.services.agents.agentic_rag import default_agent

    return default_agent().answer(request.question, sources=request.sources)


def retrieve(request: RetrieveRequest) -> dict:
    from src.services.retrieval.hybrid import HybridRetriever

    k = request.k or config.TOP_K
    results = HybridRetriever().retrieve(request.question, k=k, sources=request.sources)
    return {
        "question": request.question,
        "retrieval_mode": "hybrid",
        "results": [_retrieve_result(chunk) for chunk in results],
    }


def recall_test(request: AskRequest) -> dict:
    return retrieve(RetrieveRequest(question=request.question, sources=request.sources, k=config.TOP_K))


def _retrieve_result(chunk) -> dict:
    item = chunk.to_source_dict()
    item["content_preview"] = chunk.content[:500]
    return item


def register_routes(app) -> None:
    app.get("/api/v1/health")(health)
    app.post("/api/v1/ingest")(ingest)
    app.get("/api/v1/sources")(list_sources)
    app.post("/api/v1/ask")(ask)
    app.post("/api/v1/retrieve")(retrieve)
    app.post("/api/v1/recall-test")(recall_test)
