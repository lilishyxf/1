# Education RAG Framework Upgrade Design

## Goal

Upgrade the current `rag_teaching` project from a lightweight script-style RAG demo into a competition-ready education RAG system with clear architecture, multi-format ingestion, hybrid retrieval, grounded generation, and a small agentic workflow.

The upgraded system should keep the current educational value: teachers upload course materials, students ask questions, and the system answers from the uploaded knowledge base using the `no-bull-explain` teaching style.

## Competition Positioning

The project will be presented as:

> A trusted teaching RAG assistant for course materials. It parses PDFs, DOCX lesson plans, slides, spreadsheets, audio, and video into searchable teaching knowledge units, retrieves grounded evidence, and generates low-cognitive-load explanations with citations.

The design emphasizes innovation and application value without becoming a large platform. It adopts production RAG patterns from the reference course project, but keeps the first implementation small enough to demo reliably.

## Scope

### In Scope

- Reorganize the code into a service-oriented package structure.
- Preserve existing Chroma vector search as the main semantic retriever.
- Add a lightweight local BM25 keyword retriever.
- Add a hybrid retrieval service that merges Chroma and BM25 results.
- Keep and normalize parsing support for PDF, DOCX, PPTX, XLSX, CSV, TXT, Markdown, audio, and video.
- Add structured request and response schemas.
- Add FastAPI endpoints for health, ingestion, source listing, question answering, and recall testing.
- Add a small agentic RAG service with:
  - scope validation,
  - retrieval,
  - relevance judgment,
  - query rewrite hint when retrieval confidence is low,
  - grounded answer generation.
- Keep the existing CLI path available for simple local demos.
- Update README to explain the RAG architecture and competition story.

### Out of Scope for This Phase

- Replacing Chroma with OpenSearch.
- Adding PostgreSQL.
- Adding Airflow.
- Adding Redis cache.
- Adding Langfuse tracing.
- Adding Telegram bot integration.
- Building a full frontend beyond FastAPI docs or a simple demo surface if later requested.

These remain future upgrade points after the competition-safe architecture is working.

## Proposed Structure

```text
rag_teaching/
  app.py
  cli.py
  src/
    __init__.py
    config.py
    api/
      __init__.py
      app.py
      routes.py
    schemas/
      __init__.py
      api.py
      documents.py
    services/
      __init__.py
      ingestion/
        __init__.py
        converters.py
        loaders.py
        splitter.py
      retrieval/
        __init__.py
        bm25.py
        chroma_store.py
        hybrid.py
      generation/
        __init__.py
        rag_service.py
        teaching_style.py
      agents/
        __init__.py
        agentic_rag.py
      evaluation/
        __init__.py
        evaluator.py
```

Existing modules will become compatibility wrappers where useful, so current imports such as `from rag_chain import ask` can keep working during the transition.

## Data Flow

```text
File upload or local path
  -> ingestion.load_path()
  -> parser dispatch by file type
  -> clean text and metadata
  -> teaching-aware chunking
  -> Chroma vector index
  -> BM25 local keyword index
  -> hybrid retrieval
  -> relevance gate
  -> teaching-style answer generation
  -> answer with sources and reasoning metadata
```

## Ingestion Design

The ingestion layer will keep the existing practical file support:

- PDF via `pypdf`
- DOCX via `docx2txt`
- PPTX via `python-pptx`
- XLSX/CSV via `pandas`
- TXT/Markdown via text readers
- Audio/video via `faster-whisper`
- Legacy Office conversion through the existing Office COM or LibreOffice strategy

Each parsed document will carry metadata:

```json
{
  "source": "filename.pdf",
  "source_type": "pdf",
  "page": 3,
  "sheet": null,
  "row_range": null
}
```

In this phase, subject, grade, and knowledge point labels are supported by the metadata shape but are not required for every document. The chunker will be ready to store them later.

## Retrieval Design

### Chroma Retriever

Keep the current HuggingFace BGE embedding model and Chroma persistence. This preserves the existing working knowledge base and avoids introducing heavy infrastructure.

### BM25 Retriever

Add a simple local BM25 retriever over stored chunk text. It will be rebuilt from Chroma-exported documents or newly ingested chunks. It improves exact keyword matching for educational terms such as:

- 验电器
- 库仑
- 摩擦起电
- 串联
- 电流表

### Hybrid Retriever

Merge semantic and BM25 results using a lightweight reciprocal rank fusion style score:

```text
hybrid_score = vector_weight * vector_rank_score + keyword_weight * bm25_rank_score
```

The default mode will retrieve from both and return a normalized list with:

```json
{
  "content": "...",
  "source": "学习内容.pdf",
  "page": 3,
  "score": 0.82,
  "retrieval_mode": "hybrid"
}
```

## Generation Design

The generation service keeps the current OpenAI-compatible LLM client and `teaching_skill.md` prompt strategy. It will move answer generation behind a service boundary:

```python
answer = rag_service.answer(question, sources=None, mode="hybrid")
```

The output will include:

- answer text,
- grounded boolean,
- source citations,
- retrieval mode,
- top score,
- reasoning steps.

## Agentic RAG Design

The first agentic implementation will be small and deterministic. It does not need LangGraph yet, but it mirrors the same conceptual workflow.

```text
1. Validate question
2. Retrieve evidence
3. Judge relevance
4. If insufficient, return a grounded "not found" response or rewrite suggestion
5. If sufficient, generate teaching explanation
6. Return citations and reasoning steps
```

Example reasoning steps:

```json
[
  "识别为课程知识点问题",
  "使用混合检索召回 5 个片段",
  "最高相关度 0.67，高于阈值 0.40",
  "基于 3 个高相关片段生成讲解"
]
```

This makes the RAG process visible to judges without adding fragile runtime services.

## API Design

FastAPI endpoints:

```text
GET  /api/v1/health
POST /api/v1/ingest
GET  /api/v1/sources
POST /api/v1/ask
POST /api/v1/recall-test
```

Example `/ask` response:

```json
{
  "answer": "...",
  "grounded": true,
  "scope": ["学习内容.pdf"],
  "sources": [
    {
      "source": "学习内容.pdf",
      "page": 1,
      "score": 0.67
    }
  ],
  "retrieval_mode": "hybrid",
  "reasoning_steps": [
    "使用混合检索召回 5 个片段",
    "通过相关性门控",
    "生成教学讲解"
  ]
}
```

## CLI Design

Keep a command-line entry point for local demos. The CLI will call the same services as the API, avoiding two separate implementations.

## Error Handling

- Unsupported file types return a clear user-facing message.
- Empty parsed documents explain whether OCR may be needed.
- Media transcription failures include the underlying reason.
- Low relevance retrieval returns a grounded "资料中没有找到相关内容" response.
- LLM errors point to API key, base URL, or model configuration.
- Embedding errors point to local model download or device configuration.

## Testing

Initial tests should cover:

- TXT/Markdown ingestion.
- Existing sample Markdown and XLSX parsing.
- BM25 keyword retrieval.
- Hybrid retrieval result shape.
- Relevance gate behavior.
- API schema validation for `/ask`.

The first implementation can use small fixture documents from `rag_teaching/test_data`.

## Migration Strategy

1. Create new package structure under `rag_teaching/src`.
2. Move or wrap existing modules into services.
3. Keep compatibility wrappers in old files.
4. Add BM25 and hybrid retrieval.
5. Add agentic RAG service.
6. Add FastAPI app and routes.
7. Update README and requirements.
8. Run smoke checks with existing test data.

## Success Criteria

- Existing CLI-style ingestion and question answering still work.
- FastAPI starts and exposes interactive docs.
- `/api/v1/ask` returns grounded answers with sources.
- PDF, DOCX, PPTX, XLSX, TXT/MD, audio, and video parser paths are represented in the ingestion layer.
- Hybrid retrieval can be explained and demonstrated.
- The README clearly presents the project as a trusted education RAG architecture, not a generic chatbot.

## Known Constraints

- This workspace is not currently a git repository, so the design document cannot be committed here.
- The current `config.py` contains a hardcoded LLM API key. Implementation should move credentials to environment variables or `.env` and avoid preserving secrets in code.
- Full OpenSearch/PostgreSQL/Airflow migration is intentionally deferred to reduce competition demo risk.
