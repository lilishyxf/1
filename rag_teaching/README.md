# 教学 RAG 智能助教

这是一个面向教育细分场景的可信 RAG 后端：教师上传课程资料，系统解析成知识切片，学生围绕资料提问，系统通过混合检索找到证据，再按 `no-bull-explain` 教学风格生成带出处的讲解。

项目目标不是做大而全平台，而是把一个小而实用的教育痛点做扎实：课件、教案、表格、音视频资料很多，学生问的问题需要能追溯到原始资料，老师也需要看到系统到底“根据什么回答”。

## 架构亮点

```text
PDF / DOCX / PPTX / XLSX / CSV / TXT / Markdown / Audio / Video
  -> 多格式解析
  -> 教学友好切片
  -> Chroma 向量索引
  -> BM25 关键词索引
  -> Hybrid Retrieval 混合召回
  -> 相关性门控
  -> 教学风格生成
  -> 答案 + 引用来源 + reasoning_steps
```

相比普通“向量库 + LLM”问答链路，本项目新增了三层更容易体现 RAG 架构思想的能力：

- **多格式知识入口**：支持 PDF、DOCX、PPTX、XLSX、CSV、TXT、Markdown、音频和视频，音视频会先用本地 Whisper 转写。
- **Chroma + BM25 混合检索**：Chroma 负责语义相似，BM25 负责精确术语命中，例如“摩擦起电”“电流表”“库仑”等课程关键词。
- **轻量 Agentic RAG**：显式执行问题校验、混合检索、相关性判断、教学化生成，并返回 `reasoning_steps`，方便比赛展示系统不是盲目聊天。

## 环境准备

```bash
cd rag_teaching
pip install -r requirements.txt
```

配置生成模型密钥，建议使用环境变量，不要把 key 写进代码：

```bash
set LLM_API_KEY=你的key
set LLM_BASE_URL=https://api.deepseek.com/v1
set LLM_MODEL=deepseek-chat
```

首次运行会自动下载本地 embedding 模型 `BAAI/bge-large-zh-v1.5`。首次处理音频/视频时会下载 Whisper 模型。

## API 服务

```bash
cd rag_teaching
python -m uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

启动后打开：

- `http://127.0.0.1:8000/docs`
- `GET /api/v1/health`
- `POST /api/v1/ingest`
- `GET /api/v1/sources`
- `POST /api/v1/ask`
- `POST /api/v1/retrieve`
- `POST /api/v1/recall-test`

提问示例：

```json
{
  "question": "摩擦起电的本质是什么？",
  "sources": ["课本.pdf"]
}
```

返回结构示例：

```json
{
  "answer": "……",
  "grounded": true,
  "scope": ["课本.pdf"],
  "sources": [
    {
      "source": "课本.pdf",
      "page": 3,
      "score": 0.82,
      "retrieval_mode": "hybrid"
    }
  ],
  "retrieval_mode": "hybrid",
  "top_score": 0.82,
  "reasoning_steps": [
    "识别为课程资料问答请求",
    "使用混合检索召回 5 个片段",
    "相关性门控通过：最高相关度 0.82，阈值 0.40",
    "基于 5 个高相关片段生成教学讲解"
  ]
}
```

## Python 接入

旧接口仍然保留：

```python
from rag_chain import ingest, ask
from vectorstore import list_sources

ingest("上传的文件路径.pdf")
files = list_sources()
result = ask("摩擦起电的本质是什么？", sources=["课本.pdf"])

print(result["answer"])
print(result["sources"])
print(result["reasoning_steps"])
```

给队友接入时，直接发这份接口文档：[RAG_INTEGRATION.md](RAG_INTEGRATION.md)。

## 命令行管理

```bash
python main.py
```

- 模式 1：加载文档
- 模式 2：召回测试
- 模式 3：问答
- 模式 4：查看库内容

## 支持格式

- 文档：PDF、DOCX、PPTX、TXT、Markdown
- 表格：XLSX、CSV
- 媒体：MP3、WAV、M4A、MP4、MOV、MKV 等
- 老格式：PPT/DOC/XLS 会尝试通过 Microsoft Office COM 或 LibreOffice 转换

扫描件 PDF 或图片型课件无法直接抽取文字，需要先 OCR。

## 文件结构

```text
config.py                         配置：模型、阈值、混合检索权重
loaders.py                        多格式解析
splitter.py                       教学友好切片
vectorstore.py                    Chroma 向量库与切片导出
rag_chain.py                      兼容入口：ingest / ask / recall_test
src/schemas/                      结构化请求和响应
src/services/retrieval/bm25.py    本地 BM25 关键词检索
src/services/retrieval/hybrid.py  Chroma + BM25 融合检索
src/services/agents/agentic_rag.py 轻量 Agentic RAG 编排
src/services/generation/          教学风格生成
src/api/                          FastAPI 路由与 app factory
teaching_skill.md                 no-bull-explain 教学讲解风格
chroma_db/                        Chroma 本地持久化目录
```

## 质量评估

```bash
python eval.py
python rag_quality.py
python -m pytest tests -v
```

当前测试覆盖：

- schema 结构
- BM25 关键词检索
- Hybrid Retrieval 融合与 source 过滤
- Agentic RAG 相关性门控
- API health 架构摘要

## 已知边界

- 生成环节会把召回片段发送给配置的 LLM 服务商；如需全链路本地，可把 `LLM_BASE_URL` 指向本地 Ollama/OpenAI-compatible 服务。
- Chroma 仍是主向量库，本阶段没有引入 OpenSearch/PostgreSQL/Airflow/Langfuse，以保证比赛 demo 轻量稳定。
- 相关性阈值默认 `0.40`，换知识库后建议结合 `eval.py` 重新标定。
