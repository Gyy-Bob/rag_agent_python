# 从 chromadb 库导入 PersistentClient 类，用于持久化向量库
import chromadb
# 导入配置模块，读取向量库目录和集合名称
from config import CHROMA_PERSIST_DIR, CHROMA_COLLECTION

# 创建持久化客户端并获取集合对象
def get_collection():
    # 创建 Chroma 持久化客户端
    client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    # 获取或创建集合，使用余弦相似度
    collection = client.get_or_create_collection(
        # 集合名称
        name=CHROMA_COLLECTION,
        # 使用余弦距离度量
        metadata={"hnsw:space": "cosine"},
    )
    # 返回集合对象
    return collection

# 将文本块和向量写入 Chroma
def add_chunks(document_id, kb_id, file_name, file_format, chunks, embeddings):
    # 若没有文本块则直接返回
    if not chunks:
        # 返回空操作
        return
    # 获取集合对象
    collection = get_collection()
    # 初始化向量 ID 列表
    ids = []
    # 初始化文档内容列表
    documents = []
    # 初始化元数据列表
    metadatas = []
    # 初始化向量列表
    vectors = []
    # 遍历文本块
    for chunk, embedding in zip(chunks, embeddings):
        # 构造全局唯一的向量 ID
        ids.append(f"{document_id}_{chunk.chunk_index}")
        # 加入文本块内容
        documents.append(chunk.content)
        # 加入元数据，包含文档 ID、知识库 ID、标题路径和 domain
        metadatas.append({
            # 关联的 MySQL 文档 ID
            "document_id": int(document_id),
            # 所属知识库 ID
            "kb_id": kb_id,
            # 来源文件名
            "file_name": file_name,
            # 文档格式
            "file_format": file_format,
            # 文本块序号
            "chunk_index": int(chunk.chunk_index),
            # 标题路径
            "title_path": chunk.title_path,
            # 业务领域标签
            "domain": chunk.domain,
        })
        # 加入向量值
        vectors.append(embedding)
    # 批量写入集合
    collection.add(
        # 向量 ID 列表
        ids=ids,
        # 向量值列表
        embeddings=vectors,
        # 文档内容列表
        documents=documents,
        # 元数据列表
        metadatas=metadatas,
    )

# 根据文档 ID 删除该文档的全部向量片段，返回删除数量
def delete_by_document_id(document_id):
    # 获取集合对象
    collection = get_collection()
    # 查询该文档已有的向量 ID
    result = collection.get(where={"document_id": int(document_id)})
    # 取得向量 ID 列表
    ids = result.get("ids", [])
    # 若有向量则执行删除
    if ids:
        # 按 ID 批量删除
        collection.delete(ids=ids)
    # 返回删除的向量数量
    return len(ids)

# 根据知识库 ID 和查询向量检索相似片段
def query_by_vector(query_embedding, kb_id=None, top_k=5):
    # 获取集合对象
    collection = get_collection()
    # 构造查询条件，若传入 kb_id 则按知识库过滤
    where = {"kb_id": kb_id} if kb_id else None
    # 执行向量检索
    result = collection.query(
        # 查询向量
        query_embeddings=[query_embedding],
        # 返回数量
        n_results=top_k,
        # 过滤条件
        where=where,
    )
    # 返回结果字典
    return result
