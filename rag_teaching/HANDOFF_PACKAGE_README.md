# RAG 模块交付说明

这份包是给外部系统接入用的 RAG 后端模块，边界是：

- 多格式资料解析
- 文档/视频/音频/图片入库
- Chroma 向量索引
- BM25 + 向量混合检索
- rerank 和去重
- 召回测试接口
- 接入 LLM 后的教学化问答接口

前端或其他后端不需要关心切块、OCR、ASR、embedding、Chroma 和 prompt 细节，只需要通过 HTTP API 调用。

## 一、支持格式

当前支持：

- 文档：PDF、DOCX、PPTX、TXT、Markdown
- 表格：XLSX、CSV
- 视频：MP4、MOV、MKV
- 音频：MP3、WAV、M4A
- 图片：PNG、JPG、JPEG、WEBP、BMP、TIF、TIFF

图片会通过 PaddleOCR 提取文字后入库；视频/音频会先通过本地 faster-whisper 转写，再进入同一套 RAG 链路。

## 二、安装

建议新建虚拟环境：

```bash
cd rag_teaching
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

如果处理图片，首次运行 PaddleOCR 可能需要下载 OCR 模型权重。下载后会缓存在本机，不需要每次重新下载。

如果处理视频/音频，首次运行 faster-whisper 可能需要下载 Whisper 模型。

## 三、启动

```bash
cd rag_teaching
set CHROMA_PERSIST_DIR=.\chroma_db
set COLLECTION_NAME=teaching_kb
set HF_HOME=%USERPROFILE%\.cache\huggingface
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

启动后打开：

```text
http://127.0.0.1:8000/docs
```

## 四、可选 LLM 配置

只做检索测试时不需要 LLM key。

如果要调用 `/api/v1/ask` 生成最终回答，需要配置 OpenAI-compatible 接口，例如 DeepSeek：

```bash
set LLM_API_KEY=你的key
set LLM_BASE_URL=https://api.deepseek.com/v1
set LLM_MODEL=deepseek-chat
```

不要把 key 写进代码或提交到仓库。

## 五、主要接口

### 1. 健康检查

```http
GET /api/v1/health
```

返回系统状态和支持格式。

### 2. 资料入库

```http
POST /api/v1/ingest
Content-Type: application/json
```

请求：

```json
{
  "path": "D:/uploads/lesson.pdf"
}
```

返回：

```json
{
  "ok": true,
  "sources": ["lesson.pdf"],
  "chunks": 18,
  "error": null
}
```

说明：当前接口接收服务端本机文件路径。如果朋友那边有前端上传，需要先把文件保存到后端目录，再把保存后的路径传给 `/api/v1/ingest`。

### 3. 资料列表

```http
GET /api/v1/sources
```

用于前端展示可勾选资料。

### 4. 只检索不生成

```http
POST /api/v1/retrieve
Content-Type: application/json
```

请求：

```json
{
  "question": "五年级数学求阴影部分面积怎么讲？",
  "sources": ["math_image.jpg"],
  "k": 5
}
```

这个接口用于测试 RAG 强度，返回 top score、来源和内容预览，不调用 LLM。

### 5. 正式问答

```http
POST /api/v1/ask
Content-Type: application/json
```

请求：

```json
{
  "question": "请根据资料解释热机效率。",
  "sources": ["physics_video.mp4"]
}
```

返回包括：

- `answer`
- `grounded`
- `sources`
- `top_score`
- `reasoning_steps`

## 六、接入建议

推荐朋友按下面流程接：

1. 前端上传文件到业务后端。
2. 业务后端保存文件，得到本机路径。
3. 调用 RAG 的 `/api/v1/ingest`。
4. 前端调用 `/api/v1/sources` 获取资料列表。
5. 用户提问时调用 `/api/v1/retrieve` 或 `/api/v1/ask`。
6. 前端展示答案、引用来源、top score 和命中的资料片段。

如果只想把 RAG 当成一个独立服务，建议保持 HTTP API 边界，不要直接在朋友项目里改 Chroma 或 loader 内部代码。

## 七、当前已验证能力

当前实测已经跑通：

- PDF 试卷召回
- DOCX 试卷召回
- 中文教学视频 ASR 后召回
- 英文 PDF/DOCX 资料召回
- 图片 OCR 后召回
- 多资料混合库 top1 命中
- 重复文件去重
- Chroma + BM25 hybrid retrieval
- rerank
- no-bull-explain 教学风格生成入口

详细说明见：

- `RAG_TOPSCORE_AND_COMPETITION_DESIGN.md`
- `RAG_INTEGRATION.md`
- `README.md`

## 八、交付包没有包含什么

为了避免包太大、污染朋友环境，本交付包默认不包含：

- `test_data/` 大体积测试素材
- `data/paddlex_cache/` OCR 模型缓存
- `data/ocr_home/` 本地 OCR 缓存
- `chroma_*` 测试向量库
- `__pycache__`
- `.pytest_cache`

朋友拿到包后应在自己的环境重新 ingest 自己的资料，生成自己的 Chroma 库。

## 九、比赛表达

这个 RAG 模块的定位是：

> 面向教师个人资料库的多模态教育 RAG 引擎。

它不是大而全教育平台，而是解决教师资料格式杂、查找慢、AI 难以可靠引用的问题。通过轻量但完整的 RAG 链路，把 PDF、DOCX、视频、音频、图片统一变成可检索、可引用、可解释的教学知识库。
