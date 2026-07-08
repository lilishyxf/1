# Education RAG Framework Upgrade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade `rag_teaching` into a clearer education RAG architecture with multi-format ingestion, hybrid retrieval, grounded answering, and FastAPI access.

**Architecture:** Keep the existing Chroma, loader, splitter, and LLM code working, then wrap them behind service boundaries. Add local BM25 and reciprocal-rank-style hybrid retrieval so judges can see both semantic and keyword RAG patterns without requiring OpenSearch. Add a deterministic agentic RAG coordinator that exposes scope validation, retrieval, relevance gating, generation, citations, and reasoning steps.

**Tech Stack:** Python, LangChain, Chroma, HuggingFace BGE embeddings, FastAPI, Pydantic, pytest.

---

## File Structure

- Create `rag_teaching/src/__init__.py`: package marker.
- Create `rag_teaching/src/schemas/documents.py`: shared dataclasses for retrieved chunks.
- Create `rag_teaching/src/schemas/api.py`: Pydantic request/response models for FastAPI.
- Create `rag_teaching/src/services/retrieval/bm25.py`: local BM25 index over stored chunks.
- Create `rag_teaching/src/services/retrieval/hybrid.py`: merge vector and BM25 results.
- Create `rag_teaching/src/services/generation/rag_service.py`: teaching-style answer generation service.
- Create `rag_teaching/src/services/agents/agentic_rag.py`: deterministic agentic RAG workflow.
- Create `rag_teaching/src/services/ingestion/loaders.py`: thin service wrapper over current loaders/splitter/vectorstore.
- Create `rag_teaching/src/api/routes.py`: FastAPI route definitions.
- Create `rag_teaching/src/api/app.py`: FastAPI app factory.
- Create `rag_teaching/app.py`: `uvicorn` entrypoint.
- Modify `rag_teaching/config.py`: add env-var config, hybrid retrieval weights, and FastAPI defaults.
- Modify `rag_teaching/vectorstore.py`: expose stored chunks for BM25 and normalized retrieval result use.
- Modify `rag_teaching/rag_chain.py`: delegate `ask`, `answer_question`, and `recall_test` to the new services while preserving old function names.
- Modify `rag_teaching/requirements.txt`: add FastAPI, Uvicorn, Pydantic, pytest.
- Modify `rag_teaching/README.md`: document the upgraded architecture and demo commands.
- Create `rag_teaching/tests/test_bm25.py`: test keyword retrieval.
- Create `rag_teaching/tests/test_hybrid.py`: test rank fusion shape and source filtering.
- Create `rag_teaching/tests/test_agentic_rag.py`: test relevance gate and structured response without calling the LLM.

This workspace is not a git repository, so commit steps are replaced by checkpoint notes.

### Task 1: Shared Schemas and Config

**Files:**
- Create: `rag_teaching/src/__init__.py`
- Create: `rag_teaching/src/schemas/__init__.py`
- Create: `rag_teaching/src/schemas/documents.py`
- Create: `rag_teaching/src/schemas/api.py`
- Modify: `rag_teaching/config.py`

- [ ] **Step 1: Write schema import test**

Create `rag_teaching/tests/test_schemas.py` with:

```python
from src.schemas.documents import RetrievedChunk
from src.schemas.api import AskRequest, AskResponse


def test_retrieved_chunk_defaults_are_api_friendly():
    chunk = RetrievedChunk(content="摩擦起电", source="physics.pdf", score=0.8)

    assert chunk.page is None
    assert chunk.retrieval_mode == "hybrid"
    assert chunk.to_source_dict() == {
        "source": "physics.pdf",
        "page": None,
        "score": 0.8,
        "retrieval_mode": "hybrid",
    }


def test_ask_models_accept_minimal_payload():
    request = AskRequest(question="摩擦起电是什么？")
    response = AskResponse(
        answer="资料中没有找到相关内容",
        grounded=False,
        scope=None,
        sources=[],
        retrieval_mode="hybrid",
        reasoning_steps=["没有检索到高相关片段"],
    )

    assert request.sources is None
    assert response.grounded is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest rag_teaching/tests/test_schemas.py -v`
Expected: FAIL because `src.schemas` does not exist.

- [ ] **Step 3: Implement schemas and config**

Create `RetrievedChunk` with fields `content`, `source`, `score`, `page`, `sheet`, `row_range`, `retrieval_mode`, `metadata`, and `to_source_dict()`.

Create Pydantic models: `AskRequest`, `SourceCitation`, `AskResponse`, `IngestRequest`, `IngestResponse`, `HealthResponse`, and `RecallTestResponse`.

In `config.py`, read `LLM_API_KEY`, `LLM_BASE_URL`, and `LLM_MODEL` from environment variables before falling back to current defaults, and add:

```python
HYBRID_VECTOR_WEIGHT = 0.65
HYBRID_BM25_WEIGHT = 0.35
BM25_K1 = 1.5
BM25_B = 0.75
API_TITLE = "Education RAG Teaching Assistant"
API_VERSION = "0.2.0"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest rag_teaching/tests/test_schemas.py -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Record that schemas and config are complete. Do not commit because this workspace is not a git repository.

### Task 2: BM25 Keyword Retriever

**Files:**
- Create: `rag_teaching/src/services/__init__.py`
- Create: `rag_teaching/src/services/retrieval/__init__.py`
- Create: `rag_teaching/src/services/retrieval/bm25.py`
- Test: `rag_teaching/tests/test_bm25.py`

- [ ] **Step 1: Write failing BM25 test**

```python
from langchain_core.documents import Document

from src.services.retrieval.bm25 import BM25Retriever


def test_bm25_prefers_exact_education_terms():
    docs = [
        Document(page_content="摩擦起电的本质是电子转移。", metadata={"source": "a.pdf", "page": 1}),
        Document(page_content="细胞分裂包括有丝分裂。", metadata={"source": "b.pdf", "page": 2}),
    ]
    retriever = BM25Retriever.from_documents(docs)

    results = retriever.search("摩擦起电", k=2)

    assert results[0].source == "a.pdf"
    assert results[0].score > results[1].score
    assert results[0].retrieval_mode == "bm25"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest rag_teaching/tests/test_bm25.py -v`
Expected: FAIL because `BM25Retriever` does not exist.

- [ ] **Step 3: Implement BM25**

Implement a dependency-free retriever:

```python
class BM25Retriever:
    @classmethod
    def from_documents(cls, docs: list[Document]) -> "BM25Retriever": ...
    def search(self, query: str, k: int = 5, sources: list[str] | None = None) -> list[RetrievedChunk]: ...
```

Tokenization must support Chinese by returning Chinese character bigrams plus ASCII words and numbers. Source filtering must compare `metadata["source"]`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest rag_teaching/tests/test_bm25.py -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Record BM25 complete.

### Task 3: Chroma Export and Hybrid Retrieval

**Files:**
- Modify: `rag_teaching/vectorstore.py`
- Create: `rag_teaching/src/services/retrieval/hybrid.py`
- Test: `rag_teaching/tests/test_hybrid.py`

- [ ] **Step 1: Write failing hybrid tests**

```python
from langchain_core.documents import Document

from src.schemas.documents import RetrievedChunk
from src.services.retrieval.hybrid import HybridRetriever


def test_hybrid_merges_vector_and_keyword_results_by_source_and_content():
    doc = Document(page_content="摩擦起电的本质是电子转移。", metadata={"source": "physics.pdf", "page": 1})
    vector_results = [(doc, 0.7)]
    bm25_results = [RetrievedChunk(content=doc.page_content, source="physics.pdf", page=1, score=3.0, retrieval_mode="bm25")]

    retriever = HybridRetriever(vector_search=lambda question, k, sources: vector_results)

    results = retriever.merge("摩擦起电", vector_results, bm25_results, k=3)

    assert len(results) == 1
    assert results[0].source == "physics.pdf"
    assert results[0].retrieval_mode == "hybrid"
    assert 0 < results[0].score <= 1


def test_hybrid_retrieve_uses_source_filter():
    seen = {}

    def vector_search(question, k, sources):
        seen["sources"] = sources
        return []

    retriever = HybridRetriever(vector_search=vector_search, bm25_factory=lambda: None)
    results = retriever.retrieve("问题", k=5, sources=["a.pdf"])

    assert seen["sources"] == ["a.pdf"]
    assert results == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest rag_teaching/tests/test_hybrid.py -v`
Expected: FAIL because `HybridRetriever` does not exist.

- [ ] **Step 3: Implement vectorstore export and hybrid retriever**

Add `vectorstore.get_all_documents()` returning `list[Document]` from Chroma collection documents and metadatas.

Implement:

```python
class HybridRetriever:
    def retrieve(self, question: str, k: int, sources: list[str] | None = None) -> list[RetrievedChunk]: ...
    def merge(self, question: str, vector_results: list[tuple[Document, float]], bm25_results: list[RetrievedChunk], k: int) -> list[RetrievedChunk]: ...
```

Use reciprocal rank style scores with `config.HYBRID_VECTOR_WEIGHT` and `config.HYBRID_BM25_WEIGHT`. Deduplicate by `(source, page, sheet, row_range, content)`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest rag_teaching/tests/test_hybrid.py -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Record hybrid retrieval complete.

### Task 4: Agentic RAG and Compatibility Wrappers

**Files:**
- Create: `rag_teaching/src/services/generation/__init__.py`
- Create: `rag_teaching/src/services/generation/rag_service.py`
- Create: `rag_teaching/src/services/agents/__init__.py`
- Create: `rag_teaching/src/services/agents/agentic_rag.py`
- Modify: `rag_teaching/rag_chain.py`
- Test: `rag_teaching/tests/test_agentic_rag.py`

- [ ] **Step 1: Write failing agentic tests**

```python
from src.schemas.documents import RetrievedChunk
from src.services.agents.agentic_rag import AgenticRAGService


def test_agentic_rag_blocks_low_relevance_without_llm():
    service = AgenticRAGService(
        retriever=lambda question, k, sources: [
            RetrievedChunk(content="无关内容", source="a.pdf", score=0.1)
        ],
        generator=lambda question, chunks: "不应该调用",
        threshold=0.4,
    )

    result = service.answer("摩擦起电是什么？")

    assert result["grounded"] is False
    assert result["sources"] == []
    assert "最高相关度" in result["answer"]
    assert any("相关性门控" in step for step in result["reasoning_steps"])


def test_agentic_rag_generates_with_citations_when_grounded():
    service = AgenticRAGService(
        retriever=lambda question, k, sources: [
            RetrievedChunk(content="摩擦起电的本质是电子转移。", source="physics.pdf", page=1, score=0.8)
        ],
        generator=lambda question, chunks: "摩擦起电的本质是电子转移。",
        threshold=0.4,
    )

    result = service.answer("摩擦起电是什么？", sources=["physics.pdf"])

    assert result["grounded"] is True
    assert result["scope"] == ["physics.pdf"]
    assert result["sources"][0]["source"] == "physics.pdf"
    assert result["retrieval_mode"] == "hybrid"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest rag_teaching/tests/test_agentic_rag.py -v`
Expected: FAIL because `AgenticRAGService` does not exist.

- [ ] **Step 3: Implement services**

Move prompt formatting and LLM invocation into `rag_service.py`, keeping current prompt semantics. Implement `AgenticRAGService.answer()` returning the same dictionary shape as `rag_chain.ask()` plus `retrieval_mode` and `reasoning_steps`.

Modify `rag_chain.ask()` to call the agentic service. Keep `ingest()` compatible with the old return shape.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest rag_teaching/tests/test_agentic_rag.py -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Record agentic RAG complete.

### Task 5: Ingestion Service and FastAPI

**Files:**
- Create: `rag_teaching/src/services/ingestion/__init__.py`
- Create: `rag_teaching/src/services/ingestion/loaders.py`
- Create: `rag_teaching/src/api/__init__.py`
- Create: `rag_teaching/src/api/routes.py`
- Create: `rag_teaching/src/api/app.py`
- Create: `rag_teaching/app.py`
- Modify: `rag_teaching/requirements.txt`
- Test: `rag_teaching/tests/test_api_models.py`

- [ ] **Step 1: Write failing API app test**

```python
from fastapi.testclient import TestClient

from src.api.app import create_app


def test_health_endpoint_returns_architecture_summary():
    client = TestClient(create_app())

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["retrieval"] == "hybrid"
    assert "pdf" in body["supported_formats"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest rag_teaching/tests/test_api_models.py -v`
Expected: FAIL because API app does not exist or FastAPI is missing.

- [ ] **Step 3: Implement API**

Add endpoints:

```text
GET  /api/v1/health
POST /api/v1/ingest
GET  /api/v1/sources
POST /api/v1/ask
POST /api/v1/recall-test
```

The routes call existing services and return Pydantic models. `app.py` exports `app = create_app()` for `uvicorn app:app --reload`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest rag_teaching/tests/test_api_models.py -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Record API complete.

### Task 6: README and Smoke Verification

**Files:**
- Modify: `rag_teaching/README.md`

- [ ] **Step 1: Update README**

Document:

- competition positioning,
- architecture flow,
- supported formats,
- Chroma + BM25 + hybrid retrieval,
- agentic RAG reasoning steps,
- CLI usage,
- FastAPI usage.

- [ ] **Step 2: Run focused tests**

Run: `python -m pytest rag_teaching/tests -v`
Expected: PASS for all local tests.

- [ ] **Step 3: Run import smoke checks**

Run: `python -c "import sys; sys.path.insert(0, 'rag_teaching'); import rag_chain; from src.api.app import create_app; print(create_app().title)"`
Expected: prints `Education RAG Teaching Assistant`.

- [ ] **Step 4: Checkpoint**

Record final verification status and any environment limitations.

## Self-Review

- Spec coverage: covered service structure, Chroma preservation, BM25, hybrid retrieval, multi-format ingestion surface, structured schemas, FastAPI endpoints, agentic RAG, CLI compatibility, README update, and tests.
- Placeholder scan: no TBD/TODO/fill-in placeholders. The plan gives concrete file paths, commands, and expected outcomes.
- Type consistency: `RetrievedChunk`, `AskRequest`, `AskResponse`, `HybridRetriever`, and `AgenticRAGService` names are consistent across tasks.
