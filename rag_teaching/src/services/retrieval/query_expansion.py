from __future__ import annotations


_PHRASE_EXPANSIONS = (
    ("\u82f1\u6587", "English"),
    ("\u8bba\u6587", "paper research abstract"),
    ("\u7814\u7a76\u95ee\u9898", "research problem"),
    ("\u65b9\u6cd5", "method approach"),
    ("\u7ed3\u8bba", "conclusion findings"),
    ("\u5b9e\u9a8c\u76ee\u7684", "experiment objective purpose"),
    ("\u5b9e\u9a8c\u6b65\u9aa4", "experiment procedure steps"),
    ("\u6b65\u9aa4", "procedure steps"),
    ("\u62a5\u544a", "report test report"),
    ("\u6307\u5bfc\u4e66", "handbook manual instruction guide"),
    ("\u6d4b\u91cf\u53c2\u6570", "measured parameters measurement parameters"),
    ("\u53c2\u6570", "parameters"),
    ("\u5236\u51b7\u91cf", "cooling capacity air conditioning HVAC"),
    ("\u7a7a\u8c03", "air conditioning HVAC"),
    ("\u55b7\u5634", "nozzle characteristics flow rate pressure"),
    ("\u7279\u6027\u6d4b\u8bd5", "characteristics testing experiment"),
    ("\u8bb2\u4e49", "lecture note handout"),
    ("\u8bfe\u7a0b", "course lecture"),
    ("\u8ba8\u8bba\u9898", "discussion questions"),
    ("\u95ee\u9898\u8bbe\u8ba1", "discussion questions"),
    ("\u68af\u5ea6\u4e0b\u964d", "gradient descent optimization learning rate"),
    ("\u5b66\u4e60\u7387", "learning rate"),
    ("\u673a\u5668\u5b66\u4e60", "machine learning"),
    ("\u6df1\u5ea6\u5b66\u4e60", "deep learning neural networks"),
    ("\u795e\u7ecf\u7f51\u7edc", "neural networks"),
    ("\u6ce8\u610f\u529b", "attention transformer"),
    ("\u68c0\u7d22\u589e\u5f3a\u751f\u6210", "retrieval augmented generation RAG"),
    ("\u5927\u6a21\u578b", "large language model LLM"),
    ("\u89c6\u9891", "teaching video"),
    ("\u97f3\u9891", "teaching audio"),
)

_ENGLISH_EXPANSIONS = (
    ("discussion question", "lecture note handout classroom activity"),
    ("discussion questions", "lecture note handout classroom activity"),
    ("lecture note", "lecture note handout course"),
    ("cooling capacity", "cooling capacity air conditioning HVAC test report"),
    ("air conditioning", "air conditioning HVAC cooling capacity"),
    ("nozzle", "nozzle characteristics flow rate pressure measurement"),
    ("test report", "test report experiment objective procedure conclusion"),
    ("handbook", "handbook manual instruction guide experiment procedure"),
    ("gradient descent", "gradient descent optimization learning rate"),
    ("transformer", "transformer attention machine learning"),
    ("retrieval augmented generation", "RAG retrieval augmented generation"),
)


def expand_query(question: str) -> str:
    """Add compact bilingual teaching terms for first-stage retrieval."""
    if not question:
        return question

    lower = question.lower()
    additions: list[str] = []
    for phrase, expansion in _PHRASE_EXPANSIONS:
        if phrase in question:
            additions.append(expansion)
    for phrase, expansion in _ENGLISH_EXPANSIONS:
        if phrase in lower:
            additions.append(expansion)

    if not additions:
        return question

    deduped = list(dict.fromkeys(additions))
    return f"{question}\n{' '.join(deduped)}"
