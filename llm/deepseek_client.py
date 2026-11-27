# 从 openai 库导入 OpenAI 类，DeepSeek 兼容 OpenAI 接口协议
from openai import OpenAI
# 导入配置模块，读取 DeepSeek 的 Key、模型和接口地址
from config import DEEPSEEK_API_KEY, DEEPSEEK_MODEL, DEEPSEEK_BASE_URL

# 创建 DeepSeek 客户端实例
def get_client():
    # 创建并返回兼容 OpenAI 协议的客户端
    return OpenAI(
        # DeepSeek API Key
        api_key=DEEPSEEK_API_KEY,
        # DeepSeek 接口地址
        base_url=DEEPSEEK_BASE_URL,
    )

# 调用 DeepSeek 生成回答，当前阶段预留给后续问答接口使用
def chat(messages):
    # 获取客户端
    client = get_client()
    # 调用对话接口
    response = client.chat.completions.create(
        # 指定模型
        model=DEEPSEEK_MODEL,
        # 传入对话消息
        messages=messages,
    )
    # 返回模型生成的文本内容
    return response.choices[0].message.content
