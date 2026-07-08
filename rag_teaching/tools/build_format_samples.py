from __future__ import annotations

import subprocess
from pathlib import Path

from docx import Document as DocxDocument
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

SAMPLE_DIR = Path("test_data/format_samples")

LESSON_TEXT = """中文教学样本：物理变化和化学变化

物理变化和化学变化是物质变化的两种常见方式。
在物理变化中，物质的种类没有发生改变。比如剪纸、冰融化、缝制围裙，都属于物理变化，因为材料只是形状或状态发生变化，物质本身仍然是原来的物质。
在化学变化中，物质的种类发生了改变。比如纸张燃烧时，纸和氧气发生反应，生成灰烬和烟，这就属于化学变化。
体积可以用毫升和升来表示。1 升等于 1000 毫升。估计一个大汤锅的容积时，用升更合适，而不是用毫升。
遗传性状来自父母，后天获得的性状来自学习或生活经历。踢足球属于后天获得的能力，因为它需要练习。"""

TTS_TEXT = (
    "物理变化中，物质的种类没有发生改变。"
    "冰融化属于物理变化，因为水只是状态发生变化，并没有变成新的物质。"
    "一升等于一千毫升。"
)


def main() -> None:
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    make_txt()
    make_pdf()
    make_docx()
    wav_ok = make_wav()
    if wav_ok:
        make_mp4()


def make_txt() -> None:
    (SAMPLE_DIR / "format_sample.txt").write_text(LESSON_TEXT, encoding="utf-8")


def make_pdf() -> None:
    pdf_path = SAMPLE_DIR / "format_sample.pdf"
    c = canvas.Canvas(str(pdf_path), pagesize=letter)
    text = c.beginText(72, 720)
    text.setFont(_register_chinese_font(), 11)
    for line in LESSON_TEXT.splitlines():
        if not line:
            text.textLine("")
            continue
        while len(line) > 42:
            text.textLine(line[:42])
            line = line[42:]
        text.textLine(line)
    c.drawText(text)
    c.save()


def _register_chinese_font() -> str:
    try:
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        return "STSong-Light"
    except Exception:
        return "Helvetica"


def make_docx() -> None:
    doc = DocxDocument()
    doc.add_heading("中文教学样本：物理变化和化学变化", level=1)
    for paragraph in LESSON_TEXT.split("\n\n")[1:]:
        doc.add_paragraph(paragraph.strip())
    doc.save(SAMPLE_DIR / "format_sample.docx")


def make_wav() -> bool:
    wav_path = SAMPLE_DIR / "format_sample.wav"
    command = [
        "powershell",
        "-NoProfile",
        "-Command",
        (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.SelectVoice('Microsoft Huihui Desktop'); "
            f"$s.SetOutputToWaveFile('{wav_path.resolve()}'); "
            f"$s.Speak('{TTS_TEXT}'); "
            "$s.Dispose();"
        ),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        (SAMPLE_DIR / "audio_generation_error.txt").write_text(
            result.stderr or result.stdout or "Unknown System.Speech failure",
            encoding="utf-8",
        )
        return False
    return wav_path.exists() and wav_path.stat().st_size > 0


def make_mp4() -> bool:
    wav_path = SAMPLE_DIR / "format_sample.wav"
    mp4_path = SAMPLE_DIR / "format_sample.mp4"
    command = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=640x360:r=1",
        "-i",
        str(wav_path),
        "-shortest",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        str(mp4_path),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        (SAMPLE_DIR / "video_generation_error.txt").write_text(
            result.stderr or result.stdout or "Unknown ffmpeg failure",
            encoding="utf-8",
        )
        return False
    return mp4_path.exists() and mp4_path.stat().st_size > 0


if __name__ == "__main__":
    main()
