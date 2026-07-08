import json

from asr_normalizer import normalize_asr_text
from asr_term_governance import (
    build_asr_suggestions,
    build_llm_asr_review_prompt,
    parse_llm_asr_suggestions,
    record_pending_suggestions,
)


def test_build_asr_suggestions_from_applied_profile_corrections():
    raw_text = "话学研究物质的性知。"
    normalized = normalize_asr_text(raw_text, source_path="什么是化学.mp4")

    suggestions = build_asr_suggestions(
        raw_text=raw_text,
        normalized_text=normalized.text,
        corrections=normalized.corrections,
        source_path="什么是化学.mp4",
    )

    assert {
        "original": "话学",
        "candidate": "化学",
        "count": 1,
        "confidence": 0.92,
        "status": "pending_review",
        "source": "profile_correction",
        "reason": "applied_asr_normalization",
    } in suggestions
    assert any(item["original"] == "性知" and item["candidate"] == "性质" for item in suggestions)


def test_record_pending_suggestions_persists_and_deduplicates(tmp_path):
    pending_file = tmp_path / "asr_pending_terms.json"
    suggestions = [
        {
            "original": "福利",
            "candidate": "浮力",
            "count": 3,
            "confidence": 0.91,
            "status": "pending_review",
            "source": "profile_correction",
            "reason": "applied_asr_normalization",
        }
    ]

    record_pending_suggestions(suggestions, source="浮力.mp4", pending_file=pending_file)
    record_pending_suggestions(suggestions, source="浮力.mp4", pending_file=pending_file)

    data = json.loads(pending_file.read_text(encoding="utf-8"))

    assert data["items"] == [
        {
            "original": "福利",
            "candidate": "浮力",
            "count": 6,
            "confidence": 0.91,
            "status": "pending_review",
            "source": "profile_correction",
            "reason": "applied_asr_normalization",
            "examples": ["浮力.mp4"],
        }
    ]


def test_build_llm_asr_review_prompt_constrains_output_schema():
    prompt = build_llm_asr_review_prompt(
        raw_text="话学可以提高凉食产量。",
        normalized_text="化学可以提高凉食产量。",
        context_terms=["化学", "粮食产量", "药物"],
        source_path="什么是化学.mp4",
    )

    assert "什么是化学.mp4" in prompt
    assert "话学可以提高凉食产量。" in prompt
    assert "化学、粮食产量、药物" in prompt
    assert '"suggestions"' in prompt
    assert '"original"' in prompt
    assert '"candidate"' in prompt
    assert "不要新增原文不存在的知识" in prompt


def test_parse_llm_asr_suggestions_filters_untrusted_items():
    raw_text = "凉食产量会提高。凉食产量和药物都属于化学用途。"
    response = """
    ```json
    {
      "suggestions": [
        {"original": "凉食产量", "candidate": "粮食产量", "confidence": 0.86, "reason": "化学用途语境"},
        {"original": "不存在错词", "candidate": "正确词", "confidence": 0.95, "reason": "原文没有"},
        {"original": "药物", "candidate": "妖物", "confidence": 0.40, "reason": "低置信"}
      ]
    }
    ```
    """

    suggestions = parse_llm_asr_suggestions(response, raw_text=raw_text, min_confidence=0.75)

    assert suggestions == [
        {
            "original": "凉食产量",
            "candidate": "粮食产量",
            "count": 2,
            "confidence": 0.86,
            "status": "pending_review",
            "source": "llm_review",
            "reason": "化学用途语境",
        }
    ]


def test_llm_asr_suggestions_reuse_pending_pool(tmp_path):
    pending_file = tmp_path / "asr_pending_terms.json"
    raw_text = "福尘条件和福利都很重要。"
    response = {
        "suggestions": [
            {"original": "福尘条件", "candidate": "浮沉条件", "confidence": 0.9},
            {"original": "福利", "candidate": "浮力", "confidence": 0.91}
        ]
    }

    suggestions = parse_llm_asr_suggestions(response, raw_text=raw_text)
    record_pending_suggestions(suggestions, source="浮力.mp4", pending_file=pending_file)

    data = json.loads(pending_file.read_text(encoding="utf-8"))

    assert {item["source"] for item in data["items"]} == {"llm_review"}
    assert {item["candidate"] for item in data["items"]} == {"浮沉条件", "浮力"}
