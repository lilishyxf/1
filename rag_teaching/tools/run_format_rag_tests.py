from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import loaders
import splitter
import vectorstore
from src.services.retrieval.hybrid import HybridRetriever

SAMPLE_DIR = Path("test_data/format_samples")
REPORT_PATH = SAMPLE_DIR / "FORMAT_RAG_TEST_REPORT.md"

QUESTIONS = {
    "format_sample.pdf": "为什么缝制围裙属于物理变化？",
    "format_sample.docx": "一升等于多少毫升？",
    "format_sample.wav": "物理变化中物质种类会改变吗？",
    "format_sample.mp4": "一升等于多少毫升？",
}


def main() -> None:
    rows = []
    retriever = HybridRetriever()
    for filename, question in QUESTIONS.items():
        path = SAMPLE_DIR / filename
        if not path.exists():
            rows.append({
                "file": filename,
                "status": "skipped",
                "chunks": 0,
                "top_score": "",
                "source_match": "",
                "preview": "sample file not generated",
            })
            continue

        try:
            docs = loaders.load_path(str(path))
            chunks = splitter.split_documents(docs)
            count = vectorstore.add_documents(chunks)
            results = retriever.retrieve(question, k=3, sources=[filename])
            top = results[0] if results else None
            rows.append({
                "file": filename,
                "status": "ok",
                "chunks": count,
                "top_score": f"{top.score:.4f}" if top else "0.0000",
                "source_match": str(bool(top and top.source == filename)),
                "preview": (top.content[:180].replace("\n", " ") if top else "no retrieval result"),
            })
        except Exception as exc:
            rows.append({
                "file": filename,
                "status": "failed",
                "chunks": 0,
                "top_score": "",
                "source_match": "",
                "preview": str(exc).replace("\n", " ")[:220],
            })

    write_report(rows)
    print(json.dumps(rows, ensure_ascii=False, indent=2))


def write_report(rows: list[dict]) -> None:
    lines = [
        "# Format RAG Test Report",
        "",
        f"Embedding model: `{os.getenv('EMBEDDING_MODEL', 'default')}`",
        f"Chroma dir: `{os.getenv('CHROMA_PERSIST_DIR', 'default')}`",
        "",
        "| File | Status | Chunks | Top Score | Source Match | Preview |",
        "| --- | --- | ---: | ---: | --- | --- |",
    ]
    for row in rows:
        lines.append(
            f"| `{row['file']}` | {row['status']} | {row['chunks']} | "
            f"{row['top_score']} | {row['source_match']} | {row['preview']} |"
        )
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
