import os
import sys
import types
from pathlib import Path

import pytest

from visual_extraction import VisualExtractionError, _configure_visual_cache, _ocr_with_paddleocr, load_image_as_document


def _make_image(path: Path) -> None:
    try:
        from PIL import Image
    except ImportError:
        pytest.skip("Pillow is not installed")
    image = Image.new("RGB", (120, 80), "white")
    image.save(path)


def test_image_ocr_becomes_searchable_document(tmp_path):
    image_path = tmp_path / "geometry_triangle.png"
    _make_image(image_path)

    docs = load_image_as_document(
        str(image_path),
        ocr_reader=lambda path: "几何图：三角形 ABC，标注角 A 和边 BC。",
    )

    assert len(docs) == 1
    doc = docs[0]
    assert "图像OCR文本" in doc.page_content
    assert "三角形 ABC" in doc.page_content
    assert doc.metadata["type"] == "image"
    assert doc.metadata["resource_type"] == "图像资料"
    assert doc.metadata["image_index"] == 1
    assert doc.metadata["ocr_text"].startswith("几何图")
    assert doc.metadata["image_width"] == 120
    assert doc.metadata["image_height"] == 80


def test_image_without_ocr_engine_reports_clear_error(tmp_path):
    image_path = tmp_path / "scan.png"
    _make_image(image_path)

    with pytest.raises(VisualExtractionError) as exc:
        load_image_as_document(str(image_path), ocr_reader=lambda path: "")

    message = str(exc.value)
    assert "OCR" in message
    assert "pytesseract" in message
    assert "PaddleOCR" in message


def test_visual_cache_overrides_user_cache(monkeypatch):
    monkeypatch.setenv("HOME", "C:\\Users\\someone")
    monkeypatch.setenv("USERPROFILE", "C:\\Users\\someone")
    monkeypatch.setenv("PADDLE_HOME", "C:\\Users\\someone\\.cache\\paddle")
    monkeypatch.setenv("PADDLE_PDX_CACHE_HOME", "C:\\Users\\someone\\.paddlex")

    _configure_visual_cache()

    assert "rag_teaching" in Path(__file__).resolve().parents[1].as_posix()
    assert "rag_teaching" in Path(os.environ["HOME"]).as_posix()
    assert "rag_teaching" in Path(os.environ["USERPROFILE"]).as_posix()
    assert "rag_teaching" in Path(os.environ["PADDLE_HOME"]).as_posix()
    assert "rag_teaching" in Path(os.environ["PADDLE_PDX_CACHE_HOME"]).as_posix()
    assert os.environ["PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT"] == "False"


def test_paddleocr_restores_user_home(monkeypatch):
    class FakePaddleOCR:
        def __init__(self, **kwargs):
            pass

        def predict(self, path):
            return [{"rec_texts": ["OCR ok"]}]

    fake_module = types.SimpleNamespace(PaddleOCR=FakePaddleOCR)
    monkeypatch.setitem(sys.modules, "paddleocr", fake_module)
    monkeypatch.setenv("HOME", "C:\\Users\\teacher")
    monkeypatch.setenv("USERPROFILE", "C:\\Users\\teacher")

    text = _ocr_with_paddleocr("fake.png")

    assert text == "OCR ok"
    assert os.environ["HOME"] == "C:\\Users\\teacher"
    assert os.environ["USERPROFILE"] == "C:\\Users\\teacher"
