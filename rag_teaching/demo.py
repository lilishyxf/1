"""
新功能试用台：专门测「上传入库 / 勾选文件提问 / 音视频转录」这几件事。
不改 main.py，单独跑：
    python demo.py

跟前端接入用的是同一批函数（ingest / list_sources / ask），
所以这里跑通了，前端接进去就是一样的效果。
"""

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

import rag_chain
import vectorstore


MENU = """
============ 新功能试用台 ============
  1. 上传文件入库（文档 / 音频 / 视频 都行）
  2. 勾选文件提问（选文件号，只在选中的文件里问答）
  3. 全库提问（不限文件）
  4. 看库里有哪些文件
  q. 退出
"""


def _show_files() -> list[str]:
    files = vectorstore.list_sources()
    if not files:
        print("\n知识库是空的，先用【1】上传文件。")
        return files
    print(f"\n知识库里现有 {len(files)} 个文件：")
    for i, f in enumerate(files, 1):
        print(f"  [{i}] {f}")
    return files


def _ask(question: str, sources: list[str] | None) -> None:
    scope_note = "全库" if not sources else "、".join(sources)
    print(f"\n（检索范围：{scope_note}）\n思考中...\n")
    r = rag_chain.ask(question, sources=sources)
    print(r["answer"])
    if r["grounded"]:
        print("\n--- 参考来源（相似度 / 文件）---")
        for s in r["sources"]:
            loc = s["source"] + (f" 第{s['page']}页" if s.get("page") else "")
            print(f"  {s['score']:.3f}  {loc}")


def _mode_ingest():
    path = input("文件路径（拖进来即可，音视频首次会下载语音模型稍慢）: ").strip().strip('"').strip("'")
    if not path:
        return
    print("处理中...")
    r = rag_chain.ingest(path)
    if r["ok"]:
        print(f"[成功] 入库文件：{r['sources']}，新增 {r['chunks']} 个切片，"
              f"库内现共 {vectorstore.collection_count()} 条。")
    else:
        print(f"[失败] {r['error']}")


def _mode_scoped_ask():
    files = _show_files()
    if not files:
        return
    sel = input("\n选文件号（多个用逗号，如 1,3）: ").strip()
    try:
        idx = [int(x) - 1 for x in sel.split(",") if x.strip()]
        picked = [files[i] for i in idx]
    except (ValueError, IndexError):
        print("文件号不对，重来。")
        return
    if not picked:
        return
    q = input("问题: ").strip()
    if q:
        _ask(q, picked)


def _mode_global_ask():
    q = input("问题: ").strip()
    if q:
        _ask(q, None)


def main():
    actions = {"1": _mode_ingest, "2": _mode_scoped_ask, "3": _mode_global_ask, "4": _show_files}
    while True:
        print(MENU)
        c = input("选择: ").strip().lower()
        if c in ("q", "quit", "exit"):
            print("退出。")
            return
        action = actions.get(c)
        if action:
            action()
        else:
            print("无效选择，输入 1 / 2 / 3 / 4 / q")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n已退出。")
