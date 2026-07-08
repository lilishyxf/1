"""
Hybrid RAG 检索强度评测。

用法:
    python rag_quality.py
    python rag_quality.py --json rag_quality_report.json

评测只测检索和相关性门控，不调用 LLM，适合答辩前快速验证 RAG 强度。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import config
from src.services.evaluation.retrieval_quality import evaluate_retrieval
from src.services.retrieval.hybrid import HybridRetriever

DEFAULT_EVAL_SET = [
    {"question": "电荷量的单位是什么？", "keywords": ["库仑"]},
    {"question": "一个电子带多少电荷量？", "keywords": ["1.6"]},
    {"question": "摩擦起电的本质是什么？", "keywords": ["转移"]},
    {"question": "同种电荷之间会相互吸引还是排斥？", "keywords": ["排斥"]},
    {"question": "验电器是怎么检验物体是否带电的？", "keywords": ["箔", "张开"]},
    {"question": "用丝绸摩擦过的玻璃棒带什么电？", "keywords": ["玻璃棒", "正电"]},
    {"question": "带电的物体能吸引什么？", "keywords": ["轻小"]},
    {"question": "原子是由什么构成的？", "keywords": ["原子核", "电子"]},
    {"question": "为什么不同物质摩擦后带的电不一样？", "keywords": ["束缚"]},
    {"question": "负电荷是怎么规定的？", "keywords": ["橡胶棒", "负电荷"]},
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Hybrid RAG retrieval quality.")
    parser.add_argument("--json", dest="json_path", help="把评测报告写入 JSON 文件")
    parser.add_argument("--eval-json", dest="eval_json", help="读取自定义评测集 JSON 文件")
    parser.add_argument("--k", type=int, default=config.TOP_K, help="检索 top_k")
    args = parser.parse_args()

    eval_set = DEFAULT_EVAL_SET
    if args.eval_json:
        eval_set = json.loads(Path(args.eval_json).read_text(encoding="utf-8"))

    retriever = HybridRetriever()
    report = evaluate_retrieval(
        eval_set=eval_set,
        retriever=retriever.retrieve,
        k=args.k,
        threshold=config.RELEVANCE_THRESHOLD,
    )
    print_report(report)

    if args.json_path:
        path = Path(args.json_path)
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n已写入 JSON 报告: {path}")


def print_report(report: dict) -> None:
    print("\nHybrid RAG 检索强度报告")
    print("=" * 60)
    print(f"题目数: {report['total']}  top_k: {report['top_k']}")
    hit_k_key = f"hit@{report['top_k']}"
    print(
        f"Hit@1: {report['hit@1']:.0%}  "
        f"Hit@3: {report['hit@3']:.0%}  "
        f"Hit@{report['top_k']}: {report[hit_k_key]:.0%}  "
        f"MRR: {report['mrr']:.3f}  "
        f"Grounded Rate: {report['grounded_rate']:.0%}"
    )
    print("-" * 60)
    for item in report["items"]:
        rank = item["hit_rank"] if item["hit_rank"] is not None else "未命中"
        print(
            f"{item['question']} | rank={rank} | "
            f"top_score={item['top_score']:.3f} | source={item['top_source']}"
        )
    if report["misses"]:
        print("\n未命中问题:")
        for question in report["misses"]:
            print(f"  - {question}")


if __name__ == "__main__":
    main()
