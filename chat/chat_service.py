# 导入 json 模块，用于构造 SSE 事件文本
import json
# 导入配置模块，读取标题生成所需的模型配置
from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, CHAT_MODEL
# 从 langchain_openai 导入 ChatOpenAI 类，用于生成会话标题
from langchain_openai import ChatOpenAI
# 从 prompts_config 导入会话标题提示词
from prompts_config import SESSION_TITLE_PROMPT
# 导入会话数据访问层
from chat import session_store
# 导入记忆数据访问层
from chat import memory_store
# 导入记忆压缩模块
from chat import memory_compressor
# 导入 RAG 对话链
from chat import rag_chain

# 构造一条 SSE 事件文本
def build_event(event_name, data):
    # 把数据字典序列化为 JSON 字符串
    payload = json.dumps(data, ensure_ascii=False)
    # 拼接事件名与数据，按 SSE 格式返回
    return f"event: {event_name}\ndata: {payload}\n\n"

# 用用户的首个问题生成会话标题
def generate_title(question):
    # 创建非流式模型实例
    model = ChatOpenAI(
        # 对话模型名称
        model=CHAT_MODEL,
        # API Key
        api_key=DEEPSEEK_API_KEY,
        # 接口地址
        base_url=DEEPSEEK_BASE_URL,
        # 关闭流式
        streaming=False,
        # 温度参数
        temperature=0.1,
    )
    # 把问题填入标题提示词模板
    prompt = SESSION_TITLE_PROMPT.format(question=question)
    # 调用模型生成标题
    response = model.invoke(prompt)
    # 取得标题文本并去掉首尾空白
    return response.content.strip()

# 处理一次流式对话，产出 SSE 事件
async def handle_chat_stream(session_uuid, question, top_k, images, enable_search):
    # 标记本次是否为新建会话
    created = False
    # 若未传会话 UUID 则新建会话
    if not session_uuid:
        # 新建会话
        session_uuid = session_store.create_session()
        # 标记已新建
        created = True
        # 尝试用首个问题生成标题
        try:
            # 生成标题
            title = generate_title(question)
            # 更新会话标题
            session_store.update_session_title(session_uuid, title[:64])
        # 标题生成失败不影响主流程
        except Exception:
            # 保留默认标题，不做处理
            pass
    # 若传入的会话 UUID 不存在，同样创建新会话
    elif session_store.get_session(session_uuid) is None:
        # 新建会话
        session_uuid = session_store.create_session()
        # 标记已新建
        created = True
    # 先推送会话事件
    yield build_event("session", {"session_uuid": session_uuid, "created": created})
    # 检索知识库资料
    context, sources = rag_chain.retrieve_context(question, top_k)
    # 写入用户问题到记忆
    memory_store.add_memory(session_uuid, "user", question, images)
    # 初始化完整回答文本
    answer_parts = []
    # 逐段生成回答
    async for token in rag_chain.stream_answer(
        session_uuid, question, context, images, enable_search
    ):
        # 累积回答文本
        answer_parts.append(token)
        # 推送 token 事件
        yield build_event("token", {"content": token})
    # 拼接完整回答
    answer = "".join(answer_parts)
    # 写入助手回答到记忆
    memory_store.add_memory(session_uuid, "assistant", answer)
    # 更新会话更新时间
    session_store.touch_session(session_uuid)
    # 检查记忆条数并在超阈值时压缩
    memory_compressor.ensure_memory_budget(session_uuid)
    # 推送结束事件
    yield build_event("done", {
        "session_uuid": session_uuid,
        "answer": answer,
        "sources": sources,
    })

# 查询所有会话标题
def get_session_list():
    # 查询标题列表
    sessions = session_store.list_session_titles()
    # 返回总数与列表
    return {"total": len(sessions), "list": sessions}

# 按会话 UUID 查询会话详情与记忆
def get_session_detail(session_uuid):
    # 查询会话记录
    session = session_store.get_session(session_uuid)
    # 若会话不存在返回 None
    if session is None:
        # 返回 None
        return None
    # 查询记忆列表
    memories = memory_store.list_memories(session_uuid)
    # 组装详情数据
    return {
        # 会话唯一标识
        "session_uuid": session["session_uuid"],
        # 会话标题
        "title": session["title"],
        # 创建时间
        "created_at": str(session["created_at"]),
        # 更新时间
        "updated_at": str(session["updated_at"]),
        # 记忆列表
        "memories": memories,
    }

# 删除会话及其全部记忆
def remove_session(session_uuid):
    # 调用数据层删除
    deleted_session, deleted_memories = session_store.delete_session(session_uuid)
    # 返回删除结果
    return {
        "session_uuid": session_uuid,
        "deleted_session": deleted_session,
        "deleted_memories": deleted_memories,
    }
