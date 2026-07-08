import loaders
import transcribe


def test_media_loader_adds_teaching_video_metadata(monkeypatch, tmp_path):
    pending_file = tmp_path / "pending_terms.json"
    video_path = tmp_path / "乐乐课堂：中考复习初中力学最难点浮力.mp4"
    video_path.write_bytes(b"fake media bytes")
    monkeypatch.setenv("ASR_PENDING_TERMS_FILE", str(pending_file))
    monkeypatch.setattr(
        transcribe,
        "transcribe",
        lambda _path, extra_terms=None: "浮力是液体对物体向上的托力。",
    )

    docs = loaders.load_document(str(video_path))

    assert docs[0].metadata["resource_type"] == "教学视频"
    assert docs[0].metadata["subject"] == "物理"
    assert docs[0].metadata["topic"] == "浮力"
