from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
from typing import Any, Iterable


DATA_DIR = Path(__file__).resolve().parent / "data"
TERM_FILE = DATA_DIR / "domain_terms.json"
SUBJECT_PROFILE_FILE = DATA_DIR / "asr_subject_profiles.json"
_SPLIT_RE = re.compile(r"[,;，；\n]+")
_FILENAME_TERM_RE = re.compile(r"[A-Za-z][A-Za-z0-9._+-]{1,}")


@dataclass(frozen=True)
class AsrNormalizationResult:
    text: str
    corrections: list[dict[str, Any]]
    quality: str = "high"

    @property
    def corrections_json(self) -> str:
        return json.dumps(self.corrections, ensure_ascii=False)


def normalize_asr_text(
    text: str,
    term_file: str | Path | None = None,
    source_path: str | Path | None = None,
    context_terms: Iterable[str] | None = None,
) -> AsrNormalizationResult:
    corrections = _load_corrections(term_file)
    corrections.extend(_profile_corrections(source_path=source_path, context_terms=context_terms, text=text))
    normalized = text
    correction_rows: list[dict[str, Any]] = []

    for original, canonical, confidence in corrections:
        count = normalized.count(original)
        if count == 0:
            continue
        normalized = normalized.replace(original, canonical)
        correction_rows.append({
            "original": original,
            "normalized": canonical,
            "count": count,
            "confidence": confidence,
        })

    return AsrNormalizationResult(
        text=normalized,
        corrections=correction_rows,
        quality=_quality_from_corrections(correction_rows),
    )


def collect_asr_hotwords(
    source_path: str | Path | None = None,
    extra_terms: Iterable[str] | None = None,
    context_terms: Iterable[str] | None = None,
    term_file: str | Path | None = None,
    max_terms: int = 80,
) -> list[str]:
    candidates: list[str] = []
    candidates.extend(_load_protected_terms(term_file))

    subject_context = _context_strings(source_path, context_terms, extra_terms)
    candidates.extend(_profile_hotwords(subject_context))
    candidates.extend(_known_terms_from_context(subject_context))

    if source_path:
        candidates.extend(_extract_filename_terms(source_path))

    env_terms = os.getenv("ASR_HOTWORDS", "")
    if env_terms:
        candidates.extend(_split_terms(env_terms))

    if extra_terms:
        candidates.extend(str(term).strip() for term in extra_terms)

    return _dedupe_terms(candidates)[:max_terms]


def build_asr_initial_prompt(
    term_file: str | Path | None = None,
    source_path: str | Path | None = None,
    extra_terms: Iterable[str] | None = None,
    context_terms: Iterable[str] | None = None,
) -> str:
    terms = collect_asr_hotwords(
        source_path=source_path,
        extra_terms=extra_terms,
        context_terms=context_terms,
        term_file=term_file,
    )
    term_text = "、".join(terms)
    return (
        "以下是中文普通话内容，可能包含不同学科、AI、编程或教育领域术语。"
        f"请优先保留这些术语的标准写法：{term_text}。"
        "请使用简体中文转写；遇到英文产品名、模型名和技术名词时尽量保留英文。"
    )


def _profile_hotwords(context: list[str]) -> list[str]:
    hotwords: list[str] = []
    for profile in _matching_profiles(context):
        hotwords.extend(profile.get("protected_terms", []))
    return hotwords


def _profile_corrections(
    source_path: str | Path | None,
    context_terms: Iterable[str] | None,
    text: str,
) -> list[tuple[str, str, float]]:
    context = _context_strings(source_path, context_terms, [text])
    rows: list[tuple[str, str, float]] = []
    for profile in _matching_profiles(context):
        for item in profile.get("corrections", []):
            canonical = str(item.get("term", "")).strip()
            confidence = float(item.get("confidence", 0.85))
            for variant in item.get("variants", []):
                variant_text = str(variant).strip()
                if variant_text and canonical and variant_text != canonical:
                    rows.append((variant_text, canonical, confidence))
    return sorted(rows, key=lambda row: len(row[0]), reverse=True)


def _matching_profiles(context: list[str]) -> list[dict[str, Any]]:
    joined = " ".join(context)
    profiles: list[dict[str, Any]] = []
    for profile in _load_subject_profiles().values():
        if any(str(trigger).strip() and str(trigger).strip() in joined for trigger in profile.get("triggers", [])):
            profiles.append(profile)
    return profiles


def _known_terms_from_context(context: list[str]) -> list[str]:
    joined = " ".join(context)
    terms: list[str] = []
    for profile in _load_subject_profiles().values():
        for term in profile.get("protected_terms", []):
            term_text = str(term).strip()
            if term_text and term_text in joined:
                terms.append(term_text)
    return terms


def _context_strings(
    source_path: str | Path | None,
    context_terms: Iterable[str] | None,
    extra_terms: Iterable[str] | None,
) -> list[str]:
    values: list[str] = []
    if source_path:
        values.append(Path(source_path).stem)
    if context_terms:
        values.extend(str(term) for term in context_terms)
    if extra_terms:
        values.extend(str(term) for term in extra_terms)
    return values


def _quality_from_corrections(corrections: list[dict[str, Any]]) -> str:
    if not corrections:
        return "high"
    total = sum(int(item.get("count", 0)) for item in corrections)
    return "low" if total >= 6 else "medium"


def _extract_filename_terms(source_path: str | Path) -> list[str]:
    stem = Path(source_path).stem
    return _FILENAME_TERM_RE.findall(stem)


def _split_terms(text: str) -> list[str]:
    return [part.strip() for part in _SPLIT_RE.split(text) if part.strip()]


def _dedupe_terms(terms: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    deduped: list[str] = []
    for term in terms:
        cleaned = str(term).strip()
        key = cleaned.casefold()
        if not cleaned or key in seen:
            continue
        seen.add(key)
        deduped.append(cleaned)
    return deduped


def _load_corrections(term_file: str | Path | None = None) -> list[tuple[str, str, float]]:
    data = _load_term_data(term_file)
    rows: list[tuple[str, str, float]] = []
    for item in data.get("corrections", []):
        canonical = str(item.get("term", "")).strip()
        confidence = float(item.get("confidence", 0.9))
        if not canonical:
            continue
        for variant in item.get("variants", []):
            variant_text = str(variant).strip()
            if variant_text and variant_text != canonical:
                rows.append((variant_text, canonical, confidence))

    # Longer variants first prevents "Cloth" from touching "Cloth Code" before
    # the more specific phrase correction can run.
    return sorted(rows, key=lambda row: len(row[0]), reverse=True)


def _load_protected_terms(term_file: str | Path | None = None) -> list[str]:
    data = _load_term_data(term_file)
    terms = [str(term).strip() for term in data.get("protected_terms", []) if str(term).strip()]
    if terms:
        return terms
    return [str(item["term"]).strip() for item in data.get("corrections", []) if item.get("term")]


def _load_term_data(term_file: str | Path | None = None) -> dict[str, Any]:
    path = Path(term_file) if term_file else TERM_FILE
    if not path.exists():
        return {"corrections": [], "protected_terms": []}
    return json.loads(path.read_text(encoding="utf-8"))


def _load_subject_profiles(profile_file: str | Path | None = None) -> dict[str, dict[str, Any]]:
    path = Path(profile_file) if profile_file else SUBJECT_PROFILE_FILE
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("profiles", {})
