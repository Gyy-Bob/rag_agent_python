# 导入 dataclass 装饰器，用于定义数据类
from dataclasses import dataclass
# 从 langchain_text_splitters 导入递归字符切分器
from langchain_text_splitters import RecursiveCharacterTextSplitter
# 导入配置模块，读取切分块大小和重叠长度
from config import CHUNK_SIZE, CHUNK_OVERLAP
# 从 parsers 模块导入 Section 数据类
from parsers.document_parser import Section

# 定义一个切分后的文本块数据类，供向量化使用
@dataclass
class Chunk:
    # 文本块的正文内容
    content: str
    # 该文本块的标题路径
    title_path: str
    # 该文本块的业务领域标签
    domain: str
    # 该文本块在文档中的序号
    chunk_index: int

# 创建递归字符切分器，用于结构化分块中的长文本兜底
def build_splitter(chunk_size=None, chunk_overlap=None):
    # 若未指定块大小则使用配置值
    size = chunk_size if chunk_size is not None else CHUNK_SIZE
    # 若未指定重叠长度则使用配置值
    overlap = chunk_overlap if chunk_overlap is not None else CHUNK_OVERLAP
    # 创建并返回递归切分器，分隔符按语义边界从大到小排列
    return RecursiveCharacterTextSplitter(
        # 每个块的最大字符数
        chunk_size=size,
        # 相邻块的重叠字符数
        chunk_overlap=overlap,
        # 按段落、换行、中文句号、英文句号等边界切分
        separators=["\n\n", "\n", "。", "！", "？", "；", ". ", "! ", "? ", "; ", "，", ", ", " ", ""],
        # 切分时保留分隔符
        keep_separator=True,
        # 不在开头追加空白
        strip_whitespace=True,
    )

# 将章节列表切分为带标题路径和 domain 的文本块列表
def split_sections(sections, domain=""):
    # 创建递归切分器
    splitter = build_splitter()
    # 初始化文本块列表
    chunks = []
    # 遍历每个章节
    for section in sections:
        # 取得章节标题路径
        title_path = section.title_path
        # 取得章节正文
        content = section.content
        # 若正文为空则跳过该章节
        if not content:
            # 跳过空章节
            continue
        # 若正文长度不超过块大小，整章作为一个块
        if len(content) <= CHUNK_SIZE:
            # 添加一个完整章节块
            sub_texts = [content]
        # 若正文过长，使用递归切分器兜底切分
        else:
            # 递归切分长文本
            sub_texts = splitter.split_text(content)
        # 遍历切分后的子文本
        for sub_text in sub_texts:
            # 构造带标题路径前缀的向量文本，保留语义边界信息
            vector_text = build_vector_text(title_path, sub_text)
            # 只有非空文本才加入块列表
            if vector_text.strip():
                # 添加一个文本块
                chunks.append(Chunk(
                    # 文本块内容
                    content=vector_text,
                    # 标题路径
                    title_path=title_path,
                    # 业务领域标签
                    domain=domain or "",
                    # 当前块序号，用列表长度作为索引
                    chunk_index=len(chunks),
                ))
    # 返回文本块列表
    return chunks

# 将标题路径拼接到正文前面，形成带语义边界的向量文本
def build_vector_text(title_path, content):
    # 若有标题路径，拼接标题和内容
    if title_path:
        # 返回带标题路径前缀的文本
        return f"【标题路径：{title_path}】\n{content}"
    # 无标题路径直接返回正文
    return content
