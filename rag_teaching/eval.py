"""
检索质量评估：对一组「问题 + 答案关键词判据」跑检索，
统计 Hit@1 / Hit@3 / Hit@k(召回率) / MRR。

判据说明：
  每个问题配一组关键词，某个召回片段【同时包含全部关键词】即视为命中该问题的正确片段。
  这是关键词近似判定，不是人工精读，规模小时偏乐观，仅用于快速回归和答辩演示。

用法：
  python eval.py                    # 跑内置默认评估集
  或在代码里 from eval import evaluate; evaluate(我的评估集)

指标含义：
  Hit@1  召回结果第 1 名就是正确片段的比例（越高越好）
  Hit@3  正确片段落在前 3 名的比例
  Hit@k  正确片段落在前 k 名的比例，k=TOP_K，等价于「召回率」
  MRR    正确片段排名的倒数的平均，越接近 1 说明排得越靠前
"""

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import config
import vectorstore

# ---------------------------------------------------------------- 默认评估集
# 换成你自己知识库对应的问题；关键词是「正确答案片段里一定会出现的词」。
DEFAULT_EVAL_SET: list[tuple[str, list[str]]] = [
    ("电荷量的单位是什么？",                 ["库仑"]),
    ("一个电子带多少电荷量？",               ["1.6"]),
    ("摩擦起电的本质是什么？",               ["转移"]),
    ("同种电荷之间会相互吸引还是排斥？",     ["排斥"]),
    ("验电器是怎么检验物体是否带电的？",     ["箔", "张开"]),
    ("用丝绸摩擦过的玻璃棒带什么电？",       ["玻璃棒", "正电"]),
    ("带电的物体能吸引什么？",               ["轻小"]),
    ("原子是由什么构成的？",                 ["原子核", "电子"]),
    ("为什么不同物质摩擦后带的电不一样？",   ["束缚"]),
    ("负电荷是怎么规定的？",                 ["橡胶棒", "负电荷"]),
]


def _hit_rank(question: str, keywords: list[str], k: int):
    """返回 (命中排名 or None, top1 相似度)。"""
    results = vectorstore.search_with_score(question, k=k)
    if not results:
        return None, 0.0
    for rank, (doc, _score) in enumerate(results, 1):
        if all(w in doc.page_content for w in keywords):
            return rank, results[0][1]
    return None, results[0][1]


def evaluate(eval_set: list[tuple[str, list[str]]] | None = None, k: int | None = None) -> dict:
    eval_set = eval_set or DEFAULT_EVAL_SET
    k = k or config.TOP_K

    total = vectorstore.collection_count()
    if total == 0:
        print("向量库为空，请先加载文档再评估。")
        return {}

    print(f"评估集 {len(eval_set)} 题，向量库 {total} 个切片，top_k={k}\n")
    print(f"{'问题':<26}{'命中排名':<10}{'top1分数'}")
    print("-" * 54)

    ranks = []
    for question, keywords in eval_set:
        rank, top1 = _hit_rank(question, keywords, k)
        ranks.append(rank)
        label = str(rank) if rank else "未命中"
        # 中文按 2 个显示宽度对齐
        pad = 26 - sum(2 if ord(c) > 127 else 1 for c in question)
        print(f"{question}{' ' * max(pad, 2)}{label:<10}{top1:.3f}")

    n = len(ranks)
    hit1 = sum(1 for r in ranks if r == 1) / n
    hit3 = sum(1 for r in ranks if r and r <= 3) / n
    hitk = sum(1 for r in ranks if r and r <= k) / n
    mrr = sum(1.0 / r for r in ranks if r) / n

    print("-" * 54)
    print(f"Hit@1 = {hit1:.0%}   Hit@3 = {hit3:.0%}   "
          f"Hit@{k}(召回率) = {hitk:.0%}   MRR = {mrr:.3f}")

    miss = [q for (q, _), r in zip(eval_set, ranks) if r is None]
    if miss:
        print(f"\n未命中的问题（正确片段没进 top{k}，考虑扩充资料或接 rerank）:")
        for q in miss:
            print(f"  - {q}")

    return {"hit@1": hit1, "hit@3": hit3, f"hit@{k}": hitk, "mrr": mrr}


if __name__ == "__main__":
    evaluate()
