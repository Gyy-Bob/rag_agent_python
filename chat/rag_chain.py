# 从 langchain_openai 导入 ChatOpenAI 类，用它调用 DeepSeek 兼容接口
from langchain_openai import ChatOpenAI
# 从 langchain_core.prompts 导入 PromptTemplate 类，用于填充配置中的提示词模板
from langchain_core.prompts import PromptTemplate
# 从 langchain_core.messages 导入消息类，用于构造多模态消息
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
# 导入配置模块，读取模型、接口地址与检索参数
from config import (
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    CHAT_MODEL,
    TOP_K_DEFAULT,
)
# 从 prompts_config 导入 Prompt 模板
from prompts_config import RAG_SYSTEM_PROMPT, RAG_USER_PROMPT
# 从 vector.embedding 导入单条向量化函数
from vector.embedding import embed_one
# 从 vector.chroma_client 导入检索函数
from vector.chroma_client import query_by_vector
# 导入记忆数据访问层
from chat import memory_store

# 创建对话大模型实例
def get_chat_model(streaming=True):
    # 创建并返回 ChatOpenAI 实例
    return ChatOpenAI(
        # 对话模型名称
        model=CHAT_MODEL,
        # DeepSeek API Key
        api_key=DEEPSEEK_API_KEY,
        # DeepSeek 兼容接口地址
        base_url=DEEPSEEK_BASE_URL,
        # 是否启用流式输出
        streaming=streaming,
        # 温度参数
        temperature=0.2,
    )

# 把检索结果拼成带编号的参考资料文本
def format_context(results):
    # 取得文档内容列表
    documents = results.get("documents", [[]])[0]
    # 取得元数据列表
    metadatas = results.get("metadatas", [[]])[0]
    # 初始化片段列表
    parts = []
    # 遍历检索到的片段
    for index, document in enumerate(documents, start=1):
        # 取得当前片段的元数据
        metadata = metadatas[index - 1] if index - 1 < len(metadatas) else {}
        # 取得文件名
        file_name = metadata.get("file_name", "未知文件")
        # 取得标题路径
        title_path = metadata.get("title_path", "")
        # 取得文档 ID
        document_id = metadata.get("document_id", "")
        # 构造带编号的片段文本
        parts.append(
            # 编号与来源信息
            f"[来源{index}] 文件：{file_name}；标题路径：{title_path}；文档ID：{document_id}\n{document}"
        )
    # 用空行拼接全部片段
    return "\n\n".join(parts)

# 把检索结果转成前端可展示的来源列表
def format_sources(results):
    # 取得文档内容列表
    documents = results.get("documents", [[]])[0]
    # 取得元数据列表
    metadatas = results.get("metadatas", [[]])[0]
    # 初始化来源列表
    sources = []
    # 遍历检索到的片段
    for index, document in enumerate(documents, start=1):
        # 取得当前片段的元数据
        metadata = metadatas[index - 1] if index - 1 < len(metadatas) else {}
        # 追加来源信息
        sources.append({
            # 来源编号
            "index": index,
            # 文档主键
            "document_id": metadata.get("document_id"),
            # 文件名
            "file_name": metadata.get("file_name", ""),
            # 标题路径
            "title_path": metadata.get("title_path", ""),
            # 知识库 ID，仅用于来源标识
            "kb_id": metadata.get("kb_id", ""),
            # 片段原文
            "content": document,
        })
    # 返回来源列表
    return sources

# 构造 LangChain 消息列表，包含系统提示、历史记忆和当前问题
def build_messages(question, context, memories, images=None, enable_search=False):
    # 用配置模板创建系统提示词模板
    system_template = PromptTemplate.from_template(RAG_SYSTEM_PROMPT)
    # 把 context 填入系统提示词模板
    system_text = system_template.format(context=context)
    # 用配置模板创建用户提示词模板
    user_template = PromptTemplate.from_template(RAG_USER_PROMPT)
    # 把 question 填入用户提示词模板
    user_text = user_template.format(question=question)
    # 初始化消息列表，先加入系统消息
    messages = [SystemMessage(content=system_text)]
    # 加入记忆使用说明，区分事实性结论与对话历史本身
    messages.append(SystemMessage(
        content="此前对话历史用于理解上下文、指代关系以及回答关于对话历史本身的问题；涉及知识性事实的结论仍须严格依据 <参考资料>。"
    ))
    # 遍历历史记忆，还原对话上下文
    for memory in memories:
        # 若记忆是摘要，作为系统消息加入
        if memory["role"] == "system":
            # 加入摘要消息
            messages.append(SystemMessage(content=f"以下是此前对话的摘要：\n{memory['content']}"))
        # 若记忆是用户消息
        elif memory["role"] == "user":
            # 加入用户消息
            messages.append(HumanMessage(content=memory["content"]))
        # 若记忆是助手消息
        elif memory["role"] == "assistant":
            # 加入助手消息
            messages.append(AIMessage(content=memory["content"]))
    # 若开启联网搜索，在用户提示词后追加提示
    if enable_search:
        # 追加联网提示
        user_text += "\n（已开启联网搜索，如参考资料不足请说明。）"
    # 若没有图片，直接加入纯文本用户消息
    if not images:
        # 加入用户消息
        messages.append(HumanMessage(content=user_text))
    # 若有图片，构造多模态消息内容
    else:
        # 初始化多模态内容列表
        content = [{"type": "text", "text": user_text}]
        # 遍历图片列表
        for image in images:
            # 追加图片内容
            content.append({"type": "image_url", "image_url": {"url": image}})
        # 加入多模态用户消息
        messages.append(HumanMessage(content=content))
    # 返回完整消息列表
    return messages

# 在所有知识库中检索参考资料，返回拼好的上下文与来源列表
def retrieve_context(question, top_k=TOP_K_DEFAULT):
    # 把问题转成查询向量
    query_embedding = embed_one(question)
    # 不按知识库过滤，检索所有知识库
    results = query_by_vector(query_embedding, kb_id=None, top_k=top_k)
    # 把检索结果拼成参考资料文本
    context = format_context(results)
    # 把检索结果转成来源列表
    sources = format_sources(results)
    # 返回上下文与来源列表
    return context, sources

# 流式生成回答，逐段产出文本
async def stream_answer(session_uuid, question, context, images=None, enable_search=False):
    # 读取该会话的历史记忆
    memories = memory_store.list_memories(session_uuid)
    # 构造消息列表
    messages = build_messages(question, context, memories, images, enable_search)
    # 获取流式模型实例
    model = get_chat_model(streaming=True)
    # 逐段产出模型生成的内容
    async for chunk in model.astream(messages):
        # 若片段有文本则产出
        if chunk.content:
            # 产出文本片段
            yield chunk.content
