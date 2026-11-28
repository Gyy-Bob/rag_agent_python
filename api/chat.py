# 从 typing 导入 Optional，用于标注可选参数
from typing import Optional
# 从 fastapi 导入 APIRouter、HTTPException 和 UploadFile，用于定义接口
from fastapi import APIRouter, HTTPException
# 从 fastapi.responses 导入 StreamingResponse，用于 SSE 流式输出
from fastapi.responses import StreamingResponse
# 从 pydantic 导入 BaseModel 和 Field，用于定义请求模型
from pydantic import BaseModel, Field
# 从 config 导入检索参数上限与默认值
from config import TOP_K_DEFAULT, TOP_K_MAX, ENABLE_SEARCH_DEFAULT
# 导入对话业务编排层
from chat import chat_service

# 创建路由对象
router = APIRouter()

# 统一构造成功响应体
def success(data):
    # 返回标准成功响应
    return {"code": 0, "message": "success", "data": data}

# 定义流式对话请求体
class ChatRequest(BaseModel):
    # 会话 ID，可选，不传则新建会话
    session_uuid: Optional[str] = None
    # 用户问题，必填
    question: str = Field(..., min_length=1)
    # 检索片段数量，默认取配置
    top_k: int = Field(TOP_K_DEFAULT, ge=1, le=TOP_K_MAX)
    # 多模态图片列表，可选
    images: Optional[list[str]] = None
    # 是否开启联网搜索，默认取配置
    enable_search: bool = ENABLE_SEARCH_DEFAULT

# 定义流式对话接口
@router.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    # 返回 SSE 流式响应
    return StreamingResponse(
        # 传入异步生成器，逐段产出 SSE 事件
        chat_service.handle_chat_stream(
            request.session_uuid,
            request.question,
            request.top_k,
            request.images,
            request.enable_search,
        ),
        # 设置媒体类型为事件流
        media_type="text/event-stream",
        # 禁止缓存
        headers={"Cache-Control": "no-cache"},
    )

# 定义删除会话接口
@router.delete("/chat/sessions/{session_uuid}")
def delete_session(session_uuid: str):
    # 执行删除
    result = chat_service.remove_session(session_uuid)
    # 若会话不存在则返回 404
    if result["deleted_session"] == 0:
        # 抛出 404 错误
        raise HTTPException(status_code=404, detail="会话不存在")
    # 返回成功响应
    return success(result)

# 定义会话列表查询接口
@router.get("/chat/sessions")
def list_sessions():
    # 查询全部会话标题
    return success(chat_service.get_session_list())

# 定义会话详情查询接口
@router.get("/chat/sessions/{session_uuid}")
def get_session(session_uuid: str):
    # 查询会话详情
    detail = chat_service.get_session_detail(session_uuid)
    # 若不存在则返回 404
    if detail is None:
        # 抛出 404 错误
        raise HTTPException(status_code=404, detail="会话不存在")
    # 返回成功响应
    return success(detail)
