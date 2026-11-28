# 数据库 SQL 文档（会话与记忆）

## 1. 设计说明

- 数据库沿用现有 MySQL 库 `trace`，与文档管理模块共用连接配置。
- 新增两张表：`chat_session`（会话表）、`chat_memory`（记忆表）。
- 一张会话对应多条记忆，通过 `chat_memory.session_id` 关联 `chat_session.id`。
- 删除会话时必须**级联删除**该会话的全部记忆，用事务保证一致性。
- 记忆压缩时删除旧的普通记忆，写入一条 `is_summary = 1` 的摘要记忆。

## 2. 会话表：chat_session

### 2.1 建表语句

```sql
CREATE TABLE IF NOT EXISTS chat_session (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '会话主键 ID',
    session_uuid VARCHAR(64) NOT NULL COMMENT '对外暴露的会话唯一标识 UUID',
    title VARCHAR(255) NOT NULL DEFAULT '新会话' COMMENT '会话标题，列表接口只返回此字段',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
    UNIQUE KEY uk_chat_session_uuid (session_uuid),
    INDEX idx_chat_session_updated_at (updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='RAG 对话会话表';
```

### 2.2 字段说明

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | BIGINT | 自增主键，内部关联用 |
| `session_uuid` | VARCHAR(64) | UUID，前端传递的会话标识，唯一索引 |
| `title` | VARCHAR(255) | 会话标题，新建会话默认「新会话」，可用首问内容生成 |
| `created_at` | DATETIME | 创建时间 |
| `updated_at` | DATETIME | 最后更新时间，列表按此字段倒序 |

## 3. 记忆表：chat_memory

### 3.1 建表语句

```sql
CREATE TABLE IF NOT EXISTS chat_memory (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '记忆主键 ID',
    session_id BIGINT NOT NULL COMMENT '所属会话 ID，关联 chat_session.id',
    role VARCHAR(16) NOT NULL COMMENT '角色：user 用户 / assistant 助手 / system 系统',
    content TEXT NOT NULL COMMENT '消息文本内容，压缩摘要也存这里',
    images JSON DEFAULT NULL COMMENT '多模态图片信息 JSON 数组，元素为 URL 或 base64 Data URL',
    is_summary TINYINT NOT NULL DEFAULT 0 COMMENT '是否压缩摘要：0 普通消息，1 摘要',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_chat_memory_session (session_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='RAG 对话记忆表';
```

### 3.2 字段说明

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | BIGINT | 自增主键 |
| `session_id` | BIGINT | 所属会话 ID，与 `chat_session.id` 关联 |
| `role` | VARCHAR(16) | `user` / `assistant` / `system` |
| `content` | TEXT | 消息正文；压缩后的一条摘要也写在此字段 |
| `images` | JSON | 图片列表，支持多模态；无图片时为 NULL |
| `is_summary` | TINYINT | 1 表示该条是历史记忆压缩后的摘要 |
| `created_at` | DATETIME | 创建时间，记忆按此字段升序还原对话顺序 |

### 3.3 为什么用 JSON 存图片

- 图片信息格式灵活（URL / base64 / 本地路径），JSON 字段无需改表结构。
- 只在记忆明细里展示，不参与检索和排序。
- 若图片体积大，建议只存 URL 或本地存储路径，不把 base64 全文入库。

## 4. 关键 SQL 示例

### 4.1 新建会话

```sql
INSERT INTO chat_session (session_uuid, title)
VALUES ('9f3c1a7e5b2d4c8ba1e6f0d3c2a5b7e9', '新会话');
```

### 4.2 写入一条记忆

```sql
INSERT INTO chat_memory (session_id, role, content, images, is_summary)
VALUES (1, 'user', '产品保修期是多久？', NULL, 0);
```

### 4.3 会话列表（只返回标题）

```sql
SELECT session_uuid, title
FROM chat_session
ORDER BY updated_at DESC;
```

### 4.4 会话详情（会话信息 + 记忆明细）

```sql
SELECT session_uuid, title, created_at, updated_at
FROM chat_session
WHERE session_uuid = '9f3c1a7e5b2d4c8ba1e6f0d3c2a5b7e9';

SELECT id, role, content, images, is_summary, created_at
FROM chat_memory
WHERE session_id = 1
ORDER BY created_at ASC;
```

### 4.5 统计某会话记忆条数（用于判断是否触发压缩）

```sql
SELECT COUNT(*) AS memory_count
FROM chat_memory
WHERE session_id = 1;
```

### 4.6 读取需要压缩的旧记忆（保留最近 N 条）

```sql
SELECT id, role, content, created_at
FROM chat_memory
WHERE session_id = 1
ORDER BY created_at ASC
LIMIT 100;
```

> 说明：`LIMIT` 的值由配置 `MEMORY_KEEP_RECENT` 决定，示例中 100 表示取最早 100 条参与压缩，最近若干条保持不变。

### 4.7 压缩后替换旧记忆（事务）

```sql
START TRANSACTION;

DELETE FROM chat_memory
WHERE session_id = 1 AND is_summary = 0;

INSERT INTO chat_memory (session_id, role, content, images, is_summary)
VALUES (1, 'system', '<压缩后的摘要文本>', NULL, 1);

COMMIT;
```

### 4.8 删除会话及其全部记忆（事务）

```sql
START TRANSACTION;

DELETE FROM chat_memory WHERE session_id = 1;
DELETE FROM chat_session WHERE id = 1;

COMMIT;
```

## 5. 与向量库的关系

- 会话与记忆**只存 MySQL**，不写入 Chroma。
- Chroma 只存知识库文档的切片向量，用于对话时的参考资料检索。
- 余弦相似度由 `hnsw:space: cosine` 配置实现，与会话表无关。

## 6. 数据量与维护建议

- 记忆表会持续增长，建议按 `session_id` 定期归档或清理长期不活跃会话。
- `content` 用 TEXT，单条记忆建议控制长度；图片不要以超大 base64 入库。
- 若后续需要多用户，可在 `chat_session` 增加 `user_id` 字段并加索引，当前版本不涉及。
