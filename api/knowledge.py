# 导入 shutil 模块，用于删除非空目录
import shutil
# 导入 uuid 模块，用于生成文件名
import uuid
# 从 pathlib 导入 Path，用于处理文件路径
from pathlib import Path
# 从 urllib.parse 导入 quote，用于把中文文件名编码进 HTTP 响应头
from urllib.parse import quote
# 从 typing 导入 Optional，用于标注可选参数
from typing import Optional

# 从 fastapi 导入 APIRouter 和 UploadFile，用于定义接口和接收上传文件
from fastapi import APIRouter, UploadFile, File, Form, Query, HTTPException
# 从 fastapi.responses 导入 FileResponse，用于返回文件流
from fastapi.responses import FileResponse

# 导入配置模块
from config import UPLOAD_DIR, CONTENT_TYPES, SUPPORTED_FORMATS
# 导入数据库访问层
from db import mysql_client
# 导入文档解析层
from parsers.document_parser import parse_document
# 导入文本切分层
from chunker.smart_chunker import split_sections
# 导入向量化函数
from vector.embedding import embed_texts
# 导入 Chroma 存储层
from vector.chroma_client import add_chunks, delete_by_document_id

# 创建路由对象
router = APIRouter()

# 统一构造成功响应体
def success(data):
    # 返回标准成功响应
    return {"code": 0, "message": "success", "data": data}

# 上传文档接口
@router.post("/knowledge/upload")
async def upload_document(
    # 所属知识库 ID，必填
    kb_id: str = Form(...),
    # 业务领域标签，可选
    domain: str = Form(""),
    # 上传的文件
    file: UploadFile = File(...),
):
    # 取得文件名
    file_name = file.filename or "unknown"
    # 取得文件扩展名并转小写
    ext = Path(file_name).suffix.lower()
    # 校验扩展名是否受支持
    if ext not in SUPPORTED_FORMATS:
        # 抛出 400 错误
        raise HTTPException(status_code=400, detail=f"不支持的文件格式：{ext}")
    # 取得文档格式
    file_format = SUPPORTED_FORMATS[ext]
    # 读取上传文件内容到内存
    content_bytes = await file.read()
    # 取得文件大小
    file_size = len(content_bytes)
    # 生成唯一文件名，避免中文和重名问题
    saved_name = f"{uuid.uuid4().hex}{ext}"
    # 按 kb_id 分目录，构造存储目录
    kb_dir = UPLOAD_DIR / kb_id
    # 创建该知识库的存储目录
    kb_dir.mkdir(parents=True, exist_ok=True)
    # 构造完整存储路径
    saved_path = kb_dir / saved_name
    # 将文件写入本地磁盘
    with open(saved_path, "wb") as output:
        # 写入文件字节
        output.write(content_bytes)
    # 构造相对存储路径
    storage_path = f"{kb_id}/{saved_name}"
    # 初始化切分块数
    chunk_count = 0
    # 解析文档、切分、向量化、入库
    try:
        # 解析文档为章节列表
        sections = parse_document(saved_path, file_format)
        # 切分为文本块
        chunks = split_sections(sections, domain)
        # 对文本块向量化
        embeddings = embed_texts([chunk.content for chunk in chunks]) if chunks else []
        # 写入 MySQL 得到文档 ID
        document_id = mysql_client.insert_document(
            kb_id, domain, file_name, file_format, file_size, storage_path, len(chunks)
        )
        # 将向量写入 Chroma
        add_chunks(document_id, kb_id, file_name, file_format, chunks, embeddings)
        # 更新切分块数
        chunk_count = len(chunks)
    # 若任一步骤失败，清理已写入的文件与数据
    except Exception as error:
        # 删除本地源文件
        if saved_path.exists():
            # 删除文件
            saved_path.unlink()
        # 抛出 500 错误，携带异常信息
        raise HTTPException(status_code=500, detail=f"文档处理失败：{error}")
    # 返回成功响应
    return success({
        # 文档 ID
        "document_id": document_id,
        # 知识库 ID
        "kb_id": kb_id,
        # 业务领域标签
        "domain": domain,
        # 原始文件名
        "file_name": file_name,
        # 文档格式
        "file_format": file_format,
        # 切分块数
        "chunk_count": chunk_count,
    })

# 文档列表查询接口
@router.get("/knowledge/documents")
def list_documents(
    # 知识库 ID，可选
    kb_id: Optional[str] = Query(None),
    # 文档名称模糊查询，可选
    file_name: Optional[str] = Query(None),
    # 起始时间，可选
    start_time: Optional[str] = Query(None),
    # 结束时间，可选
    end_time: Optional[str] = Query(None),
    # 页码，默认 1
    page: int = Query(1),
    # 每页条数，默认 20
    page_size: int = Query(20),
):
    # 统计符合条件的文档总数
    total = mysql_client.count_documents(kb_id, file_name, start_time, end_time)
    # 查询当前页的文档列表
    documents = mysql_client.list_documents(kb_id, file_name, start_time, end_time, page, page_size)
    # 把 datetime 转为字符串，避免 JSON 序列化失败
    for document in documents:
        # 遍历时间字段
        for key in ("created_at", "updated_at"):
            # 若字段有值则转为字符串
            if document.get(key) is not None:
                # 转为字符串
                document[key] = str(document[key])
    # 返回成功响应
    return success({"total": total, "list": documents})

# 查询所有知识库 ID 列表接口
@router.get("/knowledge/kb_ids")
def list_kb_ids():
    # 从数据库查询按 kb_id 分组去重后的知识库 ID 列表
    kb_ids = mysql_client.list_kb_ids()
    # 返回成功响应，只携带知识库 ID 字段
    return success({"kb_ids": kb_ids})

# 删除文档接口，同步删除源文件、MySQL 记录和向量
@router.delete("/knowledge/documents/{document_id}")
def delete_document(document_id: int):
    # 查询文档是否存在
    document = mysql_client.get_document(document_id)
    # 若文档不存在，返回 404
    if document is None:
        # 抛出 404 错误
        raise HTTPException(status_code=404, detail="文档不存在")
    # 取得相对存储路径
    storage_path = document["storage_path"]
    # 拼接本地绝对路径，storage_path 是相对 UPLOAD_DIR 的路径
    full_path = UPLOAD_DIR / storage_path
    # 删除 Chroma 向量，取得删除数量
    deleted_chunks = delete_by_document_id(document_id)
    # 删除本地源文件，若文件不存在也视为成功
    if full_path.exists():
        # 删除文件
        full_path.unlink()
    # 删除 MySQL 记录，取得是否删除成功
    deleted = mysql_client.delete_document(document_id)
    # 返回成功响应
    return success({
        # 已删除文档 ID
        "deleted_id": document_id,
        # 已删除向量数量
        "deleted_chunks": deleted_chunks,
        # 源文件是否删除成功
        "deleted_file": True,
        # MySQL 记录是否删除成功
        "deleted_mysql": deleted,
    })

# 查看或下载文档文件接口
@router.get("/knowledge/documents/{document_id}/file")
def get_document_file(
    # 文档 ID
    document_id: int,
    # 是否下载，默认在线查看
    download: bool = Query(False),
):
    # 查询文档是否存在
    document = mysql_client.get_document(document_id)
    # 若文档不存在，返回 404
    if document is None:
        # 抛出 404 错误
        raise HTTPException(status_code=404, detail="文档不存在")
    # 取得相对存储路径
    storage_path = document["storage_path"]
    # 拼接本地绝对路径，storage_path 是相对 UPLOAD_DIR 的路径
    full_path = UPLOAD_DIR / storage_path
    # 若文件不存在，返回 404
    if not full_path.exists():
        # 抛出 404 错误
        raise HTTPException(status_code=404, detail="源文件丢失")
    # 取得文档格式
    file_format = document["file_format"]
    # 取得对应的 Content-Type，未知格式用二进制流
    media_type = CONTENT_TYPES.get(file_format, "application/octet-stream")
    # 取得原始文件名
    file_name = document["file_name"]
    # 若下载模式，设置 attachment 响应头
    if download:
        # 返回带下载文件名的文件响应
        return FileResponse(
            # 文件路径
            path=str(full_path),
            # 媒体类型
            media_type=media_type,
            # 下载文件名
            filename=file_name,
        )
    # 在线查看模式，设置 inline 响应头
    return FileResponse(
        # 文件路径
        path=str(full_path),
        # 媒体类型
        media_type=media_type,
        # 内联显示
        headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(file_name)}"},
    )
