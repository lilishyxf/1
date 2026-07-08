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


VIDEO_GLOB = "Agent*.mp4"
SAMPLE_DIR = Path("test_data")
REPORT_PATH = SAMPLE_DIR / "REAL_VIDEO_RAG_TEST_REPORT.md"
TRANSCRIPT_PATH = SAMPLE_DIR / "real_video_transcript.txt"

QUESTIONS = [
    "这个视频认为 Agent 的下个形态是什么？",
    "Marvis 的本地知识库有什么作用？",
    "为什么作者认为 Claude 类型产品仍然以 Agent 为主角？",
    "搜索 Transformer 图片的例子说明了什么？",
]


def main() -> None:
    matches = sorted(SAMPLE_DIR.glob(VIDEO_GLOB))
    if not matches:
        raise SystemExit(f"No video found under {SAMPLE_DIR} matching {VIDEO_GLOB}")

    video_path = matches[0]
    docs = loaders.load_path(str(video_path))
    transcript = "\n\n".join(doc.page_content for doc in docs)
    TRANSCRIPT_PATH.write_text(transcript, encoding="utf-8")
    corrections = []
    for doc in docs:
        raw_corrections = doc.metadata.get("asr_corrections", "[]")
        try:
            corrections.extend(json.loads(raw_corrections))
        except json.JSONDecodeError:
            pass

    chunks = splitter.split_documents(docs)
    written = vectorstore.add_documents(chunks)
    retriever = HybridRetriever()

    rows = []
    for question in QUESTIONS:
        results = retriever.retrieve(question, k=3, sources=[video_path.name])
        top = results[0] if results else None
        rows.append({
            "question": question,
            "top_score": f"{top.score:.4f}" if top else "0.0000",
            "source_match": bool(top and top.source == video_path.name),
            "preview": top.content[:240].replace("\n", " ") if top else "",
        })

    report = [
        "# Real Chinese Video RAG Test Report",
        "",
        f"Video: `{video_path.name}`",
        f"Video size: `{video_path.stat().st_size}` bytes",
        f"Whisper model: `{os.getenv('WHISPER_MODEL', 'default')}`",
        f"Embedding model: `{os.getenv('EMBEDDING_MODEL', 'default')}`",
        f"Chroma dir: `{os.getenv('CHROMA_PERSIST_DIR', 'default')}`",
        f"Transcript chars: `{len(transcript)}`",
        f"Chunks written: `{written}`",
        f"ASR corrections: `{len(corrections)}`",
        "",
        "## ASR Corrections",
        "",
        "| Original | Normalized | Count |",
        "| --- | --- | ---: |",
    ]
    if corrections:
        for item in corrections:
            report.append(
                f"| {item.get('original', '')} | {item.get('normalized', '')} | {item.get('count', 0)} |"
            )
    else:
        report.append("| none | none | 0 |")
    report.extend([
        "",
        "## Retrieval",
        "",
        "| Question | Top Score | Source Match | Preview |",
        "| --- | ---: | --- | --- |",
    ])
    for row in rows:
        report.append(
            f"| {row['question']} | {row['top_score']} | {row['source_match']} | {row['preview']} |"
        )

    REPORT_PATH.write_text("\n".join(report), encoding="utf-8")
    print(json.dumps({
        "video": video_path.name,
        "transcript_chars": len(transcript),
        "chunks_written": written,
        "rows": rows,
        "report": str(REPORT_PATH),
        "transcript": str(TRANSCRIPT_PATH),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
