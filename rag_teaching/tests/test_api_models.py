try:
    from fastapi.testclient import TestClient
except Exception:
    TestClient = None

from src.api.app import create_app
from src.api.routes import health, retrieve
from src.schemas.api import RetrieveRequest


def test_health_endpoint_returns_architecture_summary():
    if TestClient is None:
        app = create_app()
        body = health()
        assert app.title == "Education RAG Teaching Assistant"
    else:
        client = TestClient(create_app())
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        body = response.json()

    assert body["status"] == "ok"
    assert body["retrieval"] == "hybrid"
    assert "pdf" in body["supported_formats"]
    assert "png" in body["supported_formats"]


def test_retrieve_request_model_accepts_k():
    request = RetrieveRequest(question="摩擦起电是什么？", sources=["physics.pdf"], k=3)

    assert request.k == 3
    assert request.sources == ["physics.pdf"]
