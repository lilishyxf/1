from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Any


DEFAULT_PENDING_FILE = Path(__file__).resolve().parent / "data" / "asr_pending_terms.json"


def build_asr_suggestions(
    raw_text: str,
    normalized_text: str,
    corrections: list[dict[str, Any]],
    source_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    suggestions: list[dict[str, Any]] = []
    for item in corrections:
        original = str(item.get("original", "")).strip()
        candidate = str(item.get("normalized", "")).strip()
        if not original or not candidate:
            continue
        suggestions.append({
            "original": original,
            "candidate": candidate,
            "count": int(item.get("count", 0)),
            "confidence": float(item.get("confidence", 0.85)),
            "status": "pending_review",
            "source": "profile_correction",
            "reason": "applied_asr_normalization",
        })
    return suggestions


def suggestions_json(suggestions: list[dict[str, Any]]) -> str:
    return json.dumps(suggestions, ensure_ascii=False)


def build_llm_asr_review_prompt(
    raw_text: str,
    normalized_text: str,
    context_terms: list[str] | None = None,
    source_path: str | Path | None = None,
    max_chars: int = 1800,
) -> str:
    term_text = "、".join(context_terms or [])
    source = Path(source_path).name if source_path else "unknown"
    return (
        "你是教育资料 ASR 术语校对器。请只找明显的语音识别术语错误，"
        "不要新增原文不存在的知识，不要改写句子，不要补充解释。\n"
        f"来源文件：{source}\n"
        f"课程热词：{term_text}\n"
        "请严格输出 JSON，不要输出 Markdown 解释。格式如下：\n"
        '{"suggestions":[{"original":"原文错词","candidate":"建议标准词","confidence":0.0,"reason":"简短原因"}]}\n'
        "要求：original 必须真实出现在原始转写中；confidence 范围 0-1；不确定则不要输出。\n"
        f"原始转写：{raw_text[:max_chars]}\n"
        f"已归一化文本：{normalized_text[:max_chars]}"
    )


def parse_llm_asr_suggestions(
    response: str | dict[str, Any],
    raw_text: str,
    min_confidence: float = 0.75,
) -> list[dict[str, Any]]:
    data = _coerce_llm_response(response)
    rows = data.get("suggestions", data if isinstance(data, list) else [])
    suggestions: list[dict[str, Any]] = []

    if not isinstance(rows, list):
        return suggestions

    for item in rows:
        if not isinstance(item, dict):
            continue
        original = str(item.get("original", "")).strip()
        candidate = str(item.get("candidate", "")).strip()
        if not original or not candidate or original == candidate:
            continue
        count = raw_text.count(original)
        if count <= 0:
            continue
        confidence = float(item.get("confidence", 0.0))
        if confidence < min_confidence:
            continue
        suggestions.append({
            "original": original,
            "candidate": candidate,
            "count": count,
            "confidence": confidence,
            "status": "pending_review",
            "source": "llm_review",
            "reason": str(item.get("reason", "llm_asr_review")).strip() or "llm_asr_review",
        })
    return suggestions


def record_pending_suggestions(
    suggestions: list[dict[str, Any]],
    source: str,
    pending_file: str | Path | None = None,
) -> None:
    if not suggestions:
        return

    path = _pending_file(pending_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = _load_pending_file(path)
    items = data.setdefault("items", [])

    for suggestion in suggestions:
        existing = _find_existing(items, suggestion)
        if existing:
            existing["count"] = int(existing.get("count", 0)) + int(suggestion.get("count", 0))
            existing["confidence"] = max(
                float(existing.get("confidence", 0.0)),
                float(suggestion.get("confidence", 0.0)),
            )
            examples = existing.setdefault("examples", [])
            if source not in examples:
                examples.append(source)
            continue

        row = dict(suggestion)
        row["examples"] = [source]
        items.append(row)

    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _pending_file(pending_file: str | Path | None) -> Path:
    if pending_file:
        return Path(pending_file)
    configured = os.getenv("ASR_PENDING_TERMS_FILE")
    return Path(configured) if configured else DEFAULT_PENDING_FILE


def _load_pending_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"items": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"items": []}
    if not isinstance(data.get("items"), list):
        data["items"] = []
    return data


def _coerce_llm_response(response: str | dict[str, Any]) -> Any:
    if isinstance(response, dict):
        return response
    text = str(response).strip()
    text = _strip_json_fence(text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"(\{.*\}|\[.*\])", text, flags=re.S)
        if not match:
            return {}
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            return {}


def _strip_json_fence(text: str) -> str:
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, flags=re.S | re.I)
    return fenced.group(1).strip() if fenced else text


def _find_existing(items: list[dict[str, Any]], suggestion: dict[str, Any]) -> dict[str, Any] | None:
    for item in items:
        if (
            item.get("original") == suggestion.get("original")
            and item.get("candidate") == suggestion.get("candidate")
            and item.get("source") == suggestion.get("source")
            and item.get("reason") == suggestion.get("reason")
        ):
            return item
    return None
