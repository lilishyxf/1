from __future__ import annotations


def ingest_path(path: str) -> dict:
    """Load, split, and index a file or directory using the existing ingestion code."""
    import loaders
    import splitter
    import vectorstore

    try:
        docs = loaders.load_path(path)
    except loaders.DocumentLoadError as e:
        return {"ok": False, "sources": [], "chunks": 0, "error": str(e)}

    try:
        chunks = splitter.split_documents(docs)
        if not chunks:
            return {
                "ok": False,
                "sources": sorted({doc.metadata.get("source", "未知来源") for doc in docs}),
                "chunks": 0,
                "error": "文件已读取，但没有生成可索引切片。可能是扫描版/图片型 PDF、空白文档，或解析器未提取到有效正文。",
            }
        vectorstore.add_documents(chunks)
    except Exception as e:
        return {
            "ok": False,
            "sources": sorted({doc.metadata.get("source", "未知来源") for doc in docs}),
            "chunks": 0,
            "error": f"文件已解析，但向量索引写入失败: {e}",
        }
    sources = sorted({doc.metadata.get("source", "未知来源") for doc in chunks})
    return {"ok": True, "sources": sources, "chunks": len(chunks), "error": None}
