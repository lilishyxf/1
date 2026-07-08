from __future__ import annotations

from collections import Counter

from src.schemas.documents import RetrievedChunk
from src.services.retrieval.bm25 import tokenize


class KeywordReranker:
    """Dependency-light reranker for small educational RAG demos.

    It promotes chunks that share more query terms while preserving the first-stage
    hybrid score as the main quality signal. A cross-encoder can replace this class
    later without changing the API surface.
    """

    def rerank(self, question: str, chunks: list[RetrievedChunk], k: int) -> list[RetrievedChunk]:
        query_terms = set(tokenize(question))
        if not query_terms or not chunks:
            return chunks[:k]

        scored = []
        for index, chunk in enumerate(chunks):
            chunk_terms = set(tokenize(chunk.content))
            metadata_terms = set(tokenize(_metadata_text(chunk)))
            content_overlap = len(query_terms & chunk_terms) / max(len(query_terms), 1)
            metadata_overlap = len(query_terms & metadata_terms) / max(len(query_terms), 1)
            source_bonus = _source_bonus(question, chunk)
            section_bonus = _section_bonus(question, chunk.content)
            media_summary_bonus = _media_summary_bonus(question, chunk)
            academic_resource_bonus = _academic_resource_bonus(question, chunk)
            rerank_score = (
                (0.65 * chunk.score)
                + (0.20 * content_overlap)
                + (0.15 * metadata_overlap)
                + source_bonus
                + section_bonus
                + media_summary_bonus
                + academic_resource_bonus
            )
            rerank_score = max(0.0, min(rerank_score, 1.0))
            metadata = {
                **chunk.metadata,
                "rerank_used": True,
                "content_overlap": round(content_overlap, 4),
                "metadata_overlap": round(metadata_overlap, 4),
                "source_bonus": round(source_bonus, 4),
                "section_bonus": round(section_bonus, 4),
                "media_summary_bonus": round(media_summary_bonus, 4),
                "academic_resource_bonus": round(academic_resource_bonus, 4),
                "rerank_score": round(rerank_score, 4),
            }
            scored.append((
                rerank_score,
                -index,
                RetrievedChunk(
                    content=chunk.content,
                    source=chunk.source,
                    score=round(rerank_score, 4),
                    page=chunk.page,
                    sheet=chunk.sheet,
                    row_range=chunk.row_range,
                    retrieval_mode=chunk.retrieval_mode,
                    metadata=metadata,
                ),
            ))

        ranked = [item for _score, _index, item in sorted(scored, reverse=True)]
        return _select_diverse(ranked, k)


def _metadata_text(chunk: RetrievedChunk) -> str:
    metadata = chunk.metadata or {}
    fields = [
        chunk.source,
        metadata.get("source_family"),
        metadata.get("year"),
        metadata.get("subject"),
        metadata.get("resource_type"),
        metadata.get("language"),
        metadata.get("level"),
        metadata.get("course"),
        metadata.get("retrieval_aliases"),
        metadata.get("topic"),
        metadata.get("chunk_kind"),
        metadata.get("exam_volume"),
        metadata.get("region"),
        metadata.get("sheet"),
    ]
    return " ".join(str(field) for field in fields if field)


def _source_bonus(question: str, chunk: RetrievedChunk) -> float:
    metadata = chunk.metadata or {}
    bonus = 0.0
    for key in ("year", "subject", "region"):
        value = metadata.get(key)
        if value and str(value) in question:
            bonus += 0.03

    requested_volume = _requested_volume(question)
    actual_volume = metadata.get("exam_volume")
    if requested_volume and actual_volume:
        bonus += 0.18 if requested_volume == actual_volume else -0.18
    elif actual_volume and str(actual_volume) in question:
        bonus += 0.12
    return bonus


def _section_bonus(question: str, content: str) -> float:
    if not any(term in question for term in ("作文", "写作题", "写作要求")):
        return 0.0

    bonus = 0.0
    writing_markers = (
        "三、作文",
        "三、写作",
        "23．阅读下面的材料，根据要求写作",
        "23.阅读下面的材料，根据要求写作",
        "以上材料引发了你怎样的联想和思考",
    )
    if any(marker in content for marker in writing_markers):
        bonus += 0.16
    if "不少于800字" in content or "不少于 800 字" in content:
        bonus += 0.04
    return bonus


def _media_summary_bonus(question: str, chunk: RetrievedChunk) -> float:
    if not any(term in question for term in ("总结", "摘要", "概括", "主要内容", "复习问题")):
        return 0.0
    metadata = chunk.metadata or {}
    if metadata.get("chunk_kind") != "media_overview":
        return 0.0
    if metadata.get("resource_type") not in {"教学视频", "教学音频", "teaching_video", "teaching_audio"}:
        return 0.0
    return 0.18


def _academic_resource_bonus(question: str, chunk: RetrievedChunk) -> float:
    metadata = chunk.metadata or {}
    q = question.lower()
    resource_type = metadata.get("resource_type")
    language = str(metadata.get("language") or "")

    bonus = 0.0
    wants_english = "\u82f1\u6587" in question or "english" in q
    if wants_english and (language == "en" or language.startswith("mixed_en")):
        bonus += 0.05

    wants_paper = any(term in question for term in ("\u8bba\u6587", "\u7814\u7a76\u95ee\u9898", "\u7ed3\u8bba")) or any(
        term in q for term in ("paper", "research problem", "abstract", "conclusion")
    )
    if wants_paper:
        bonus += 0.12 if resource_type == "paper" else -0.04

    wants_lecture = any(term in question for term in ("\u8bb2\u4e49", "\u8ba8\u8bba\u9898", "\u8bfe\u7a0b")) or any(
        term in q for term in ("lecture note", "handout", "discussion question", "classroom activity")
    )
    if wants_lecture:
        bonus += 0.14 if resource_type == "lecture_note" else -0.08

    wants_lab_report = any(term in question for term in ("\u62a5\u544a", "\u7ed3\u8bba")) or any(
        term in q for term in ("test report", "lab report", "experiment report")
    )
    if wants_lab_report:
        bonus += 0.12 if resource_type == "lab_report" else -0.04

    wants_lab_handbook = any(term in question for term in ("\u6307\u5bfc\u4e66", "\u5b9e\u9a8c\u76ee\u7684", "\u6d4b\u91cf\u53c2\u6570")) or any(
        term in q for term in ("handbook", "manual", "instruction guide", "measured parameters")
    )
    if wants_lab_handbook:
        bonus += 0.12 if resource_type == "lab_handbook" else -0.04

    return bonus


def _requested_volume(question: str) -> str | None:
    patterns = [
        ("全国一卷", ("全国一卷", "全国1卷", "全国Ⅰ卷", "全国I卷")),
        ("全国二卷", ("全国二卷", "全国2卷", "全国Ⅱ卷", "全国II卷")),
        ("全国三卷", ("全国三卷", "全国3卷", "全国Ⅲ卷", "全国III卷")),
        ("新高考一卷", ("新高考一卷", "新高考1卷", "新高考Ⅰ卷", "新高考I卷")),
        ("新高考二卷", ("新高考二卷", "新高考2卷", "新高考Ⅱ卷", "新高考II卷")),
    ]
    for value, aliases in patterns:
        if any(alias in question for alias in aliases):
            return value
    return None


def _select_diverse(chunks: list[RetrievedChunk], k: int) -> list[RetrievedChunk]:
    if k <= 0:
        return []

    families = {chunk.metadata.get("source_family") for chunk in chunks if chunk.metadata.get("source_family")}
    family_limit = 2 if len(families) > 1 else k
    family_counts: Counter[str] = Counter()
    seen_hashes: set[str] = set()
    selected: list[RetrievedChunk] = []
    deferred: list[RetrievedChunk] = []

    for chunk in chunks:
        chunk_hash = chunk.metadata.get("chunk_hash")
        if chunk_hash and chunk_hash in seen_hashes:
            continue
        family = chunk.metadata.get("source_family")
        if family and family_counts[family] >= family_limit:
            deferred.append(chunk)
            continue
        selected.append(chunk)
        if chunk_hash:
            seen_hashes.add(chunk_hash)
        if family:
            family_counts[family] += 1
        if len(selected) == k:
            return selected

    for chunk in deferred:
        chunk_hash = chunk.metadata.get("chunk_hash")
        if chunk_hash and chunk_hash in seen_hashes:
            continue
        selected.append(chunk)
        if chunk_hash:
            seen_hashes.add(chunk_hash)
        if len(selected) == k:
            break
    return selected
