from __future__ import annotations

import os
import tempfile
from collections.abc import Callable
from pathlib import Path
from threading import RLock
from typing import Any

from langchain_core.documents import Document

OCRReader = Callable[[str], str]

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
_paddleocr_reader: Any | None = None
_paddleocr_lock = RLock()


class VisualExtractionError(Exception):
    """Raised when a visual file cannot be converted into searchable text."""


def load_image_as_document(path: str, ocr_reader: OCRReader | None = None) -> list[Document]:
    image_info = _inspect_image(path)
    text = (ocr_reader or _default_ocr)(path)
    ocr_text = _clean_ocr_text(text)
    if not ocr_text:
        raise VisualExtractionError(
            "图像文件没有提取到可检索文字。当前需要可用 OCR 引擎，例如 pytesseract、PaddleOCR 或 EasyOCR；"
            "后续也可以接 GOT-OCR/Qwen-VL 生成 image_summary 后入库。"
        )

    summary = _image_summary(path, image_info, ocr_text)
    return [
        Document(
            page_content=f"图像资料摘要：{summary}\n图像OCR文本：\n{ocr_text}",
            metadata={
                "source": os.path.basename(path),
                "type": "image",
                "resource_type": "图像资料",
                "image_index": 1,
                "image_width": image_info["width"],
                "image_height": image_info["height"],
                "image_mode": image_info["mode"],
                "ocr_text": ocr_text,
                "image_summary": summary,
            },
        )
    ]


def load_pdf_pages_as_image_documents(path: str, ocr_reader: OCRReader | None = None) -> list[Document]:
    try:
        from pdf2image import convert_from_path
    except ImportError as exc:
        raise VisualExtractionError("扫描版 PDF 需要 pdf2image 才能渲染页面图片。") from exc

    try:
        pages = convert_from_path(path, dpi=180)
    except Exception as exc:
        raise VisualExtractionError(f"扫描版 PDF 页面渲染失败: {path}\n{exc}") from exc

    docs: list[Document] = []
    with tempfile.TemporaryDirectory(prefix="rag_pdf_ocr_") as temp_dir:
        for index, page in enumerate(pages, 1):
            image_path = os.path.join(temp_dir, f"page_{index}.png")
            page.save(image_path)
            try:
                page_docs = load_image_as_document(image_path, ocr_reader=ocr_reader)
            except VisualExtractionError:
                continue
            for doc in page_docs:
                doc.metadata.update({
                    "source": os.path.basename(path),
                    "type": "pdf_image",
                    "resource_type": "扫描页图像",
                    "page": index,
                    "image_index": index,
                })
                doc.page_content = f"扫描PDF第{index}页\n{doc.page_content}"
                docs.append(doc)

    if not docs:
        raise VisualExtractionError(
            "扫描版 PDF 未能提取到 OCR 文本。请安装 pytesseract、PaddleOCR、EasyOCR，"
            "或接入 GOT-OCR/Qwen-VL 后重试。"
        )
    return docs


def _inspect_image(path: str) -> dict[str, int | str]:
    try:
        from PIL import Image
    except ImportError as exc:
        raise VisualExtractionError("图像解析需要 Pillow。") from exc

    try:
        with Image.open(path) as image:
            width, height = image.size
            mode = image.mode
    except Exception as exc:
        raise VisualExtractionError(f"图像文件无法打开: {path}\n{exc}") from exc

    return {"width": width, "height": height, "mode": mode}


def _default_ocr(path: str) -> str:
    for reader in (_ocr_with_pytesseract, _ocr_with_paddleocr, _ocr_with_easyocr):
        try:
            text = reader(path)
        except Exception:
            text = ""
        if text and text.strip():
            return text
    return ""


def _ocr_with_pytesseract(path: str) -> str:
    import pytesseract
    from PIL import Image

    with Image.open(path) as image:
        try:
            return pytesseract.image_to_string(image, lang="chi_sim+eng")
        except Exception:
            return pytesseract.image_to_string(image)


def _ocr_with_paddleocr(path: str) -> str:
    original_env = {key: os.environ.get(key) for key in ("HOME", "USERPROFILE")}
    _configure_visual_cache()
    try:
        ocr = _get_paddleocr_reader()
        if hasattr(ocr, "predict"):
            result = ocr.predict(path)
        else:
            result = ocr.ocr(path)
        return "\n".join(_collect_ocr_text(result))
    finally:
        for key, value in original_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _get_paddleocr_reader() -> Any:
    global _paddleocr_reader
    if _paddleocr_reader is None:
        with _paddleocr_lock:
            if _paddleocr_reader is None:
                from paddleocr import PaddleOCR

                _paddleocr_reader = PaddleOCR(lang="ch", use_textline_orientation=True)
    return _paddleocr_reader


def _ocr_with_easyocr(path: str) -> str:
    import easyocr

    reader = easyocr.Reader(["ch_sim", "en"], gpu=False)
    result = reader.readtext(path, detail=0)
    return "\n".join(str(item) for item in result)


def _configure_visual_cache() -> None:
    root = Path(__file__).resolve().parent / "data"
    ocr_home = root / "ocr_home"
    paddlex_home = root / "paddlex_cache"
    ocr_home.mkdir(parents=True, exist_ok=True)
    paddlex_home.mkdir(parents=True, exist_ok=True)
    os.environ["HOME"] = str(ocr_home)
    os.environ["USERPROFILE"] = str(ocr_home)
    os.environ["PADDLE_HOME"] = str(ocr_home / ".cache" / "paddle")
    os.environ["PADDLE_PDX_CACHE_HOME"] = str(paddlex_home)
    os.environ["PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT"] = "False"


def _collect_ocr_text(result: Any) -> list[str]:
    lines: list[str] = []
    if result is None:
        return lines
    if isinstance(result, str):
        return [result] if result.strip() else []
    if isinstance(result, dict):
        for key in ("rec_texts", "texts", "text", "ocr_text", "label"):
            value = result.get(key)
            if isinstance(value, list):
                lines.extend(str(item) for item in value if str(item).strip())
            elif isinstance(value, str) and value.strip():
                lines.append(value)
        for value in result.values():
            if isinstance(value, (list, tuple, dict)):
                lines.extend(_collect_ocr_text(value))
        return list(dict.fromkeys(lines))
    if isinstance(result, (list, tuple)):
        # Old PaddleOCR format: [[box, (text, score)], ...]
        if len(result) >= 2 and isinstance(result[1], (list, tuple)) and result[1]:
            candidate = result[1][0]
            if isinstance(candidate, str) and candidate.strip():
                lines.append(candidate)
        for item in result:
            lines.extend(_collect_ocr_text(item))
        return list(dict.fromkeys(lines))
    if hasattr(result, "json"):
        try:
            lines.extend(_collect_ocr_text(result.json))
        except Exception:
            pass
    if hasattr(result, "to_dict"):
        try:
            lines.extend(_collect_ocr_text(result.to_dict()))
        except Exception:
            pass
    return list(dict.fromkeys(lines))


def _clean_ocr_text(text: str) -> str:
    lines = [line.strip() for line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return "\n".join(line for line in lines if line).strip()


def _image_summary(path: str, image_info: dict[str, int | str], ocr_text: str) -> str:
    name = Path(path).name
    excerpt = " ".join(ocr_text.split())[:160]
    return (
        f"{name}，尺寸 {image_info['width']}x{image_info['height']}，"
        f"已提取 OCR 文本，可用于检索图片题、扫描页、图表文字。文本摘要：{excerpt}"
    )
