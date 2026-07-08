"""
命令行入口：加载文档 / 召回测试 / 问答 三种模式。

用法:
    python main.py
"""

import sys

# 控制台编码兜底：遇到打不出的字符用 ? 替代，而不是让程序崩溃
# （Windows cmd 默认 GBK，课本里的上标、特殊符号可能超出其字符集）
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

import config


def mode_load():
    """加载文档 -> 切片 -> 向量化入库（增量）。"""
    import loaders
    import splitter
    import vectorstore

    path = input("输入文件或目录路径: ").strip().strip('"').strip("'")
    if not path:
        print("路径为空，已取消。")
        return
    try:
        docs = loaders.load_path(path)
    except loaders.DocumentLoadError as e:
        print(f"\n[加载失败] {e}")
        return

    chunks = splitter.split_documents(docs)
    print("正在向量化并写入 Chroma（首次可能较慢）...")
    try:
        n = vectorstore.add_documents(chunks)
    except Exception as e:
        print(f"\n[入库失败] 请检查本地 Embedding 模型下载、设备配置或 Chroma 目录权限。\n原始错误: {e}")
        return
    print(f"完成：本次入库 {n} 条，向量库当前共 {vectorstore.collection_count()} 条。")


def mode_recall():
    """召回测试：打印片段内容 + 相似度 + 来源。"""
    import rag_chain

    while True:
        question = input("\n输入测试问题（回车返回主菜单）: ").strip()
        if not question:
            return
        try:
            rag_chain.recall_test(question)
        except Exception as e:
            print(f"[检索失败] 请检查 Embedding 配置及向量库是否已有数据。\n原始错误: {e}")


def mode_qa():
    """RAG 问答：检索 + 教学风格生成。"""
    import rag_chain

    while True:
        question = input("\n学生提问（回车返回主菜单）: ").strip()
        if not question:
            return
        try:
            print("\n思考中...\n")
            answer = rag_chain.answer_question(question)
            print(answer)
        except Exception as e:
            print(f"[问答失败] 请检查 config.py 中 LLM 的 key/base_url/模型名是否正确。\n原始错误: {e}")


def mode_inspect():
    """查看库内容：按文件统计 + 导出全部切片为可读文本。"""
    import vectorstore

    total = vectorstore.collection_count()
    if total == 0:
        print("向量库是空的，请先在模式 1 中加载文档。")
        return
    print(f"\n向量库切片总数: {total}，按来源统计:")
    for source, count in sorted(vectorstore.dump_summary().items(), key=lambda x: -x[1]):
        print(f"  {count:>4} 条  {source}")

    if input("\n是否导出全部切片内容到文本文件？(y/回车跳过): ").strip().lower() == "y":
        out = vectorstore.export_to_file()
        print(f"已导出到 {out}，用记事本/VSCode 打开即可查看每条切片。")


def check_config():
    if not config.LLM_API_KEY or "REPLACE_ME" in config.LLM_API_KEY:
        print("\n[配置提醒] 未检测到 LLM_API_KEY 环境变量，"
              "问答生成会失败（加载文档和召回测试不受影响，embedding 是本地模型）。")


MENU = """
==============================
  教学 RAG 系统（Hybrid RAG v2）
==============================
  1. 加载文档（多格式解析 -> 切片 -> 入库）
  2. 召回测试（查看混合检索片段 + 分数 + 来源）
  3. 问答（Hybrid Retrieval + 教学讲解风格生成）
  4. 查看库内容（统计 + 导出为可读文本）
  q. 退出
"""


def main():
    check_config()
    actions = {"1": mode_load, "2": mode_recall, "3": mode_qa, "4": mode_inspect}
    while True:
        print(MENU)
        choice = input("选择模式: ").strip().lower()
        if choice in ("q", "quit", "exit"):
            print("再见。")
            return
        action = actions.get(choice)
        if action is None:
            print("无效选择，请输入 1 / 2 / 3 / q")
            continue
        action()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n已退出。")
        sys.exit(0)
