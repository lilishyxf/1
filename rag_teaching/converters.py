"""
老版 Office 格式自动转换层。

问题背景：
  .ppt / .doc / .xls 是微软 97-2003 的二进制老格式，python-pptx / docx2txt
  等纯 Python 库读不了（它们只认新版 XML 格式 .pptx/.docx/.xlsx）。
  中国教育资料里这类老文件极多，为了「扔进去就能读」，这里自动把老格式
  转成新格式再交给对应 loader。

转换手段（按可用性自动选择）：
  1. Windows + 装了 Office + pywin32：用 Office COM 接口转换，保真度最高
  2. 装了 LibreOffice（soffice）：命令行 headless 转换，跨平台
  3. 都没有：抛出清晰提示，告诉用户手动另存为新格式

转换结果缓存到系统临时目录，同一个文件不重复转换。
"""

import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

# 老格式 -> 新格式 映射
_LEGACY_MAP = {
    ".ppt": ".pptx",
    ".doc": ".docx",
    ".xls": ".xlsx",
}

# COM 的 SaveAs 目标格式码
_PPT_PPTX = 24   # ppSaveAsOpenXMLPresentation
_DOC_DOCX = 16   # wdFormatXMLDocument
_XLS_XLSX = 51   # xlOpenXMLWorkbook


class ConversionError(Exception):
    """老格式转换失败。"""


def is_legacy(path: str) -> bool:
    return Path(path).suffix.lower() in _LEGACY_MAP


def _cache_path(src: str, new_ext: str) -> str:
    """按源文件路径+修改时间算一个缓存文件名，源文件变了会重新转换。"""
    stat = os.stat(src)
    key = f"{os.path.abspath(src)}|{stat.st_mtime}|{stat.st_size}"
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()[:16]
    cache_dir = os.path.join(tempfile.gettempdir(), "rag_teaching_converted")
    os.makedirs(cache_dir, exist_ok=True)
    return os.path.join(cache_dir, f"{Path(src).stem}_{digest}{new_ext}")


# ---------------------------------------------------------------- COM (Windows+Office)

def _convert_via_com(src: str, dst: str, ext: str) -> bool:
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return False

    pythoncom.CoInitialize()
    try:
        if ext == ".ppt":
            app = win32com.client.Dispatch("PowerPoint.Application")
            try:
                pres = app.Presentations.Open(src, ReadOnly=True, WithWindow=False)
                pres.SaveAs(dst, _PPT_PPTX)
                pres.Close()
            finally:
                app.Quit()
        elif ext == ".doc":
            app = win32com.client.Dispatch("Word.Application")
            app.Visible = False
            try:
                doc = app.Documents.Open(src, ReadOnly=True)
                doc.SaveAs(dst, _DOC_DOCX)
                doc.Close()
            finally:
                app.Quit()
        elif ext == ".xls":
            app = win32com.client.Dispatch("Excel.Application")
            app.Visible = False
            app.DisplayAlerts = False
            try:
                wb = app.Workbooks.Open(src, ReadOnly=True)
                wb.SaveAs(dst, _XLS_XLSX)
                wb.Close()
            finally:
                app.Quit()
        else:
            return False
        return os.path.exists(dst)
    except Exception:
        return False


# ---------------------------------------------------------------- LibreOffice (跨平台)

def _find_soffice() -> str | None:
    for cand in (
        "soffice",
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        "/usr/bin/soffice",
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    ):
        if shutil.which(cand) or os.path.exists(cand):
            return cand
    return None


def _convert_via_libreoffice(src: str, dst: str, new_ext: str) -> bool:
    soffice = _find_soffice()
    if not soffice:
        return False
    out_dir = os.path.dirname(dst)
    fmt = new_ext.lstrip(".")
    try:
        subprocess.run(
            [soffice, "--headless", "--convert-to", fmt, "--outdir", out_dir, src],
            check=True, capture_output=True, timeout=120,
        )
    except (subprocess.SubprocessError, OSError):
        return False
    # LibreOffice 输出名 = 源文件名.new_ext，需要重命名到我们的缓存名
    produced = os.path.join(out_dir, Path(src).stem + new_ext)
    if os.path.exists(produced):
        if produced != dst:
            shutil.move(produced, dst)
        return True
    return False


# ---------------------------------------------------------------- 统一入口

def to_modern_format(path: str) -> str:
    """
    老格式转新格式，返回可被 loader 读取的文件路径。
    非老格式原样返回。转换失败抛 ConversionError（带手动方案提示）。
    """
    ext = Path(path).suffix.lower()
    if ext not in _LEGACY_MAP:
        return path

    new_ext = _LEGACY_MAP[ext]
    dst = _cache_path(path, new_ext)
    if os.path.exists(dst):
        return dst  # 命中缓存

    if _convert_via_com(os.path.abspath(path), dst, ext) or \
       _convert_via_libreoffice(os.path.abspath(path), dst, new_ext):
        return dst

    raise ConversionError(
        f"老版 Office 文件 '{ext}' 需要转换成 '{new_ext}' 才能读取，但自动转换没成功: {path}\n"
        f"原因：本机没有可用的 Office(需 pywin32) 或 LibreOffice。\n"
        f"解决办法（任选一个）：\n"
        f"  1. 用 Office 打开该文件，「另存为」成 {new_ext} 后再导入；\n"
        f"  2. 安装 LibreOffice（免费）后重试，程序会自动转换；\n"
        f"  3. 在装了 Microsoft Office 的电脑上 pip install pywin32 后重试。"
    )
