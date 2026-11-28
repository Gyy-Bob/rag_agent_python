# 导入 pymysql 库，用于连接和操作 MySQL
import pymysql
# 导入配置模块，读取数据库连接参数
from config import MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE

# 建立数据库连接并返回连接对象
def get_connection():
    # 创建并返回 MySQL 连接，使用字典游标方便按字段名取值
    return pymysql.connect(
        # MySQL 主机地址
        host=MYSQL_HOST,
        # MySQL 端口
        port=MYSQL_PORT,
        # MySQL 用户名
        user=MYSQL_USER,
        # MySQL 密码
        password=MYSQL_PASSWORD,
        # MySQL 数据库名
        database=MYSQL_DATABASE,
        # 使用 utf8mb4 字符集，支持中文和 emoji
        charset="utf8mb4",
        # 使用字典游标，查询结果按字段名访问
        cursorclass=pymysql.cursors.DictCursor,
        # 自动提交事务
        autocommit=True,
    )

# 初始化数据库表，若不存在则创建 kb_document 表
def init_table():
    # 建立数据库连接
    conn = get_connection()
    # 创建建表 SQL 语句
    sql = """
    CREATE TABLE IF NOT EXISTS kb_document (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        kb_id VARCHAR(64) NOT NULL,
        domain VARCHAR(128) DEFAULT '',
        file_name VARCHAR(255) NOT NULL,
        file_format VARCHAR(16) NOT NULL,
        file_size BIGINT DEFAULT 0,
        storage_path VARCHAR(512) NOT NULL,
        chunk_count INT DEFAULT 0,
        status TINYINT DEFAULT 1,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_kb_document_kb_id (kb_id),
        INDEX idx_kb_document_created_at (created_at),
        INDEX idx_kb_document_file_name (file_name)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """
    # 获取游标并执行建表语句
    with conn.cursor() as cursor:
        # 执行建表 SQL
        cursor.execute(sql)
    # 关闭数据库连接
    conn.close()
    # 继续初始化对话相关的两张表
    init_chat_tables()

# 初始化对话相关表，若不存在则创建会话表和记忆表
def init_chat_tables():
    # 建立数据库连接
    conn = get_connection()
    # 创建会话表的 SQL 语句
    session_sql = """
    CREATE TABLE IF NOT EXISTS chat_session (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        session_uuid VARCHAR(64) NOT NULL,
        title VARCHAR(255) NOT NULL DEFAULT '新会话',
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uk_chat_session_uuid (session_uuid),
        INDEX idx_chat_session_updated_at (updated_at)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """
    # 创建记忆表的 SQL 语句
    memory_sql = """
    CREATE TABLE IF NOT EXISTS chat_memory (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        session_id BIGINT NOT NULL,
        role VARCHAR(16) NOT NULL,
        content TEXT NOT NULL,
        images JSON DEFAULT NULL,
        is_summary TINYINT NOT NULL DEFAULT 0,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_chat_memory_session (session_id, created_at)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """
    # 获取游标并执行两条建表语句
    with conn.cursor() as cursor:
        # 创建会话表
        cursor.execute(session_sql)
        # 创建记忆表
        cursor.execute(memory_sql)
    # 关闭数据库连接
    conn.close()

# 插入一条文档记录并返回新文档的主键 ID
def insert_document(kb_id, domain, file_name, file_format, file_size, storage_path, chunk_count):
    # 建立数据库连接
    conn = get_connection()
    # 编写插入 SQL，使用占位符防止 SQL 注入
    sql = """
    INSERT INTO kb_document
        (kb_id, domain, file_name, file_format, file_size, storage_path, chunk_count, status)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """
    # 获取游标并执行插入
    with conn.cursor() as cursor:
        # 执行插入语句，状态置为 1（已入库）
        cursor.execute(sql, (kb_id, domain, file_name, file_format, file_size, storage_path, chunk_count, 1))
        # 取得自增主键 ID
        document_id = cursor.lastrowid
    # 关闭数据库连接
    conn.close()
    # 返回新文档 ID
    return document_id

# 根据文档 ID 查询单条文档记录，找不到返回 None
def get_document(document_id):
    # 建立数据库连接
    conn = get_connection()
    # 编写按 ID 查询的 SQL
    sql = "SELECT * FROM kb_document WHERE id = %s"
    # 获取游标并执行查询
    with conn.cursor() as cursor:
        # 执行查询语句
        cursor.execute(sql, (document_id,))
        # 获取一条记录
        document = cursor.fetchone()
    # 关闭数据库连接
    conn.close()
    # 返回查询结果
    return document

# 按条件统计文档总数
def count_documents(kb_id=None, file_name=None, start_time=None, end_time=None):
    # 建立数据库连接
    conn = get_connection()
    # 初始化 SQL 语句和参数列表
    sql = "SELECT COUNT(*) AS total FROM kb_document WHERE 1 = 1"
    # 初始化查询参数列表
    params = []
    # 如果传入 kb_id，追加精确匹配条件
    if kb_id:
        # 追加知识库 ID 条件
        sql += " AND kb_id = %s"
        # 追加对应参数
        params.append(kb_id)
    # 如果传入文档名称，追加模糊匹配条件
    if file_name:
        # 追加名称模糊条件
        sql += " AND file_name LIKE %s"
        # 追加带通配符的参数
        params.append(f"%{file_name}%")
    # 如果传入起始时间，追加创建时间下界
    if start_time:
        # 追加起始时间条件
        sql += " AND created_at >= %s"
        # 追加对应参数
        params.append(start_time)
    # 如果传入结束时间，追加创建时间上界
    if end_time:
        # 追加结束时间条件
        sql += " AND created_at <= %s"
        # 追加对应参数
        params.append(end_time)
    # 获取游标并执行统计查询
    with conn.cursor() as cursor:
        # 执行统计 SQL
        cursor.execute(sql, params)
        # 取得统计结果
        total = cursor.fetchone()["total"]
    # 关闭数据库连接
    conn.close()
    # 返回总数
    return total

# 按条件分页查询文档列表
def list_documents(kb_id=None, file_name=None, start_time=None, end_time=None, page=1, page_size=20):
    # 建立数据库连接
    conn = get_connection()
    # 初始化 SQL 语句
    sql = "SELECT * FROM kb_document WHERE 1 = 1"
    # 初始化查询参数列表
    params = []
    # 如果传入 kb_id，追加精确匹配条件
    if kb_id:
        # 追加知识库 ID 条件
        sql += " AND kb_id = %s"
        # 追加对应参数
        params.append(kb_id)
    # 如果传入文档名称，追加模糊匹配条件
    if file_name:
        # 追加名称模糊条件
        sql += " AND file_name LIKE %s"
        # 追加带通配符的参数
        params.append(f"%{file_name}%")
    # 如果传入起始时间，追加创建时间下界
    if start_time:
        # 追加起始时间条件
        sql += " AND created_at >= %s"
        # 追加对应参数
        params.append(start_time)
    # 如果传入结束时间，追加创建时间上界
    if end_time:
        # 追加结束时间条件
        sql += " AND created_at <= %s"
        # 追加对应参数
        params.append(end_time)
    # 追加排序和分页条件
    sql += " ORDER BY created_at DESC LIMIT %s OFFSET %s"
    # 追加分页参数
    params.extend([page_size, (page - 1) * page_size])
    # 获取游标并执行查询
    with conn.cursor() as cursor:
        # 执行列表查询 SQL
        cursor.execute(sql, params)
        # 取得所有记录
        documents = cursor.fetchall()
    # 关闭数据库连接
    conn.close()
    # 返回文档列表
    return documents

# 查询所有知识库 ID，按 kb_id 分组去重并按字典序返回
def list_kb_ids():
    # 建立数据库连接
    conn = get_connection()
    # 只查询 kb_id 字段，用 GROUP BY 去重
    sql = "SELECT kb_id FROM kb_document GROUP BY kb_id ORDER BY kb_id ASC"
    # 获取游标并执行分组查询
    with conn.cursor() as cursor:
        # 执行查询语句
        cursor.execute(sql)
        # 取得全部记录
        rows = cursor.fetchall()
    # 关闭数据库连接
    conn.close()
    # 把字典列表转成 kb_id 字符串列表
    return [row["kb_id"] for row in rows]

# 根据文档 ID 删除 MySQL 记录
def delete_document(document_id):
    # 建立数据库连接
    conn = get_connection()
    # 编写删除 SQL
    sql = "DELETE FROM kb_document WHERE id = %s"
    # 获取游标并执行删除
    with conn.cursor() as cursor:
        # 执行删除语句，返回受影响行数
        affected = cursor.execute(sql, (document_id,))
    # 关闭数据库连接
    conn.close()
    # 返回是否删除成功
    return affected > 0
