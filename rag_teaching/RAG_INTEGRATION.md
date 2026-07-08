# RAG 模块接入说明

你负责的模块边界：**资料入库 + RAG 检索 + 教学化问答**。前端或其他后端只需要调用 HTTP API，不需要关心 Chroma、BM25、Embedding、切片和 LLM prompt。

## 启动服务

```bash
cd rag_teaching
pip install -r requirements.txt
set LLM_API_KEY=你的key
python -m uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

接口文档：

```text
http://127.0.0.1:8000/docs
```

## 推荐接入流程

```text
1. POST /api/v1/ingest      上传/导入资料路径
2. GET  /api/v1/sources     获取资料列表，给前端做勾选
3. POST /api/v1/retrieve    只测检索证据，不调用 LLM
4. POST /api/v1/ask         正式问答，返回答案 + 引用 + reasoning_steps
```

## 1. 健康检查

```http
GET /api/v1/health
```

返回：

```json
{
  "status": "ok",
  "retrieval": "hybrid",
  "supported_formats": ["pdf", "docx", "pptx", "xlsx", "csv", "txt", "md", "mp3", "wav", "m4a", "mp4", "mov", "mkv"],
  "version": "0.2.0"
}
```

## 2. 资料入库

```http
POST /api/v1/ingest
Content-Type: application/json
```

请求：

```json
{
  "path": "D:/course/physics.pdf"
}
```

返回：

```json
{
  "ok": true,
  "sources": ["physics.pdf"],
  "chunks": 18,
  "error": null
}
```

说明：当前接口接收的是服务器本机文件路径。如果朋友做前端上传，需要先把文件保存到服务端目录，再把保存后的路径传给 `/ingest`。

## 3. 获取资料列表

```http
GET /api/v1/sources
```

返回：

```json
{
  "sources": ["physics.pdf", "lesson.docx"]
}
```

## 4. 只检索证据

这个接口不调用 LLM，适合调试 RAG 强度、展示引用来源、检查知识库有没有召回正确内容。

```http
POST /api/v1/retrieve
Content-Type: application/json
```

请求：

```json
{
  "question": "摩擦起电的本质是什么？",
  "sources": ["physics.pdf"],
  "k": 5
}
```

返回：

```json
{
  "question": "摩擦起电的本质是什么？",
  "retrieval_mode": "hybrid",
  "results": [
    {
      "source": "physics.pdf",
      "page": 3,
      "score": 0.82,
      "retrieval_mode": "hybrid",
      "content_preview": "Chemical changes and physical changes are two common ways matter can change..."
    }
  ]
}
```

## 5. 正式问答

```http
POST /api/v1/ask
Content-Type: application/json
```

请求：

```json
{
  "question": "摩擦起电的本质是什么？",
  "sources": ["physics.pdf"]
}
```

返回：

```json
{
  "answer": "摩擦起电的本质是电子发生了转移……",
  "grounded": true,
  "scope": ["physics.pdf"],
  "sources": [
    {
      "source": "physics.pdf",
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

前端建议展示：

- `answer`：主回答
- `sources`：参考资料卡片
- `reasoning_steps`：答辩/演示时展示，普通学生端可折叠
- `grounded=false`：提示用户补充资料或换问法

## RAG 强度评测

只测检索，不调用 LLM：

```bash
cd rag_teaching
python rag_quality.py
python rag_quality.py --json rag_quality_report.json
```

看这些指标：

- `Hit@1`：第一条就是正确片段的比例，越高越好。
- `Hit@3`：正确片段进入前三条的比例，适合判断实际问答是否能拿到证据。
- `Hit@k`：正确片段是否进入最终上下文。
- `MRR`：正确片段排得越靠前越高。
- `Grounded Rate`：通过相关性门控的比例，太高可能放进无关问题，太低可能过度保守。

比赛展示时建议说法：

> 我负责的是 RAG 可信知识底座：多格式资料解析、Chroma 语义检索、BM25 关键词检索、Hybrid Retrieval 融合、相关性门控和带引用问答。其他同学只需要通过 HTTP API 接入，不需要理解底层向量库和提示词细节。
