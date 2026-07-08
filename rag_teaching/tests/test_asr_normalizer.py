import json
from pathlib import Path

from asr_normalizer import build_asr_initial_prompt, collect_asr_hotwords, normalize_asr_text


def test_normalize_asr_text_rewrites_known_ai_term_variants():
    result = normalize_asr_text(
        "AZN next form mentions Cloth Code, Codex, and Mandice local knowledge base."
    )

    assert "Agent next form" in result.text
    assert "Claude Code" in result.text
    assert "Marvis local knowledge base" in result.text
    assert "AZN" not in result.text

    corrections = {(item["original"], item["normalized"]) for item in result.corrections}
    assert ("AZN", "Agent") in corrections
    assert ("Cloth Code", "Claude Code") in corrections
    assert ("Mandice", "Marvis") in corrections


def test_normalize_asr_text_keeps_corrections_metadata_json_safe():
    result = normalize_asr_text("Marways can help Windows enable SSH.")

    metadata_value = result.corrections_json
    decoded = json.loads(metadata_value)

    assert decoded == [{"original": "Marways", "normalized": "Marvis", "count": 1, "confidence": 0.9}]
    assert result.text == "Marvis can help Windows enable SSH."


def test_normalize_asr_text_handles_new_variants_found_in_real_video():
    result = normalize_asr_text("Manders and Marveys introduce local knowledge base.")

    assert result.text == "Marvis and Marvis introduce local knowledge base."
    corrections = {(item["original"], item["normalized"]) for item in result.corrections}
    assert ("Manders", "Marvis") in corrections
    assert ("Marveys", "Marvis") in corrections


def test_collect_asr_hotwords_adds_filename_env_and_runtime_terms(monkeypatch):
    monkeypatch.setenv("ASR_HOTWORDS", "LangGraph,Qwen")

    terms = collect_asr_hotwords(
        source_path="test_data/NewProduct and AutoRAG lesson.mp4",
        extra_terms=["GraphRAG", "Qwen"],
    )

    assert "NewProduct" in terms
    assert "AutoRAG" in terms
    assert "GraphRAG" in terms
    assert "LangGraph" in terms
    assert terms.count("Qwen") == 1


def test_build_asr_initial_prompt_includes_dynamic_hotwords(monkeypatch):
    monkeypatch.setenv("ASR_HOTWORDS", "LangGraph")

    prompt = build_asr_initial_prompt(source_path="Agent and NewProduct.mp4")

    assert "Agent" in prompt
    assert "NewProduct" in prompt
    assert "LangGraph" in prompt


def test_collect_asr_hotwords_infers_physics_profile_from_course_filename():
    terms = collect_asr_hotwords(source_path="14.2热机效率 人教版 九年级物理.mp4")

    assert "热机效率" in terms
    assert "热值" in terms
    assert "蒸汽机" in terms
    assert "汽油机" in terms
    assert "柴油机" in terms


def test_collect_asr_hotwords_uses_companion_course_context():
    terms = collect_asr_hotwords(
        source_path="lesson.mp4",
        context_terms=["热机效率导学案", "完全燃烧实验记录", "柴油机效率"],
    )

    assert "热机效率" in terms
    assert "完全燃烧" in terms
    assert "柴油机" in terms


def test_normalize_asr_text_adds_confidence_quality_and_physics_corrections():
    result = normalize_asr_text(
        "热职决定燃料放热。蒸机机效率低, 气油机效率为20%到30%, 茶油机效率为30%到45%。",
        source_path="热机效率 九年级物理.mp4",
    )

    assert "热值决定燃料放热" in result.text
    assert "蒸汽机效率低" in result.text
    assert "汽油机效率为20%到30%" in result.text
    assert "柴油机效率为30%到45%" in result.text
    assert result.quality == "medium"
    assert all("confidence" in item for item in result.corrections)
    assert any(item["original"] == "茶油机" and item["normalized"] == "柴油机" for item in result.corrections)


def test_subject_profile_library_exists_as_data_file():
    assert Path("data/asr_subject_profiles.json").exists()


def test_collect_asr_hotwords_infers_chemistry_profile_from_course_filename():
    terms = collect_asr_hotwords(source_path="乐乐课堂：初中化学九年级上册_P1_什么是化学.mp4")

    assert "化学" in terms
    assert "物质" in terms
    assert "组成" in terms
    assert "结构" in terms
    assert "性质" in terms
    assert "化学变化" in terms


def test_normalize_asr_text_fixes_chemistry_terms_from_real_video():
    result = normalize_asr_text(
        "话学研究物质的组成、结构、性知和变化规律, 可以提高凉食产量, 也可以合成妖物。",
        source_path="什么是化学.mp4",
    )

    assert "化学研究物质" in result.text
    assert "性质和变化规律" in result.text
    assert "粮食产量" in result.text
    assert "合成药物" in result.text
    assert any(item["original"] == "话学" and item["normalized"] == "化学" for item in result.corrections)


def test_collect_asr_hotwords_infers_buoyancy_profile_from_course_filename():
    terms = collect_asr_hotwords(source_path="乐乐课堂：中考复习初中力学最难点浮力.mp4")

    assert "浮力" in terms
    assert "阿基米德原理" in terms
    assert "浮沉条件" in terms
    assert "竖直向上" in terms
    assert "排开液体体积" in terms


def test_normalize_asr_text_fixes_buoyancy_terms_from_real_video():
    result = normalize_asr_text(
        "福利大小等于排开液体受到的重力。阿基米的原理和福尘条件都很重要, 方向是数值向上, 全寂寞时有三种状态。",
        source_path="浮力.mp4",
    )

    assert "浮力大小等于排开液体受到的重力" in result.text
    assert "阿基米德原理" in result.text
    assert "浮沉条件" in result.text
    assert "竖直向上" in result.text
    assert "全浸没" in result.text
