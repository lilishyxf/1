try:
    from langchain_core.documents import Document
except ImportError:
    class Document:
        def __init__(self, page_content, metadata):
            self.page_content = page_content
            self.metadata = metadata

from metadata_utils import augment_document_metadata
from splitter import split_documents


def test_splitter_adds_source_context_and_chunk_hash():
    doc = Document(
        page_content="这是一段用于检索的语文作文材料。它需要保留来源上下文。",
        metadata={"source": "2025年高考全国二卷语文高考真题文档版.pdf", "type": "pdf", "page": 3},
    )
    augment_document_metadata(doc, doc.metadata["source"])

    chunks = split_documents([doc])

    assert chunks
    assert chunks[0].page_content.startswith("资料信息：")
    assert "卷别=全国二卷" in chunks[0].page_content
    assert chunks[0].metadata["chunk_hash"].startswith("chunk:")
    assert chunks[0].metadata["source_family"] == "2025年高考全国二卷语文高考真题文档版"


def test_splitter_uses_smaller_chunks_for_media():
    text = "。".join(f"浮力复习要点{i}：物体受重力和浮力共同作用" for i in range(30))
    doc = Document(
        page_content=text,
        metadata={
            "source": "buoyancy_physics_lesson.mp4",
            "type": "media",
            "resource_type": "teaching_video",
            "subject": "物理",
            "topic": "浮力",
        },
    )

    chunks = split_documents([doc])
    detail_chunks = [chunk for chunk in chunks if chunk.metadata.get("chunk_kind") == "media_detail"]

    assert len(chunks) >= 4
    assert all(len(chunk.page_content) < 520 for chunk in detail_chunks)
    assert all(chunk.metadata["type"] == "media" for chunk in detail_chunks)
    assert "资料类型=教学视频" in detail_chunks[0].page_content
    assert "知识点=浮力" in detail_chunks[0].page_content


def test_splitter_adds_media_overview_chunk_for_summary_queries():
    doc = Document(
        page_content="化学研究物质的组成、结构、性质和变化规律。金刚石和石墨都是碳。",
        metadata={
            "source": "chemistry_lesson.mp4",
            "type": "media",
            "resource_type": "教学视频",
            "subject": "化学",
            "topic": "什么是化学",
        },
    )

    chunks = split_documents([doc])
    overview = chunks[0]

    assert overview.metadata["chunk_kind"] == "media_overview"
    assert "视频摘要索引" in overview.page_content
    assert "主要内容" in overview.page_content
    assert "复习问题" in overview.page_content
