"""
集中配置：API key / base_url / 模型名 / RAG 参数
============================================================
使用前请通过环境变量配置 LLM_API_KEY。

- LLM（生成）走 OpenAI 兼容 API（DeepSeek / MiniMax）
- Embedding（向量化）用 HuggingFace 开源模型【本地推理】，
  文档内容不出本机，只有问答时检索到的片段会发给 LLM。
============================================================
"""

import os

# ---------- LLM（生成模型，如 DeepSeek / MiniMax） ----------
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")

# ---------- Embedding（本地开源模型，不走 API） ----------
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-large-zh-v1.5")   # 中文检索效果好；显存/内存紧张可换 "BAAI/bge-small-zh-v1.5"
EMBEDDING_DEVICE = os.getenv("EMBEDDING_DEVICE", "cpu")                    # 有 NVIDIA 显卡且装了 CUDA 版 torch 可改 "cuda"
# bge 系列官方建议：检索类查询前加这句指令能提升召回效果
BGE_QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："
# 国内下载 HuggingFace 模型的镜像（首次运行自动下载模型权重用）；
# 网络能直连 huggingface.co 的话可以留空 ""
HF_MIRROR = os.getenv("HF_MIRROR", "https://hf-mirror.com")

# ---------- 音频/视频转文字（本地 Whisper，不走 API） ----------
# 音频/视频先用本地 faster-whisper 转成文字，再走和文档一样的切片/索引流程。
# 视频会自动抽取音轨，无需单独装 ffmpeg（PyAV 已内置）。
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")          # tiny/base/small/medium/large-v3；
                                # base 最轻快，中文内容多、要更准可换 "small" 或 "medium"（模型更大）
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")          # 有 NVIDIA 显卡可改 "cuda"
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")   # cpu 用 int8 最快；cuda 可用 "float16"

# ---------- 向量库 ----------
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")     # Chroma 本地持久化目录
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "teaching_kb")           # 集合名

# ---------- 切片参数 ----------
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
MEDIA_CHUNK_SIZE = 200
MEDIA_CHUNK_OVERLAP = 50
EXCEL_ROWS_PER_CHUNK = 15              # Excel 每个切片包含的数据行数（表头信息每片都会带上）

# ---------- 检索参数 ----------
TOP_K = 5                              # 召回条数
# 相关性阈值：问答时若召回的最高相似度低于此值，判定「知识库里没有」，
# 不把无关片段喂给 LLM。取值依据实测：库内问题 top1 普遍 0.48~0.69，
# 库外问题 top1 约 0.31，故 0.40 能拦住库外、放行库内。
RELEVANCE_THRESHOLD = 0.40
HYBRID_VECTOR_WEIGHT = 0.65
HYBRID_BM25_WEIGHT = 0.35
BM25_K1 = 1.5
BM25_B = 0.75

# ---------- API ----------
API_TITLE = "Education RAG Teaching Assistant"
API_VERSION = "0.2.0"

# ---------- 教学讲解风格 skill ----------
# 问答时会读取这个文件的内容，填入 prompt 的 {skill_content} 变量。
# teaching_skill.md 随包自带（no-bull-explain 教学方法论），换风格直接改这个文件。
SKILL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "teaching_skill.md")
