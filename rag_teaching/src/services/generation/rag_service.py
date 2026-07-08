from __future__ import annotations

import os
import json
import urllib.error
import urllib.request

import config
from src.schemas.documents import RetrievedChunk

PROMPT_TEMPLATE = """你是一位面向学生的知识点讲解老师。请严格按照下面的教学讲解风格要求，\
基于提供的知识片段回答学生的问题。

## 教学讲解风格要求
{skill_content}

## 检索到的知识片段
{context}

## 学生的问题
{question}

## 回答要求
1. 只依据上面的知识片段作答，片段中没有的内容不要编造；
2. 如果知识片段不足以回答问题，明确告诉学生「资料中没有找到相关内容」，并说明片段里有哪些相近的内容；
3. 讲解风格必须遵循上面的「教学讲解风格要求」。

请开始讲解："""

_DEFAULT_SKILL = """- 先用一句话给出核心结论，再展开解释
- 用贴近生活的类比帮助理解，避免堆砌术语
- 讲解结构：是什么 -> 为什么 -> 怎么用
- 最后用 1~2 句话总结要点"""


def strip_frontmatter(text: str) -> str:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[end + 4:].strip()
    return text


def load_skill_content() -> str:
    path = config.SKILL_FILE
    if os.path.isfile(path):
        for encoding in ("utf-8", "gbk"):
            try:
                with open(path, "r", encoding=encoding) as f:
                    content = f.read().strip()
                if content:
                    return strip_frontmatter(content)
                break
            except (UnicodeDecodeError, UnicodeError):
                continue
    print(f"[提示] 未找到教学风格文件 {path}，使用内置默认讲解风格。")
    return _DEFAULT_SKILL


def format_chunks(chunks: list[RetrievedChunk]) -> str:
    parts = []
    for i, chunk in enumerate(chunks, 1):
        loc = f"{chunk.source} 第{chunk.page}页" if chunk.page else chunk.source
        if chunk.sheet:
            loc += f" 工作表「{chunk.sheet}」"
        parts.append(f"[片段{i}] （来源: {loc}）\n{chunk.content}")
    return "\n\n".join(parts)


def task_instruction(question: str) -> str:
    summary_terms = ("总结", "摘要", "概括", "主要内容", "列出", "复习问题")
    if any(term in question for term in summary_terms):
        return (
            "输出要求：这是摘要/整理类任务。请直接给出完整、连续、可展示的结果；"
            "不要写“停下来确认”“等待用户回复”“请先思考”“你同意吗”等互动暂停语；"
            "如果用户要求列出问题，请直接列出问题和简短参考要点。"
        )
    return (
        "输出要求：这是教学问答类任务。可以用简洁的启发式讲解，但不要要求用户中途回复；"
        "一次性给出完整答案。"
    )


def get_llm():
    if not config.LLM_API_KEY:
        raise RuntimeError("未配置 LLM_API_KEY，请先设置环境变量或在本地配置生成模型 key。")

    try:
        from langchain_core.output_parsers import StrOutputParser
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_openai import ChatOpenAI
    except ImportError:
        return OpenAICompatibleHTTPClient()

    llm = ChatOpenAI(
        api_key=config.LLM_API_KEY,
        base_url=config.LLM_BASE_URL,
        model=config.LLM_MODEL,
        temperature=0.3,
    )
    prompt = ChatPromptTemplate.from_template(PROMPT_TEMPLATE)
    return prompt | llm | StrOutputParser()


class OpenAICompatibleHTTPClient:
    """Minimal OpenAI-compatible chat client used when langchain_openai is absent."""

    def invoke(self, values: dict) -> str:
        prompt = PROMPT_TEMPLATE.format(**values)
        url = config.LLM_BASE_URL.rstrip("/") + "/chat/completions"
        payload = {
            "model": config.LLM_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3,
        }
        request = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {config.LLM_API_KEY}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"LLM API request failed: HTTP {e.code} {detail}") from e
        return data["choices"][0]["message"]["content"]


class RAGGenerationService:
    def generate(self, question: str, chunks: list[RetrievedChunk]) -> str:
        chain = get_llm()
        guided_question = f"{question}\n\n{task_instruction(question)}"
        return chain.invoke({
            "skill_content": load_skill_content(),
            "context": format_chunks(chunks),
            "question": guided_question,
        })
