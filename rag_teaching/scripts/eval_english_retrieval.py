from __future__ import annotations

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import rag_chain
from src.services.retrieval.hybrid import HybridRetriever


SAMPLES = [
    Path("test_data/english_samples/Transformer_RAG_research_paper.pdf"),
    Path("test_data/english_samples/Machine_Learning_Lecture_Gradient_Descent.docx"),
]

CASES = [
    ("EN paper", "What are the research problem, method, and conclusion of the Transformer RAG paper?"),
    ("ZH paper", "\u8bf7\u7528\u4e2d\u6587\u603b\u7ed3\u8fd9\u7bc7\u82f1\u6587\u8bba\u6587\u7684\u7814\u7a76\u95ee\u9898\u3001\u65b9\u6cd5\u548c\u7ed3\u8bba\u3002"),
    ("EN lecture", "What is gradient descent and why can a large learning rate be unstable?"),
    ("ZH lecture", "\u8fd9\u4efd\u82f1\u6587\u8bb2\u4e49\u91cc\u68af\u5ea6\u4e0b\u964d\u7684\u6838\u5fc3\u6b65\u9aa4\u662f\u4ec0\u4e48\uff1f"),
    ("Discussion", "Generate three discussion questions based on this lecture note."),
]


def main() -> None:
    missing = [sample for sample in SAMPLES if not sample.exists()]
    if missing:
        raise FileNotFoundError(f"Missing samples: {missing}")

    for sample in SAMPLES:
        result = rag_chain.ingest(str(sample))
        if not result.get("ok"):
            raise RuntimeError(f"Failed to ingest {sample}: {result.get('error')}")
    retriever = HybridRetriever()

    for label, question in CASES:
        results = retriever.retrieve(question, k=3)
        print(f"CASE {label}")
        if not results:
            print("  EMPTY")
            continue

        top = results[0]
        metadata = top.metadata or {}
        print(
            "  score={score} source={source} language={language} type={rtype} course={course} topic={topic}".format(
                score=top.score,
                source=top.source,
                language=metadata.get("language"),
                rtype=metadata.get("resource_type"),
                course=metadata.get("course"),
                topic=metadata.get("topic"),
            )
        )
        preview = " ".join(top.content.split())[:180]
        print(f"  preview={preview}")


if __name__ == "__main__":
    main()
