# 导入 uuid 模块，用于生成会话唯一标识
import uuid
# 从 db.mysql_client 导入连接函数，复用统一数据库连接
from db.mysql_client import get_connection

# 新建会话并返回会话 UUID，标题默认由首个问题生成
def create_session(title="新会话"):
    # 生成会话唯一标识
    session_uuid = uuid.uuid4().hex
    # 建立数据库连接
    conn = get_connection()
    # 编写插入会话的 SQL
    sql = "INSERT INTO chat_session (session_uuid, title) VALUES (%s, %s)"
    # 获取游标并执行插入
    with conn.cursor() as cursor:
        # 执行插入语句
        cursor.execute(sql, (session_uuid, title))
    # 关闭数据库连接
    conn.close()
    # 返回会话 UUID 和内部主键
    return session_uuid

# 根据会话 UUID 查询会话记录，找不到返回 None
def get_session(session_uuid):
    # 建立数据库连接
    conn = get_connection()
    # 编写查询 SQL
    sql = "SELECT id, session_uuid, title, created_at, updated_at FROM chat_session WHERE session_uuid = %s"
    # 获取游标并执行查询
    with conn.cursor() as cursor:
        # 执行查询语句
        cursor.execute(sql, (session_uuid,))
        # 取得一条记录
        session = cursor.fetchone()
    # 关闭数据库连接
    conn.close()
    # 返回查询结果
    return session

# 查询所有会话标题，按最后更新时间倒序
def list_session_titles():
    # 建立数据库连接
    conn = get_connection()
    # 只查询会话 UUID 和标题两个字段
    sql = "SELECT session_uuid, title FROM chat_session ORDER BY updated_at DESC"
    # 获取游标并执行查询
    with conn.cursor() as cursor:
        # 执行查询语句
        cursor.execute(sql)
        # 取得全部记录
        sessions = cursor.fetchall()
    # 关闭数据库连接
    conn.close()
    # 返回会话标题列表
    return sessions

# 更新会话标题
def update_session_title(session_uuid, title):
    # 建立数据库连接
    conn = get_connection()
    # 编写更新标题的 SQL
    sql = "UPDATE chat_session SET title = %s WHERE session_uuid = %s"
    # 获取游标并执行更新
    with conn.cursor() as cursor:
        # 执行更新语句
        cursor.execute(sql, (title, session_uuid))
    # 关闭数据库连接
    conn.close()

# 更新会话的最后更新时间
def touch_session(session_uuid):
    # 建立数据库连接
    conn = get_connection()
    # 编写更新时间的 SQL
    sql = "UPDATE chat_session SET updated_at = NOW() WHERE session_uuid = %s"
    # 获取游标并执行更新
    with conn.cursor() as cursor:
        # 执行更新语句
        cursor.execute(sql, (session_uuid,))
    # 关闭数据库连接
    conn.close()

# 删除会话及其全部记忆，返回删除的会话数和记忆数
def delete_session(session_uuid):
    # 建立数据库连接
    conn = get_connection()
    # 关闭自动提交，改为手工控制事务
    conn.autocommit(False)
    # 开启事务，保证会话与记忆同时删除
    with conn.cursor() as cursor:
        # 先按 UUID 查询内部主键
        cursor.execute("SELECT id FROM chat_session WHERE session_uuid = %s", (session_uuid,))
        # 取得会话记录
        session = cursor.fetchone()
        # 若会话不存在，关闭连接并返回零
        if session is None:
            # 关闭数据库连接
            conn.close()
            # 返回两个零表示未删除
            return 0, 0
        # 取得内部主键
        session_id = session["id"]
        # 删除该会话的全部记忆
        cursor.execute("DELETE FROM chat_memory WHERE session_id = %s", (session_id,))
        # 取得删除的记忆条数
        deleted_memories = cursor.rowcount
        # 删除会话本身
        cursor.execute("DELETE FROM chat_session WHERE id = %s", (session_id,))
        # 取得删除的会话条数
        deleted_session = cursor.rowcount
    # 提交事务
    conn.commit()
    # 关闭数据库连接
    conn.close()
    # 返回删除数量
    return deleted_session, deleted_memories
