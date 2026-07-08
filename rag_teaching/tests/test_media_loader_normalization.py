import json

import loaders
import transcribe
from langchain_core.documents import Document


def test_media_loader_normalizes_asr_text_and_preserves_raw(monkeypatch, tmp_path):
    video_path = tmp_path / "lesson.mp4"
    pending_file = tmp_path / "pending_terms.json"
    video_path.write_bytes(b"fake media bytes")
    monkeypatch.setenv("ASR_PENDING_TERMS_FILE", str(pending_file))
    monkeypatch.setattr(
        transcribe,
        "transcribe",
        lambda _path, extra_terms=None: "AZN可以根据本地知识库搜索Transformer图片。",
    )

    docs = loaders.load_document(str(video_path))

    assert len(docs) == 1
    doc = docs[0]
    assert doc.page_content == "Agent可以根据本地知识库搜索Transformer图片。"
    assert doc.metadata["raw_text"] == "AZN可以根据本地知识库搜索Transformer图片。"
    assert json.loads(doc.metadata["asr_corrections"]) == [
        {"original": "AZN", "normalized": "Agent", "count": 1, "confidence": 0.9}
    ]
    assert doc.metadata["asr_quality"] == "medium"
    assert json.loads(doc.metadata["asr_suggestions"]) == [
        {
            "original": "AZN",
            "candidate": "Agent",
            "count": 1,
            "confidence": 0.9,
            "status": "pending_review",
            "source": "profile_correction",
            "reason": "applied_asr_normalization",
        }
    ]


def test_media_loader_records_pending_asr_suggestions(monkeypatch, tmp_path):
    pending_file = tmp_path / "pending_terms.json"
    video_path = tmp_path / "什么是化学.mp4"
    video_path.write_bytes(b"fake media bytes")
    monkeypatch.setenv("ASR_PENDING_TERMS_FILE", str(pending_file))
    monkeypatch.setattr(
        transcribe,
        "transcribe",
        lambda _path, extra_terms=None: "话学研究物质的性知。",
    )

    docs = loaders.load_document(str(video_path))
    data = json.loads(pending_file.read_text(encoding="utf-8"))

    assert docs[0].page_content == "化学研究物质的性质。"
    assert any(item["original"] == "话学" and item["candidate"] == "化学" for item in data["items"])
    assert any(item["original"] == "性知" and item["candidate"] == "性质" for item in data["items"])


def test_load_path_passes_directory_course_context_to_media_transcribe(monkeypatch, tmp_path):
    video_path = tmp_path / "热机效率.mp4"
    guide_path = tmp_path / "柴油机效率导学案.md"
    pending_file = tmp_path / "pending_terms.json"
    video_path.write_bytes(b"fake media bytes")
    guide_path.write_text("完全燃烧与热值", encoding="utf-8")
    monkeypatch.setenv("ASR_PENDING_TERMS_FILE", str(pending_file))

    seen = {}

    def fake_transcribe(path, extra_terms=None):
        seen["path"] = path
        seen["extra_terms"] = list(extra_terms or [])
        return "气油机和茶油机效率不同。"

    monkeypatch.setattr(transcribe, "transcribe", fake_transcribe)

    docs = loaders.load_path(str(tmp_path))

    assert any(doc.metadata["type"] == "media" for doc in docs)
    assert seen["path"] == str(video_path)
    assert "热机效率" in seen["extra_terms"]
    assert "柴油机" in seen["extra_terms"]
    assert "完全燃烧" in seen["extra_terms"]
