"""Local Chroma vector store helpers for the teaching RAG service."""

from __future__ import annotations

import os
from threading import RLock

import config

if config.HF_MIRROR:
    os.environ.setdefault("HF_ENDPOINT", config.HF_MIRROR)

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from metadata_utils import stable_hash

_vectorstore: Chroma | None = None
_embeddings: HuggingFaceEmbeddings | None = None
_init_lock = RLock()


class BgeEmbeddings(HuggingFaceEmbeddings):
    """BGE query-side instruction wrapper."""

    def embed_query(self, text: str) -> list[float]:
        return super().embed_query(config.BGE_QUERY_INSTRUCTION + text)


def get_embeddings() -> HuggingFaceEmbeddings:
    global _embeddings
    if _embeddings is None:
        with _init_lock:
            if _embeddings is None:
                print(f"Loading local embedding model {config.EMBEDDING_MODEL}...")
                _embeddings = BgeEmbeddings(
                    model_name=config.EMBEDDING_MODEL,
                    model_kwargs={"device": config.EMBEDDING_DEVICE},
                    encode_kwargs={"normalize_embeddings": True},
                )
    return _embeddings


def get_vectorstore() -> Chroma:
    """Return a lazily initialized Chroma instance.

    FastAPI may receive concurrent first requests. Chroma's local persistent
    client is not safe to initialize twice at the same time, so this path is
    guarded by a process-local lock.
    """
    global _vectorstore
    if _vectorstore is None:
        with _init_lock:
            if _vectorstore is None:
                _vectorstore = Chroma(
                    collection_name=config.COLLECTION_NAME,
                    embedding_function=get_embeddings(),
                    persist_directory=config.CHROMA_PERSIST_DIR,
                    collection_metadata={"hnsw:space": "cosine"},
                )
    return _vectorstore


def add_documents(chunks: list[Document]) -> int:
    """Append chunks to Chroma and return the number of written chunks."""
    if not chunks:
        return 0

    vs = get_vectorstore()
    chunks, ids = _dedupe_new_chunks(chunks)
    if not chunks:
        print("  skipped all chunks because they already exist or are duplicated")
        return 0

    batch_size = 64
    written = 0
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]
        batch_ids = ids[i:i + batch_size]
        existing = set(vs._collection.get(ids=batch_ids).get("ids", []))
        new_docs = [doc for doc, doc_id in zip(batch, batch_ids) if doc_id not in existing]
        new_ids = [doc_id for doc_id in batch_ids if doc_id not in existing]
        if new_docs:
            vs.add_documents(new_docs, ids=new_ids)
            written += len(new_docs)
        skipped = min(i + batch_size, len(chunks)) - written
        print(f"  wrote {written}/{len(chunks)} chunks (skipped {skipped} duplicates)")
    return written


def _chunk_id(chunk: Document) -> str:
    return chunk.metadata.get("chunk_hash") or stable_hash(chunk.page_content, prefix="chunk:")


def _dedupe_new_chunks(chunks: list[Document]) -> tuple[list[Document], list[str]]:
    unique: list[Document] = []
    ids: list[str] = []
    seen: set[str] = set()
    for chunk in chunks:
        doc_id = _chunk_id(chunk)
        if doc_id in seen:
            continue
        seen.add(doc_id)
        unique.append(chunk)
        ids.append(doc_id)
    return unique, ids


def get_retriever(k: int = config.TOP_K):
    return get_vectorstore().as_retriever(search_kwargs={"k": k})


def _source_filter(sources: list[str] | None) -> dict | None:
    if not sources:
        return None
    if len(sources) == 1:
        return {"source": sources[0]}
    return {"source": {"$in": list(sources)}}


def search_with_score(
    query: str,
    k: int = config.TOP_K,
    sources: list[str] | None = None,
) -> list[tuple[Document, float]]:
    results = get_vectorstore().similarity_search_with_score(
        query,
        k=k,
        filter=_source_filter(sources),
    )
    return [(doc, 1 - distance) for doc, distance in results]


def list_sources() -> list[str]:
    return sorted(dump_summary().keys())


def collection_count() -> int:
    return get_vectorstore()._collection.count()


def get_all_documents() -> list[Document]:
    data = get_vectorstore()._collection.get(include=["documents", "metadatas"])
    return [
        Document(page_content=content or "", metadata=metadata or {})
        for content, metadata in zip(data["documents"], data["metadatas"])
    ]


def dump_summary() -> dict[str, int]:
    data = get_vectorstore()._collection.get(include=["metadatas"])
    counts: dict[str, int] = {}
    for meta in data["metadatas"]:
        source = (meta or {}).get("source", "未知来源")
        counts[source] = counts.get(source, 0) + 1
    return counts


def export_to_file(out_path: str = "知识库内容导出.txt") -> str:
    data = get_vectorstore()._collection.get(include=["documents", "metadatas"])
    lines = [f"知识库切片总数: {len(data['ids'])}\n" + "=" * 60]
    for i, (content, meta) in enumerate(zip(data["documents"], data["metadatas"]), 1):
        meta = meta or {}
        loc = meta.get("source", "未知来源")
        if meta.get("page"):
            loc += f" 第{meta['page']}页"
        if meta.get("sheet"):
            loc += f" 工作表「{meta['sheet']}」"
        lines.append(f"\n【切片 {i}】来源: {loc}\n{'-' * 60}\n{content}")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return out_path
