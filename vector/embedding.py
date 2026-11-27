# 从 dashscope 库导入 TextEmbedding 类，用于调用阿里云百炼向量模型
from dashscope import TextEmbedding
# 导入配置模块，读取 API Key 和模型名称
from config import DASHSCOPE_API_KEY, EMBEDDING_MODEL

# 定义向量化的批次大小，text-embedding-v3 单次最多提交 10 条文本
BATCH_SIZE = 10

# 将文本列表批量转成向量，返回与输入等长的向量列表
def embed_texts(texts):
    # 若输入为空列表，直接返回空列表
    if not texts:
        # 返回空列表
        return []
    # 初始化结果向量列表
    all_embeddings = []
    # 按批次大小切分文本列表
    for start in range(0, len(texts), BATCH_SIZE):
        # 取得当前批次的文本
        batch = texts[start:start + BATCH_SIZE]
        # 调用阿里云百炼向量接口
        response = TextEmbedding.call(
            # 指定向量模型
            model=EMBEDDING_MODEL,
            # 传入当前批次文本
            input=batch,
            # 传入 API Key
            api_key=DASHSCOPE_API_KEY,
        )
        # 若接口返回状态不是成功，抛出异常
        if response.status_code != 200:
            # 抛出带错误信息的异常
            raise RuntimeError(f"向量化失败：{response.message}")
        # 从响应中取出嵌入结果列表
        embeddings = response.output["embeddings"]
        # 按 text_index 排序，保证与输入顺序一致
        embeddings.sort(key=lambda item: item["text_index"])
        # 将当前批次向量加入结果列表
        all_embeddings.extend(item["embedding"] for item in embeddings)
    # 返回全部向量
    return all_embeddings

# 将单条文本转成向量
def embed_one(text):
    # 调用批量向量化接口并取第一条结果
    return embed_texts([text])[0]
