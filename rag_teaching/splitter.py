"""
切片模块。

- 普通文档（pdf/docx/txt/md）：RecursiveCharacterTextSplitter，
  separators 加入中文标点（。！？；），chunk_size=500，overlap=50。
- Excel 表格：不走字符切分，按【行】分组，每个切片头部都带上
  「文件名 / 工作表名 / 表头」的上下文说明，保证表头信息不丢。
"""

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

import config
from metadata_utils import enrich_chunk

# 中文标点优先级：段落 > 换行 > 句号/叹号/问号 > 分号 > 逗号 > 空格 > 强拆
_SEPARATORS = ["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""]

_text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=config.CHUNK_SIZE,
    chunk_overlap=config.CHUNK_OVERLAP,
    separators=_SEPARATORS,
    keep_separator="end",   # 标点留在句尾，切出来的片段读起来是完整句子
)


_media_text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=config.MEDIA_CHUNK_SIZE,
    chunk_overlap=config.MEDIA_CHUNK_OVERLAP,
    separators=_SEPARATORS,
    keep_separator="end",
)


def _split_excel(doc: Document) -> list[Document]:
    """Excel 文档按行分组切片，每片前缀带表格上下文（含表头）。"""
    source = doc.metadata.get("source", "未知文件")
    sheet = doc.metadata.get("sheet", "")
    header = doc.metadata.get("header", "")
    context_prefix = f"【表格数据】来自文件 {source} 的工作表「{sheet}」，表头为: {header}\n"

    rows = [line for line in doc.page_content.split("\n") if line.strip()]
    n = config.EXCEL_ROWS_PER_CHUNK

    chunks = []
    for i in range(0, len(rows), n):
        chunk_rows = rows[i:i + n]
        chunks.append(Document(
            page_content=context_prefix + "\n".join(chunk_rows),
            metadata={**doc.metadata, "row_range": f"{i + 1}-{i + len(chunk_rows)}"},
        ))
    return chunks


def _media_overview(doc: Document) -> Document:
    metadata = {**doc.metadata, "chunk_kind": "media_overview"}
    topic = metadata.get("topic") or metadata.get("source", "教学视频")
    subject = metadata.get("subject", "")
    content = (
        f"视频摘要索引：本教学视频主题是 {topic}。"
        f"{f'学科是 {subject}。' if subject else ''}"
        "本片段用于回答视频摘要、主要内容、知识点总结、课程概括、复习问题和学习提纲。"
        f"视频转写内容：{doc.page_content[:1600]}"
    )
    return Document(page_content=content, metadata=metadata)


def split_documents(docs: list[Document]) -> list[Document]:
    """统一切片入口：Excel 走按行分组，其余走递归字符切分。"""
    excel_docs = [d for d in docs if d.metadata.get("type") == "excel"]
    media_docs = [d for d in docs if d.metadata.get("type") == "media"]
    normal_docs = [d for d in docs if d.metadata.get("type") not in {"excel", "media"}]

    chunks: list[Document] = []
    if normal_docs:
        chunks.extend(_text_splitter.split_documents(normal_docs))
    if media_docs:
        chunks.extend(_media_overview(doc) for doc in media_docs)
        media_chunks = _media_text_splitter.split_documents(media_docs)
        for chunk in media_chunks:
            chunk.metadata["chunk_kind"] = "media_detail"
        chunks.extend(media_chunks)
    for doc in excel_docs:
        chunks.extend(_split_excel(doc))

    chunks = [enrich_chunk(chunk) for chunk in chunks]

    print(f"切片完成: {len(docs)} 个文档 -> {len(chunks)} 个切片"
          f"（其中 Excel 表格切片 {sum(1 for c in chunks if c.metadata.get('type') == 'excel')} 个）")
    return chunks
