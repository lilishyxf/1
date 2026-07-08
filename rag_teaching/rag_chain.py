"""
Compatibility entry points for ingestion, question answering, and recall testing.

The implementation now delegates retrieval and generation to the service layer under
`src/`, while keeping the original public functions available for existing callers.
"""

import config
from src.schemas.documents import RetrievedChunk
from src.services.agents.agentic_rag import default_agent
from src.services.retrieval.hybrid import HybridRetriever


def answer_question(question: str, sources: list[str] | None = None) -> str:
    """完整 RAG 问答，返回纯文本答案，兼容旧调用。"""
    return ask(question, sources=sources)["answer"]


def ingest(path: str) -> dict:
    """
    文件入库一站式函数：加载 -> 切片 -> 写入向量库。
    保持原返回结构，便于前端或旧脚本继续调用。
    """
    import loaders
    import splitter
    import vectorstore

    try:
        docs = loaders.load_path(path)
    except loaders.DocumentLoadError as e:
        return {"ok": False, "sources": [], "chunks": 0, "error": str(e)}
    chunks = splitter.split_documents(docs)
    n = vectorstore.add_documents(chunks)
    sources = sorted({d.metadata.get("source", "未知来源") for d in chunks})
    return {"ok": True, "sources": sources, "chunks": n, "error": None}


def ask(question: str, sources: list[str] | None = None) -> dict:
    """结构化问答接口：返回答案、grounded、scope、sources、reasoning_steps。"""
    return default_agent().answer(question, sources=sources)


def recall_test(question: str, k: int = config.TOP_K, sources: list[str] | None = None) -> None:
    """打印混合检索召回片段，供人工验证检索质量。"""
    results = HybridRetriever().retrieve(question, k=k, sources=sources)
    _print_recall_results(question, results)


def _print_recall_results(question: str, results: list[RetrievedChunk]) -> None:
    if not results:
        print("没有召回任何片段，向量库可能是空的，请先加载文档。")
        return

    print(f"\n问题: {question}")
    print(f"召回 {len(results)} 个片段（hybrid 分数越接近 1 越相关）:")
    print("=" * 70)
    for i, chunk in enumerate(results, 1):
        extra = []
        if chunk.page:
            extra.append(f"第{chunk.page}页")
        if chunk.sheet:
            extra.append(f"工作表「{chunk.sheet}」")
        if chunk.row_range:
            extra.append(f"行 {chunk.row_range}")
        loc = f"{chunk.source}" + (f"（{'，'.join(extra)}）" if extra else "")

        content = chunk.content
        if len(content) > 300:
            content = content[:300] + "...(已截断)"

        print(f"\n#{i}  hybrid分数: {chunk.score:.4f}  来源: {loc}")
        print("-" * 70)
        print(content)
    print("=" * 70)
