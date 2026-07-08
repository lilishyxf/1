from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from langchain_core.documents import Document

_WS = re.compile(r"\s+")
_LEADING_REGION = re.compile(r"^【[^】]+】")
_VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".flv", ".wmv", ".webm"}
_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac", ".ogg"}


def compact_text(text: str) -> str:
    """Normalize text for hashing and lightweight duplicate detection."""
    return _WS.sub("", text or "").strip().lower()


def stable_hash(text: str, prefix: str = "") -> str:
    digest = hashlib.sha256(compact_text(text).encode("utf-8")).hexdigest()
    return f"{prefix}{digest}" if prefix else digest


def source_family(source: str) -> str:
    """Group renamed copies and alternate formats of the same source file."""
    stem = Path(source or "").stem
    stem = _LEADING_REGION.sub("", stem)
    stem = re.sub(r"[\s_]+", "", stem)
    return stem.lower()


def extract_source_metadata(source: str) -> dict[str, Any]:
    text = source or ""
    lower_text = text.lower()
    suffix = Path(text).suffix.lower()
    meta: dict[str, Any] = {
        "source_family": source_family(text),
    }

    if suffix in _VIDEO_EXTS:
        meta["resource_type"] = "教学视频"
    elif suffix in _AUDIO_EXTS:
        meta["resource_type"] = "教学音频"

    english_type = _infer_english_resource_type(lower_text)
    if english_type:
        meta["resource_type"] = english_type

    year_match = re.search(r"(20\d{2})年?", text)
    if year_match:
        meta["year"] = year_match.group(1)

    for subject in ("语文", "数学", "英语", "物理", "化学", "生物", "历史", "地理", "政治"):
        if subject in text:
            meta["subject"] = subject
            break

    if "subject" not in meta:
        if any(term in lower_text for term in ("physics", "buoyancy")) or any(
            term in text for term in ("力学", "浮力", "热机", "电路", "电学")
        ):
            meta["subject"] = "物理"
        elif "chemistry" in lower_text or "化学" in text:
            meta["subject"] = "化学"
        elif "biology" in lower_text or "生物" in text:
            meta["subject"] = "生物"

    topic = _infer_topic(text, lower_text)
    if topic:
        meta["topic"] = topic

    course = _infer_course(text, lower_text)
    if course:
        meta["course"] = course
    if "level" not in meta:
        level = _infer_level(text, lower_text, meta)
        if level:
            meta["level"] = level

    volume_patterns = [
        ("全国一卷", r"全国[一1ⅠI]卷"),
        ("全国二卷", r"全国[二2ⅡII]卷"),
        ("全国三卷", r"全国[三3ⅢIII]卷"),
        ("新高考一卷", r"新高考[一1ⅠI]卷"),
        ("新高考二卷", r"新高考[二2ⅡII]卷"),
    ]
    for value, pattern in volume_patterns:
        if re.search(pattern, text, flags=re.IGNORECASE):
            meta["exam_volume"] = value
            break

    region_match = re.match(r"【([^】]+)】", text)
    if region_match:
        meta["region"] = region_match.group(1)

    return {k: v for k, v in meta.items() if v}


def _infer_topic(text: str, lower_text: str) -> str | None:
    topic_aliases = [
        ("浮力", ("浮力", "buoyancy")),
        ("热机效率", ("热机效率", "热机", "heat engine")),
        ("家庭电路", ("家庭电路", "生活用电", "circuit")),
        ("什么是化学", ("什么是化学", "chemistry")),
        ("Transformer", ("transformer", "attention")),
        ("RAG", ("retrieval augmented generation", "rag")),
        ("Gradient Descent", ("gradient descent", "gradient_descent")),
        ("Cooling Capacity", ("cooling capacity", "cooling_capacity", "air conditioning cooling", "air_conditioning")),
        ("Nozzle Characteristics", ("nozzle characteristics", "nozzle_characteristics", "nozzle")),
        ("Neural Networks", ("neural network", "neural networks")),
        ("Machine Learning", ("machine learning",)),
    ]
    for topic, aliases in topic_aliases:
        if any(alias in text or alias in lower_text for alias in aliases):
            return topic
    return None


def _infer_english_resource_type(lower_text: str) -> str | None:
    if any(term in lower_text for term in ("test report", "test_report", "lab report", "lab_report", "experimental report", "experimental_report")):
        return "lab_report"
    if any(term in lower_text for term in ("experimental handbook", "experimental_handbook", "lab handbook", "lab_handbook", "laboratory manual", "laboratory_manual", "instruction guide", "instruction_guide")):
        return "lab_handbook"
    if any(term in lower_text for term in ("paper", "research", "abstract", "arxiv", "proceedings")):
        return "paper"
    if any(term in lower_text for term in ("lecture", "handout", "note", "slides")):
        return "lecture_note"
    if any(term in lower_text for term in ("textbook", "chapter")):
        return "textbook"
    if "syllabus" in lower_text:
        return "syllabus"
    return None


def _infer_course(text: str, lower_text: str) -> str | None:
    if any(term in lower_text for term in ("cooling capacity", "cooling_capacity", "air conditioning", "air_conditioning", "hvac", "refrigeration")):
        return "HVAC"
    if any(term in lower_text for term in ("nozzle", "flow rate", "fluid mechanics")):
        return "Fluid Mechanics"
    if any(term in lower_text for term in ("machine learning", "machine_learning", "transformer", "gradient descent", "gradient_descent", "neural")):
        return "Machine Learning"
    if any(term in lower_text for term in ("computer science", "algorithm", "data structure")):
        return "Computer Science"
    if "physics" in lower_text or "物理" in text:
        return "Physics"
    if "chemistry" in lower_text or "化学" in text:
        return "Chemistry"
    return None


def _infer_level(text: str, lower_text: str, meta: dict[str, Any]) -> str | None:
    if meta.get("resource_type") in {"paper", "lecture_note", "textbook", "syllabus", "lab_report", "lab_handbook"}:
        return "higher_ed"
    if any(term in lower_text for term in ("university", "college", "undergraduate", "graduate")):
        return "higher_ed"
    if any(term in text for term in ("高考", "中考", "高中", "初中")) or any(
        term in lower_text for term in ("middle school", "high school", "secondary")
    ):
        return "secondary"
    return None


def detect_language(text: str) -> str:
    sample = text[:4000]
    cjk_count = len(re.findall(r"[\u4e00-\u9fff]", sample))
    ascii_word_chars = len(re.findall(r"[A-Za-z]", sample))
    if cjk_count and ascii_word_chars:
        ratio = ascii_word_chars / max(cjk_count, 1)
        if ratio > 2.0:
            return "mixed_en_dominant"
        if ratio < 0.5:
            return "mixed_zh_dominant"
        return "mixed"
    if ascii_word_chars:
        return "en"
    if cjk_count:
        return "zh"
    return "unknown"


def build_retrieval_aliases(metadata: dict[str, Any], source: str, content: str) -> str:
    """Generate compact bilingual aliases that help retrieval bridge vocabulary gaps."""
    text = f"{source}\n{content or ''}"
    lower_text = text.lower().replace("_", " ").replace("-", " ")
    aliases: list[str] = []

    def add(*terms: str) -> None:
        for term in terms:
            cleaned = term.strip()
            if cleaned and cleaned not in aliases:
                aliases.append(cleaned)

    resource_type = metadata.get("resource_type")
    if resource_type == "lab_report":
        add("\u5b9e\u9a8c\u62a5\u544a", "\u6d4b\u8bd5\u62a5\u544a", "\u5b9e\u9a8c\u6b65\u9aa4", "\u5b9e\u9a8c\u7ed3\u8bba", "lab report", "test report", "experiment steps")
    elif resource_type == "lab_handbook":
        add("\u5b9e\u9a8c\u6307\u5bfc\u4e66", "\u5b9e\u9a8c\u76ee\u7684", "\u5b9e\u9a8c\u6b65\u9aa4", "\u6d4b\u91cf\u53c2\u6570", "lab handbook", "experimental handbook", "measurement parameters")
    elif resource_type == "paper":
        add("\u82f1\u6587\u8bba\u6587", "\u7814\u7a76\u95ee\u9898", "\u7814\u7a76\u65b9\u6cd5", "\u7814\u7a76\u7ed3\u8bba", "paper", "research problem", "method", "conclusion")
    elif resource_type == "lecture_note":
        add("\u82f1\u6587\u8bb2\u4e49", "\u8bfe\u7a0b\u8bb2\u4e49", "\u8ba8\u8bba\u9898", "lecture note", "handout", "discussion questions")

    for key in ("course", "topic"):
        value = metadata.get(key)
        if value:
            add(str(value))

    if any(term in lower_text for term in ("cooling capacity", "air conditioning", "hvac", "refrigeration")):
        add("\u5236\u51b7\u91cf", "\u7a7a\u8c03", "\u7a7a\u8c03\u5236\u51b7", "\u5236\u51b7\u6027\u80fd", "cooling capacity", "air conditioning", "HVAC")
    if any(term in lower_text for term in ("nozzle", "flow rate", "pressure", "manometer")):
        add("\u55b7\u5634", "\u55b7\u5634\u7279\u6027", "\u6d41\u91cf", "\u538b\u529b", "\u538b\u5dee", "\u6d4b\u91cf\u53c2\u6570", "nozzle characteristics", "flow rate", "pressure")
    if any(term in lower_text for term in ("gradient descent", "learning rate", "optimization")):
        add("\u68af\u5ea6\u4e0b\u964d", "\u5b66\u4e60\u7387", "\u4f18\u5316\u7b97\u6cd5", "gradient descent", "learning rate", "optimization")
    if any(term in lower_text for term in ("transformer", "attention", "retrieval augmented generation", "rag")):
        add("Transformer", "RAG", "\u6ce8\u610f\u529b", "\u68c0\u7d22\u589e\u5f3a\u751f\u6210", "attention", "retrieval augmented generation")
    if any(term in lower_text for term in ("objective", "purpose", "procedure", "steps", "parameter", "measurement")):
        add("\u5b9e\u9a8c\u76ee\u7684", "\u5b9e\u9a8c\u6b65\u9aa4", "\u5b9e\u9a8c\u8fc7\u7a0b", "\u6d4b\u91cf\u53c2\u6570", "objective", "procedure", "parameters", "measurement")

    return " ".join(aliases[:40])


def augment_document_metadata(doc: Document, source: str) -> Document:
    doc.metadata.update(extract_source_metadata(source))
    doc.metadata.setdefault("language", detect_language(f"{source}\n{doc.page_content}"))
    aliases = build_retrieval_aliases(doc.metadata, source, doc.page_content)
    if aliases:
        doc.metadata.setdefault("retrieval_aliases", aliases)
    doc.metadata.setdefault("doc_hash", stable_hash(doc.page_content, prefix="doc:"))
    return doc


def context_header(metadata: dict[str, Any]) -> str:
    parts = []
    source = metadata.get("source")
    if source:
        parts.append(f"来源={source}")
    for key, label in (
        ("resource_type", "资料类型"),
        ("language", "language"),
        ("level", "level"),
        ("course", "course"),
        ("retrieval_aliases", "\u68c0\u7d22\u522b\u540d"),
        ("year", "年份"),
        ("subject", "科目"),
        ("topic", "知识点"),
        ("exam_volume", "卷别"),
        ("region", "地区"),
        ("page", "页码"),
        ("sheet", "工作表"),
    ):
        value = metadata.get(key)
        if value:
            if key == "resource_type":
                value = _display_resource_type(str(value))
            parts.append(f"{label}={value}")
    return "资料信息：" + "；".join(parts)


def _display_resource_type(value: str) -> str:
    return {
        "teaching_video": "教学视频",
        "teaching_audio": "教学音频",
    }.get(value, value)


def enrich_chunk(chunk: Document) -> Document:
    body = chunk.page_content or ""
    metadata = dict(chunk.metadata or {})
    metadata.setdefault("chunk_hash", stable_hash(body, prefix="chunk:"))
    header = context_header(metadata)
    chunk.page_content = f"{header}\n正文：\n{body}"
    chunk.metadata = metadata
    return chunk
