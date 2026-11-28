# 导入 os 模块，用于读取环境变量
import os
# 从 pathlib 导入 Path，用于拼接绝对路径
from pathlib import Path
# 从 dotenv 导入 load_dotenv，用于加载 .env 文件
from dotenv import load_dotenv

# 计算项目根目录，即本文件所在目录
BASE_DIR = Path(__file__).resolve().parent
# 加载根目录下的 .env 配置文件
load_dotenv(BASE_DIR / ".env")

# 阿里云百炼向量模型的 API Key
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
# 阿里云百炼向量模型名称
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-v3")

# DeepSeek 大模型的 API Key
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
# DeepSeek 大模型名称
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
# DeepSeek 的 OpenAI 兼容接口地址
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

# MySQL 主机地址
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
# MySQL 端口
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
# MySQL 用户名
MYSQL_USER = os.getenv("MYSQL_USER", "root")
# MySQL 密码
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
# MySQL 数据库名
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "rag_agent")

# Chroma 向量库持久化目录，拼成绝对路径
CHROMA_PERSIST_DIR = str(BASE_DIR / os.getenv("CHROMA_PERSIST_DIR", "./chroma_db"))
# Chroma 集合名称
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "kb_chunks")

# 本地文件存储根目录，拼成绝对路径
UPLOAD_DIR = BASE_DIR / os.getenv("UPLOAD_DIR", "./uploads")
# 文本切分的块大小
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
# 文本切分的重叠长度
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))

# 支持的文档扩展名到格式的映射
SUPPORTED_FORMATS = {
    # Word 文档
    ".docx": "docx",
    # PDF 文档
    ".pdf": "pdf",
    # 纯文本
    ".txt": "txt",
    # Markdown 文档
    ".md": "md",
    # Excel 表格
    ".xlsx": "xlsx",
    # CSV 表格
    ".csv": "csv",
}

# 各格式对应的 HTTP Content-Type，用于在线查看和下载
CONTENT_TYPES = {
    # Word 文档
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    # PDF 文档
    "pdf": "application/pdf",
    # 纯文本
    "txt": "text/plain; charset=utf-8",
    # Markdown 文档
    "md": "text/markdown; charset=utf-8",
    # Excel 表格
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    # CSV 表格
    "csv": "text/csv; charset=utf-8",
}

# 对话大模型名称，按需求默认 deepseek-flash
CHAT_MODEL = os.getenv("CHAT_MODEL", "deepseek-flash")
# 记忆压缩模型名称，使用阿里云百炼 qwen3.8-flash
COMPRESS_MODEL = os.getenv("COMPRESS_MODEL", "qwen3.8-flash")
# 阿里云百炼 OpenAI 兼容接口地址，用于调用压缩模型
DASHSCOPE_BASE_URL = os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
# 触发记忆压缩的历史条数阈值，默认 100 条
MEMORY_COMPRESS_THRESHOLD = int(os.getenv("MEMORY_COMPRESS_THRESHOLD", "100"))
# 压缩时保留不被压缩的最近记忆条数，默认 10 条
MEMORY_KEEP_RECENT = int(os.getenv("MEMORY_KEEP_RECENT", "10"))
# 联网搜索默认开关，默认关闭
ENABLE_SEARCH_DEFAULT = os.getenv("ENABLE_SEARCH_DEFAULT", "false").lower() == "true"
# 向量检索默认返回的片段数量
TOP_K_DEFAULT = int(os.getenv("TOP_K_DEFAULT", "5"))
# 向量检索允许的最大片段数量
TOP_K_MAX = int(os.getenv("TOP_K_MAX", "20"))

# 确保本地文件存储根目录存在
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
