from __future__ import annotations

from pathlib import Path

from asr_normalizer import collect_asr_hotwords


def collect_course_context_terms(files: list[Path]) -> list[str]:
    context: list[str] = [p.stem for p in files]
    for path in files:
        if path.suffix.lower() not in {".txt", ".md"}:
            continue
        text = _read_text_sample(path)
        if text:
            context.append(text)
    return collect_asr_hotwords(context_terms=context, max_terms=80)


def _read_text_sample(path: Path, limit: int = 2000) -> str:
    for encoding in ("utf-8", "gbk", "utf-16"):
        try:
            return path.read_text(encoding=encoding)[:limit]
        except (UnicodeDecodeError, UnicodeError):
            continue
        except OSError:
            return ""
    return ""
