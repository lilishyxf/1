import loaders
from langchain_core.documents import Document


def test_image_loader_is_used_for_picture_files(monkeypatch, tmp_path):
    image_path = tmp_path / "geometry.png"
    image_path.write_bytes(b"fake image bytes")

    def fake_load_image(path):
        assert path == str(image_path)
        return [
            Document(
                page_content="图像OCR文本：几何图，三角形 ABC。",
                metadata={"source": "geometry.png", "type": "image", "resource_type": "图像资料"},
            )
        ]

    monkeypatch.setattr(loaders, "load_image_as_document", fake_load_image)

    docs = loaders.load_document(str(image_path))

    assert len(docs) == 1
    assert docs[0].metadata["type"] == "image"
    assert docs[0].metadata["resource_type"] == "图像资料"
    assert "三角形" in docs[0].page_content
