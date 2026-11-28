# 导入 json 模块，用于把图片列表序列化为 JSON
import json
# 从 db.mysql_client 导入连接函数，复用统一数据库连接
from db.mysql_client import get_connection

# 向指定会话写入一条记忆，返回新记忆的主键 ID
def add_memory(session_uuid, role, content, images=None, is_summary=0):
    # 建立数据库连接
    conn = get_connection()
    # 按 UUID 查询会话内部主键
    with conn.cursor() as cursor:
        # 执行查询
        cursor.execute("SELECT id FROM chat_session WHERE session_uuid = %s", (session_uuid,))
        # 取得会话记录
        session = cursor.fetchone()
    # 若会话不存在则返回 None
    if session is None:
        # 关闭数据库连接
        conn.close()
        # 返回 None 表示写入失败
        return None
    # 取得会话内部主键
    session_id = session["id"]
    # 把图片列表序列化为 JSON 字符串，无图片时存 NULL
    images_json = json.dumps(images, ensure_ascii=False) if images else None
    # 编写插入记忆的 SQL
    sql = """
    INSERT INTO chat_memory (session_id, role, content, images, is_summary)
    VALUES (%s, %s, %s, %s, %s)
    """
    # 获取游标并执行插入
    with conn.cursor() as cursor:
        # 执行插入语句
        cursor.execute(sql, (session_id, role, content, images_json, is_summary))
        # 取得新记忆主键
        memory_id = cursor.lastrowid
    # 关闭数据库连接
    conn.close()
    # 返回新记忆 ID
    return memory_id

# 按会话 UUID 查询全部记忆，按创建时间升序
def list_memories(session_uuid):
    # 建立数据库连接
    conn = get_connection()
    # 联表查询该会话的记忆
    sql = """
    SELECT m.id, m.role, m.content, m.images, m.is_summary, m.created_at
    FROM chat_memory m
    JOIN chat_session s ON m.session_id = s.id
    WHERE s.session_uuid = %s
    ORDER BY m.created_at ASC, m.id ASC
    """
    # 获取游标并执行查询
    with conn.cursor() as cursor:
        # 执行查询语句
        cursor.execute(sql, (session_uuid,))
        # 取得全部记录
        memories = cursor.fetchall()
    # 关闭数据库连接
    conn.close()
    # 把 JSON 字符串还原为列表
    for memory in memories:
        # 若图片字段有值则反序列化
        if memory["images"]:
            # 转成 Python 列表
            memory["images"] = json.loads(memory["images"])
        # 无图片时统一返回空列表
        else:
            # 设为空列表
            memory["images"] = []
        # 把时间字段转成字符串
        memory["created_at"] = str(memory["created_at"])
    # 返回记忆列表
    return memories

# 统计指定会话的记忆条数
def count_memories(session_uuid):
    # 建立数据库连接
    conn = get_connection()
    # 编写统计 SQL
    sql = """
    SELECT COUNT(*) AS total
    FROM chat_memory m
    JOIN chat_session s ON m.session_id = s.id
    WHERE s.session_uuid = %s
    """
    # 获取游标并执行统计
    with conn.cursor() as cursor:
        # 执行查询语句
        cursor.execute(sql, (session_uuid,))
        # 取得统计结果
        total = cursor.fetchone()["total"]
    # 关闭数据库连接
    conn.close()
    # 返回条数
    return total

# 取出最早的一批记忆用于压缩，包含旧摘要，保留最近的记忆不动
def fetch_old_memories(session_uuid, limit):
    # 建立数据库连接
    conn = get_connection()
    # 查询最早的记忆，旧摘要也一并纳入重新压缩
    sql = """
    SELECT m.id, m.role, m.content
    FROM chat_memory m
    JOIN chat_session s ON m.session_id = s.id
    WHERE s.session_uuid = %s
    ORDER BY m.created_at ASC, m.id ASC
    LIMIT %s
    """
    # 获取游标并执行查询
    with conn.cursor() as cursor:
        # 执行查询语句
        cursor.execute(sql, (session_uuid, limit))
        # 取得全部记录
        memories = cursor.fetchall()
    # 关闭数据库连接
    conn.close()
    # 返回旧记忆列表
    return memories

# 用一条摘要替换指定的旧记忆，在同一事务中完成删除与写入
def replace_with_summary(session_uuid, old_ids, summary):
    # 建立数据库连接
    conn = get_connection()
    # 关闭自动提交，改为手工控制事务
    conn.autocommit(False)
    # 在同一个游标上下文中完成全部数据库操作
    with conn.cursor() as cursor:
        # 按 UUID 查询会话内部主键
        cursor.execute("SELECT id FROM chat_session WHERE session_uuid = %s", (session_uuid,))
        # 取得会话记录
        session = cursor.fetchone()
        # 若会话不存在则回滚并返回失败
        if session is None:
            # 回滚事务
            conn.rollback()
            # 关闭数据库连接
            conn.close()
            # 返回 False 表示失败
            return False
        # 取得会话内部主键
        session_id = session["id"]
        # 若有待删除的旧记忆则执行删除
        if old_ids:
            # 构造占位符，数量与待删除 ID 一致
            placeholders = ",".join(["%s"] * len(old_ids))
            # 删除指定的旧记忆
            cursor.execute(
                f"DELETE FROM chat_memory WHERE id IN ({placeholders})",
                tuple(old_ids),
            )
        # 写入压缩后的摘要记忆
        cursor.execute(
            "INSERT INTO chat_memory (session_id, role, content, images, is_summary) VALUES (%s, %s, %s, %s, %s)",
            (session_id, "system", summary, None, 1),
        )
    # 提交事务
    conn.commit()
    # 关闭数据库连接
    conn.close()
    # 返回成功标志
    return True
