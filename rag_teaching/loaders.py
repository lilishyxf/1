"""
文档加载模块：pdf / docx / xlsx / txt / md 四类格式，按扩展名自动分发。

统一入口：
    load_document(path)  加载单个文件 -> list[Document]
    load_path(path)      加载文件或整个目录（递归）-> list[Document]

所有加载失败都会抛出 DocumentLoadError，带有面向使用者的中文提示。
"""

import os
import re
from pathlib import Path

from langchain_core.documents import Document

import converters
from metadata_utils import augment_document_metadata
from visual_extraction import IMAGE_EXTS, VisualExtractionError, load_image_as_document, load_pdf_pages_as_image_documents


class DocumentLoadError(Exception):
    """文档加载失败（格式不支持 / 文件损坏 / 扫描件无文字等）"""


# ---------------------------------------------------------------- 文本清洗

_CJK = r"一-鿿"  # 中日韩统一表意文字（常用中文）


def clean_text(text: str, level: str = "basic") -> str:
    """
    统一文本清洗。level 决定力度：
      none       仅统一换行符，几乎不动（适合 txt/md，保留原排版结构）
      basic      压缩多余空行、去行尾空白（适合 docx，表格拆平后空行多）
      aggressive basic + 去中文字间空格 + 合并被排版拆断的中文句子
                 （适合 pdf/pptx，这类提取常有「氦 原 子 核」和满屏换行）
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if level == "none":
        return text.strip()

    if level == "aggressive":
        # 去掉中文字符之间的空格：「氦 原 子 核」-> 「氦原子核」
        text = re.sub(rf"(?<=[{_CJK}])[ \t]+(?=[{_CJK}])", "", text)
        # 合并被排版硬拆的中文句子：行末是中文/逗号顿号等（非句末标点）且下一行是中文时，去掉换行
        text = re.sub(rf"(?<=[{_CJK}，、；：])\n(?=[{_CJK}])", "", text)

    # basic：每行去尾部空白，多个连续空行压成最多一个空行（保留段落分隔）
    lines = [ln.rstrip() for ln in text.split("\n")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ---------------------------------------------------------------- PDF

def _load_pdf(path: str) -> list[Document]:
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise DocumentLoadError("缺少依赖 pypdf，请先 pip install pypdf") from e

    try:
        reader = PdfReader(path)
    except Exception as e:
        raise DocumentLoadError(f"PDF 文件无法打开（可能已损坏或被加密）: {path}\n原始错误: {e}") from e

    docs = []
    for i, page in enumerate(reader.pages):
        text = clean_text(page.extract_text() or "", level="aggressive")
        if text:
            docs.append(Document(
                page_content=text,
                metadata={"source": os.path.basename(path), "page": i + 1, "type": "pdf"},
            ))

    if not docs:
        try:
            return load_pdf_pages_as_image_documents(path)
        except VisualExtractionError as e:
            raise DocumentLoadError(
                f"PDF 中提取不到任何文字，且扫描页 OCR 未成功: {path}\n{e}"
            ) from e

    if not docs:
        raise DocumentLoadError(
            f"PDF 中提取不到任何文字: {path}\n"
            f"该文件很可能是【扫描件/纯图片 PDF】，需要先做 OCR（如用 PaddleOCR、"
            f"腾讯/百度 OCR 接口）转成文字后再导入。"
        )
    return docs


# ---------------------------------------------------------------- Word

def _load_docx(path: str) -> list[Document]:
    try:
        import docx2txt
    except ImportError as e:
        raise DocumentLoadError("缺少依赖 docx2txt，请先 pip install docx2txt") from e

    try:
        text = clean_text(docx2txt.process(path) or "", level="basic")
    except Exception as e:
        raise DocumentLoadError(
            f"Word 文件解析失败: {path}\n"
            f"注意：只支持 .docx，老版 .doc 请先用 Word 另存为 .docx。\n原始错误: {e}"
        ) from e

    if not text:
        raise DocumentLoadError(f"Word 文件内容为空（或全是图片，无可提取文字）: {path}")

    return [Document(
        page_content=text,
        metadata={"source": os.path.basename(path), "type": "docx"},
    )]


# ---------------------------------------------------------------- Excel

def _load_excel(path: str) -> list[Document]:
    """
    用 pandas 逐个工作表读取。每个工作表生成一个 Document：
    - 每一行序列化为「表头1: 值1 | 表头2: 值2」的形式，一行一条，
      这样即使后续被切开，每行数据也自带表头语义；
    - 表头整体存进 metadata，splitter 会在每个切片前面补上
      「文件/工作表/表头」的上下文说明。
    """
    try:
        import pandas as pd
    except ImportError as e:
        raise DocumentLoadError("缺少依赖 pandas / openpyxl，请先 pip install pandas openpyxl") from e

    try:
        sheets = pd.read_excel(path, sheet_name=None)  # None -> 读取所有工作表
    except Exception as e:
        raise DocumentLoadError(f"Excel 文件读取失败（可能已损坏或格式不受支持）: {path}\n原始错误: {e}") from e

    docs = []
    for sheet_name, df in sheets.items():
        if df.empty:
            continue
        df = df.fillna("")
        headers = [str(c) for c in df.columns]
        lines = []
        for _, row in df.iterrows():
            cells = [f"{h}: {str(v).strip()}" for h, v in zip(headers, row) if str(v).strip()]
            if cells:
                lines.append(" | ".join(cells))
        if not lines:
            continue
        docs.append(Document(
            page_content="\n".join(lines),
            metadata={
                "source": os.path.basename(path),
                "sheet": str(sheet_name),
                "header": " | ".join(headers),
                "type": "excel",
            },
        ))

    if not docs:
        raise DocumentLoadError(f"Excel 文件中没有可用数据（所有工作表为空）: {path}")
    return docs


# ---------------------------------------------------------------- txt / md

def _load_text(path: str) -> list[Document]:
    text = None
    for encoding in ("utf-8", "gbk", "utf-16"):
        try:
            with open(path, "r", encoding=encoding) as f:
                text = f.read()
            break
        except (UnicodeDecodeError, UnicodeError):
            continue
    if text is None:
        raise DocumentLoadError(f"文本文件编码识别失败（尝试过 utf-8/gbk/utf-16）: {path}")

    text = text.strip()
    if not text:
        raise DocumentLoadError(f"文本文件内容为空: {path}")

    return [Document(
        page_content=text,
        metadata={"source": os.path.basename(path), "type": "text"},
    )]


# ---------------------------------------------------------------- Image

def _load_image(path: str) -> list[Document]:
    try:
        return load_image_as_document(path)
    except VisualExtractionError as e:
        raise DocumentLoadError(f"图像资料解析失败: {path}\n{e}") from e


# ---------------------------------------------------------------- PowerPoint

def _load_pptx(path: str) -> list[Document]:
    """按幻灯片读取 .pptx，每页所有文本框拼成一个 Document，metadata 带页码。"""
    try:
        from pptx import Presentation
    except ImportError as e:
        raise DocumentLoadError("缺少依赖 python-pptx，请先 pip install python-pptx") from e

    try:
        prs = Presentation(path)
    except Exception as e:
        raise DocumentLoadError(
            f"PPT 文件解析失败: {path}\n"
            f"注意：只支持 .pptx，老版 .ppt 请先另存为 .pptx。\n原始错误: {e}"
        ) from e

    docs = []
    for i, slide in enumerate(prs.slides, 1):
        texts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    line = "".join(run.text for run in para.runs).strip()
                    if line:
                        texts.append(line)
        text = clean_text("\n".join(texts), level="aggressive")
        if text:
            docs.append(Document(
                page_content=text,
                metadata={"source": os.path.basename(path), "page": i, "type": "pptx"},
            ))

    if not docs:
        raise DocumentLoadError(
            f"PPT 中提取不到文字: {path}\n"
            f"幻灯片可能主要由图片/艺术字构成，文字在图片里的话需要先 OCR。"
        )
    return docs


# ---------------------------------------------------------------- CSV

def _load_csv(path: str) -> list[Document]:
    """CSV 当表格处理：每行序列化为「表头: 值」，保留表头，走表格切片。"""
    try:
        import pandas as pd
    except ImportError as e:
        raise DocumentLoadError("缺少依赖 pandas，请先 pip install pandas") from e

    df = None
    for enc in ("utf-8", "gbk", "utf-16"):
        try:
            df = pd.read_csv(path, encoding=enc)
            break
        except UnicodeDecodeError:
            continue
        except Exception as e:
            raise DocumentLoadError(f"CSV 读取失败: {path}\n原始错误: {e}") from e
    if df is None:
        raise DocumentLoadError(f"CSV 编码识别失败（尝试过 utf-8/gbk/utf-16）: {path}")
    if df.empty:
        raise DocumentLoadError(f"CSV 内容为空: {path}")

    df = df.fillna("")
    headers = [str(c) for c in df.columns]
    lines = []
    for _, row in df.iterrows():
        cells = [f"{h}: {str(v).strip()}" for h, v in zip(headers, row) if str(v).strip()]
        if cells:
            lines.append(" | ".join(cells))
    return [Document(
        page_content="\n".join(lines),
        metadata={
            "source": os.path.basename(path),
            "sheet": Path(path).stem,
            "header": " | ".join(headers),
            "type": "excel",   # 复用 Excel 的表格切片逻辑
        },
    )]


# ---------------------------------------------------------------- 未知格式兜底

def _load_unknown(path: str) -> list[Document]:
    """未注册的扩展名：尝试当纯文本读，是二进制则明确报不支持。"""
    ext = Path(path).suffix.lower()
    text = None
    for enc in ("utf-8", "gbk", "utf-16"):
        try:
            with open(path, "r", encoding=enc) as f:
                text = f.read()
            break
        except (UnicodeDecodeError, UnicodeError):
            continue
    if not text or not text.strip():
        raise DocumentLoadError(
            f"不支持的文件格式 '{ext}' 且无法当作文本读取: {path}\n"
            f"可直接读取的格式: {', '.join(SUPPORTED_EXTENSIONS)}"
        )
    sample = text[:2000]
    printable = sum(1 for c in sample if c.isprintable() or c in "\n\r\t ")
    if printable / max(len(sample), 1) < 0.7:
        raise DocumentLoadError(
            f"文件 '{ext}' 看起来是二进制格式，不支持直接读取: {path}\n"
            f"可直接读取的格式: {', '.join(SUPPORTED_EXTENSIONS)}"
        )
    print(f"  [提示] '{ext}' 无专用解析器，已按纯文本读取（可能有格式噪声）")
    return [Document(
        page_content=clean_text(text, level="basic"),
        metadata={"source": os.path.basename(path), "type": "text"},
    )]


# ---------------------------------------------------------------- 音频 / 视频

def _load_media(path: str, extra_terms: list[str] | None = None) -> list[Document]:
    """音频/视频：本地 Whisper 转录成文字，再当普通文本处理。"""
    from asr_normalizer import normalize_asr_text
    import transcribe
    try:
        text = transcribe.transcribe(path, extra_terms=extra_terms)
    except Exception as e:
        raise DocumentLoadError(f"音频/视频转录失败: {path}\n{e}") from e

    raw_text = clean_text(text, level="basic")
    if not raw_text:
        raise DocumentLoadError(
            f"没有从媒体文件里识别到语音: {path}\n"
            f"可能是纯音乐/无人声，或音轨为空。"
        )
    normalized = normalize_asr_text(raw_text, source_path=path, context_terms=extra_terms)
    from asr_term_governance import build_asr_suggestions, record_pending_suggestions, suggestions_json

    suggestions = build_asr_suggestions(
        raw_text=raw_text,
        normalized_text=normalized.text,
        corrections=normalized.corrections,
        source_path=path,
    )
    record_pending_suggestions(suggestions, source=os.path.basename(path))
    return [Document(
        page_content=normalized.text,
        metadata={
            "source": os.path.basename(path),
            "type": "media",
            "raw_text": raw_text,
            "asr_corrections": normalized.corrections_json,
            "asr_suggestions": suggestions_json(suggestions),
            "asr_quality": normalized.quality,
        },
    )]


_MEDIA_EXTS = [".mp3", ".wav", ".m4a", ".flac", ".aac", ".ogg",   # 音频
               ".mp4", ".mov", ".mkv", ".avi", ".flv", ".wmv", ".webm"]  # 视频


# ---------------------------------------------------------------- 统一分发入口

_LOADER_MAP = {
    ".pdf": _load_pdf,
    ".docx": _load_docx,
    ".xlsx": _load_excel,
    ".xls": _load_excel,
    ".pptx": _load_pptx,
    ".csv": _load_csv,
    ".txt": _load_text,
    ".md": _load_text,
    **{ext: _load_image for ext in IMAGE_EXTS},
    **{ext: _load_media for ext in _MEDIA_EXTS},
}

# 目录扫描时认哪些文件：专用格式 + 能自动转换的老格式
LOADABLE_EXTENSIONS = sorted(set(_LOADER_MAP) | set(converters._LEGACY_MAP))
SUPPORTED_EXTENSIONS = LOADABLE_EXTENSIONS


def load_document(path: str, extra_terms: list[str] | None = None) -> list[Document]:
    """
    加载单个文件。流程：
      老格式(.ppt/.doc/.xls) -> 自动转换成新格式 -> 按扩展名分发 -> 未知格式兜底文本读。
    无论中间怎么转换，最终 metadata['source'] 都保留【原始文件名】。
    """
    if not os.path.isfile(path):
        raise DocumentLoadError(f"文件不存在: {path}")

    original_name = os.path.basename(path)
    read_path = path

    if converters.is_legacy(path):
        try:
            read_path = converters.to_modern_format(path)
            print(f"  [转换] {original_name} 是老版格式，已自动转换后读取")
        except converters.ConversionError as e:
            raise DocumentLoadError(str(e)) from e

    ext = Path(read_path).suffix.lower()
    loader = _LOADER_MAP.get(ext, _load_unknown)
    if ext in _MEDIA_EXTS:
        docs = _load_media(read_path, extra_terms=extra_terms)
    else:
        docs = loader(read_path)

    # 转换后读到的是临时文件，把来源名改回用户看得懂的原始文件名
    for d in docs:
        d.metadata["source"] = original_name
        augment_document_metadata(d, original_name)
    return docs


def load_path(path: str) -> list[Document]:
    """
    加载文件或目录（目录会递归找所有支持的格式）。
    单个文件失败不会中断整批加载，失败信息会打印出来。
    """
    if os.path.isfile(path):
        return load_document(path)

    if not os.path.isdir(path):
        raise DocumentLoadError(f"路径不存在: {path}")

    files = [
        p for p in Path(path).rglob("*")
        if p.is_file() and p.suffix.lower() in LOADABLE_EXTENSIONS
    ]
    if not files:
        raise DocumentLoadError(
            f"目录下没有找到支持的文档: {path}\n支持的格式: {', '.join(SUPPORTED_EXTENSIONS)}"
        )

    import course_context

    course_terms = course_context.collect_course_context_terms(files)
    docs, failed = [], []
    for p in files:
        try:
            loaded = load_document(
                str(p),
                extra_terms=course_terms if p.suffix.lower() in _MEDIA_EXTS else None,
            )
            docs.extend(loaded)
            print(f"  [OK] {p.name}（{len(loaded)} 个文档片段）")
        except DocumentLoadError as e:
            failed.append(p.name)
            print(f"  [失败] {e}")

    if failed:
        print(f"\n注意：{len(failed)} 个文件加载失败: {', '.join(failed)}")
    if not docs:
        raise DocumentLoadError("所有文件都加载失败，没有可用文档。")
    return docs
