# Rerank And Format Tests Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a lightweight optional rerank layer and verify RAG ingestion/retrieval across PDF, DOCX, audio, and video test files.

**Architecture:** Keep Hybrid Retrieval as the first-stage retriever. Add a dependency-light reranker that reorders merged results using query-token overlap and can later be swapped for a cross-encoder. Generate local deterministic teaching samples for each format and record ingestion/retrieval results in a report.

**Tech Stack:** Python, FastAPI, Chroma, sentence-transformers, pypdf, docx2txt, PowerShell/System.Speech where available, pytest.

---

### Task 1: Optional Rerank Layer

**Files:**
- Create: `rag_teaching/src/services/retrieval/rerank.py`
- Modify: `rag_teaching/src/services/retrieval/hybrid.py`
- Test: `rag_teaching/tests/test_rerank.py`

- [ ] Write a failing test that verifies a result containing more query terms moves ahead.
- [ ] Implement `KeywordReranker.rerank(question, chunks, k)`.
- [ ] Wire `HybridRetriever` to apply rerank after merge.
- [ ] Run `python -m pytest tests/test_rerank.py tests/test_hybrid.py -v`.

### Task 2: Format Samples

**Files:**
- Create: `rag_teaching/tools/build_format_samples.py`
- Output: `rag_teaching/test_data/format_samples/*`

- [ ] Generate sample PDF, DOCX, TXT-backed teaching content, and attempt WAV/MP4 media samples.
- [ ] If local media generation is unavailable, write a clear skipped reason to the report.

### Task 3: Format Retrieval Report

**Files:**
- Create: `rag_teaching/tools/run_format_rag_tests.py`
- Output: `rag_teaching/test_data/format_samples/FORMAT_RAG_TEST_REPORT.md`

- [ ] Ingest each available sample through the existing API.
- [ ] Retrieve known questions with source filters.
- [ ] Record chunks, top scores, source matches, and skipped formats.
- [ ] Run `python -m pytest tests -v`.

## Self-Review

The plan covers rerank, PDF, DOCX, audio, video, and reporting. Media generation may be environment-dependent, but the report must record whether it was actually tested or skipped.
