from __future__ import annotations

import config
from src.api.routes import register_routes


class MissingFastAPIApp:
    """Tiny fallback so imports and smoke checks work before dependencies are installed."""

    def __init__(self, title: str, version: str):
        self.title = title
        self.version = version


def create_app():
    try:
        from fastapi import FastAPI
    except ImportError:
        return MissingFastAPIApp(title=config.API_TITLE, version=config.API_VERSION)

    app = FastAPI(
        title=config.API_TITLE,
        version=config.API_VERSION,
        description="Trusted education RAG assistant with Chroma, BM25 hybrid retrieval, and grounded teaching answers.",
    )
    register_routes(app)
    return app


app = create_app()
