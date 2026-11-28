# 从 openai 库导入 OpenAI 类，用兼容接口调用阿里云百炼压缩模型
from openai import OpenAI
# 导入配置模块，读取百炼 Key、接口地址和压缩参数
from config import (
    DASHSCOPE_API_KEY,
    DASHSCOPE_BASE_URL,
    COMPRESS_MODEL,
    MEMORY_COMPRESS_THRESHOLD,
    MEMORY_KEEP_RECENT,
)
# 导入 Prompt 配置，读取压缩提示词模板
from prompts_config import MEMORY_COMPRESS_PROMPT
# 导入记忆数据访问层
from chat import memory_store

# 创建阿里云百炼兼容接口客户端
def get_client():
    # 创建并返回 OpenAI 兼容客户端
    return OpenAI(
        # 百炼 API Key
        api_key=DASHSCOPE_API_KEY,
        # 百炼兼容接口地址
        base_url=DASHSCOPE_BASE_URL,
    )

# 检查记忆条数并在超阈值时执行压缩，返回是否发生了压缩
def ensure_memory_budget(session_uuid):
    # 统计当前会话的记忆条数
    count = memory_store.count_memories(session_uuid)
    # 若未超过阈值则不处理
    if count <= MEMORY_COMPRESS_THRESHOLD:
        # 返回未压缩
        return False
    # 计算需要压缩的条数，即总数减去保留的最近条数
    compress_count = count - MEMORY_KEEP_RECENT
    # 若需要压缩的条数小于等于零则不处理
    if compress_count <= 0:
        # 返回未压缩
        return False
    # 取出最早的一批记忆
    old_memories = memory_store.fetch_old_memories(session_uuid, compress_count)
    # 若没有取到记忆则不处理
    if not old_memories:
        # 返回未压缩
        return False
    # 把记忆拼成文本，每行一条
    memory_text = "\n".join(
        # 拼接角色和内容
        f"[{memory['role']}] {memory['content']}"
        # 遍历旧记忆列表
        for memory in old_memories
    )
    # 把文本填入压缩提示词模板
    prompt = MEMORY_COMPRESS_PROMPT.format(memory_text=memory_text)
    # 获取百炼客户端
    client = get_client()
    # 调用压缩模型生成摘要
    response = client.chat.completions.create(
        # 指定压缩模型
        model=COMPRESS_MODEL,
        # 传入压缩提示词
        messages=[{"role": "user", "content": prompt}],
    )
    # 取得摘要文本
    summary = response.choices[0].message.content
    # 取得待删除记忆的主键列表
    old_ids = [memory["id"] for memory in old_memories]
    # 在同一事务中删除旧记忆并写入摘要
    memory_store.replace_with_summary(session_uuid, old_ids, summary)
    # 返回已压缩
    return True
