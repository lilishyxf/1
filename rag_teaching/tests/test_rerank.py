from src.schemas.documents import RetrievedChunk
from src.services.retrieval.rerank import KeywordReranker


def test_keyword_reranker_promotes_more_query_overlap():
    chunks = [
        RetrievedChunk(
            content="This passage mentions a physical change.",
            source="a.md",
            score=0.7,
        ),
        RetrievedChunk(
            content="Sewing an apron is a physical change because matter keeps the same type.",
            source="b.md",
            score=0.65,
        ),
    ]

    reranked = KeywordReranker().rerank(
        "Why is sewing an apron a physical change?",
        chunks,
        k=2,
    )

    assert reranked[0].source == "b.md"
    assert reranked[0].metadata["rerank_used"] is True


def test_keyword_reranker_boosts_requested_exam_volume():
    chunks = [
        RetrievedChunk(
            content="三、作文 阅读下面的材料，根据要求写作。",
            source="2025年高考全国一卷语文高考真题文档版.pdf",
            score=0.9,
            metadata={"exam_volume": "全国一卷", "subject": "语文"},
        ),
        RetrievedChunk(
            content="三、写作 梦往往以一种独特的方式呈现我们的感受和期冀。",
            source="2025年高考全国二卷语文高考真题文档版.pdf",
            score=0.72,
            metadata={"exam_volume": "全国二卷", "subject": "语文"},
        ),
    ]

    reranked = KeywordReranker().rerank(
        "全国二卷语文作文题的核心材料是什么？",
        chunks,
        k=2,
    )

    assert reranked[0].source == "2025年高考全国二卷语文高考真题文档版.pdf"
    assert reranked[0].metadata["source_bonus"] > 0
    assert reranked[1].metadata["source_bonus"] < 0


def test_keyword_reranker_collapses_duplicate_chunk_hashes():
    chunks = [
        RetrievedChunk(
            content="重复的一卷作文材料",
            source="a.pdf",
            score=0.8,
            metadata={"chunk_hash": "chunk:same", "source_family": "paper-a"},
        ),
        RetrievedChunk(
            content="重复的一卷作文材料",
            source="a-copy.pdf",
            score=0.79,
            metadata={"chunk_hash": "chunk:same", "source_family": "paper-a"},
        ),
        RetrievedChunk(
            content="二卷作文材料",
            source="b.pdf",
            score=0.7,
            metadata={"chunk_hash": "chunk:b", "source_family": "paper-b"},
        ),
    ]

    reranked = KeywordReranker().rerank("作文材料", chunks, k=3)

    assert [chunk.source for chunk in reranked] == ["a.pdf", "b.pdf"]


def test_keyword_reranker_prefers_writing_prompt_section():
    chunks = [
        RetrievedChunk(
            content="本题考查学生归纳内容要点，概括中心意思的能力。",
            source="paper.pdf",
            score=0.82,
            metadata={"exam_volume": "全国二卷"},
        ),
        RetrievedChunk(
            content="三、写作（60分） 23．阅读下面的材料，根据要求写作。梦往往以一种独特的方式呈现我们的感受和期冀。不少于800字。",
            source="paper.pdf",
            score=0.74,
            metadata={"exam_volume": "全国二卷"},
        ),
    ]

    reranked = KeywordReranker().rerank("全国二卷作文题的核心材料或写作要求是什么？", chunks, k=2)

    assert reranked[0].content.startswith("三、写作")
    assert reranked[0].metadata["section_bonus"] > 0


def test_keyword_reranker_prefers_media_overview_for_summary_questions():
    chunks = [
        RetrievedChunk(
            content="浮力是液体对物体的向上托力。",
            source="buoyancy.mp4",
            score=0.62,
            metadata={"resource_type": "教学视频", "topic": "浮力", "chunk_kind": "media_detail"},
        ),
        RetrievedChunk(
            content="视频摘要索引：本教学视频用于回答主要内容、知识点总结、复习问题。主题：浮力。",
            source="buoyancy.mp4",
            score=0.52,
            metadata={"resource_type": "教学视频", "topic": "浮力", "chunk_kind": "media_overview"},
        ),
    ]

    reranked = KeywordReranker().rerank("请总结浮力视频的主要内容，并列出三个复习问题。", chunks, k=2)

    assert reranked[0].metadata["chunk_kind"] == "media_overview"
    assert reranked[0].metadata["media_summary_bonus"] > 0


def test_keyword_reranker_prefers_lecture_notes_for_discussion_questions():
    chunks = [
        RetrievedChunk(
            content="This paper studies Transformer RAG for factual answering.",
            source="paper.pdf",
            score=0.58,
            metadata={"resource_type": "paper", "language": "en", "course": "Machine Learning"},
        ),
        RetrievedChunk(
            content="This lecture note explains gradient descent and suggests classroom discussion questions.",
            source="lecture.docx",
            score=0.50,
            metadata={"resource_type": "lecture_note", "language": "en", "course": "Machine Learning"},
        ),
    ]

    reranked = KeywordReranker().rerank(
        "Generate three discussion questions based on this lecture note.",
        chunks,
        k=2,
    )

    assert reranked[0].source == "lecture.docx"
    assert reranked[0].metadata["academic_resource_bonus"] > 0


def test_keyword_reranker_prefers_lab_handbook_for_measurement_questions():
    chunks = [
        RetrievedChunk(
            content="A chemistry video summary mentions an experiment and classroom questions.",
            source="chemistry.mp4",
            score=0.55,
            metadata={"resource_type": "教学视频", "language": "zh"},
        ),
        RetrievedChunk(
            content="The handbook describes nozzle characteristics testing, flow rate, pressure, and measured parameters.",
            source="nozzle.pdf",
            score=0.46,
            metadata={"resource_type": "lab_handbook", "language": "en", "course": "Fluid Mechanics"},
        ),
    ]

    reranked = KeywordReranker().rerank(
        "\u55b7\u5634\u7279\u6027\u6d4b\u8bd5\u6307\u5bfc\u4e66\u91cc\u7684\u5b9e\u9a8c\u76ee\u7684\u548c\u6d4b\u91cf\u53c2\u6570\u662f\u4ec0\u4e48\uff1f "
        "nozzle handbook measured parameters",
        chunks,
        k=2,
    )

    assert reranked[0].source == "nozzle.pdf"
    assert reranked[0].metadata["academic_resource_bonus"] > 0
