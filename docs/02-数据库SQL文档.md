# 数据库 SQL 文档

## 1. 概述

系统使用两类存储：

| 存储 | 用途 | 主要内容 |
| --- | --- | --- |
| MySQL | 关系型数据库 | 文档元信息：名称、格式、创建时间、存储路径、切分块数等 |
| Chroma | 向量数据库 | 文档片段的向量、片段原文、关联信息 |

关联关系：Chroma 中的每条向量记录通过 `document_id` 对应 MySQL 中 `kb_document` 表的主键 ID，从而证明多个片段属于同一个文档。删除文档时，必须依据这个关联把向量片段一并删除。

---

## 2. MySQL 表结构

### 2.1 文档表：`kb_document`

```sql
-- 创建知识库文档表，用于存储上传文档的元信息
CREATE TABLE IF NOT EXISTS kb_document (
    -- 文档主键，自增 ID，供 Chroma 片段关联使用
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    -- 所属知识库 ID，由前端上传时传入，用于区分知识库类别
    kb_id VARCHAR(64) NOT NULL,
    -- 业务领域标签，由前端上传时传入，写入每个切片的元数据
    domain VARCHAR(128) DEFAULT '',
    -- 文档原始名称
    file_name VARCHAR(255) NOT NULL,
    -- 文档格式：docx / pdf / txt / md / xlsx / csv
    file_format VARCHAR(16) NOT NULL,
    -- 文件大小，单位字节
    file_size BIGINT DEFAULT 0,
    -- 文件实际存储路径（相对路径，如 kb_001/123.pdf）
    storage_path VARCHAR(512) NOT NULL,
    -- 该文档被切分出的片段数量
    chunk_count INT DEFAULT 0,
    -- 处理状态：0=上传中，1=已入库，2=处理失败
    status TINYINT DEFAULT 0,
    -- 创建时间
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    -- 更新时间
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
```

### 2.2 索引

```sql
-- 在 kb_id 上建立索引，便于按知识库筛选文档
CREATE INDEX idx_kb_document_kb_id ON kb_document (kb_id);

-- 在创建时间上建立索引，便于按时间区间查询
CREATE INDEX idx_kb_document_created_at ON kb_document (created_at);

-- 在文档名称上建立索引，便于名称模糊查询（前缀匹配场景）
CREATE INDEX idx_kb_document_file_name ON kb_document (file_name);
```

### 2.3 字段说明

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | BIGINT | 主键，自增；向量库通过它关联文档，删除和查看下载都依赖它 |
| `kb_id` | VARCHAR(64) | 所属知识库 ID；上传时必填，列表查询时可选（不传则查询所有知识库） |
| `domain` | VARCHAR(128) | 业务领域标签，上传时可选传入，写入每个切片的元数据 |
| `file_name` | VARCHAR(255) | 文档原始名称，支持模糊查询 |
| `file_format` | VARCHAR(16) | 文档格式，如 pdf / md / txt |
| `file_size` | BIGINT | 文件大小（字节） |
| `storage_path` | VARCHAR(512) | 文件存储路径，相对路径（如 `kb_001/123.pdf`） |
| `chunk_count` | INT | 该文档被切分出的片段（块）数量 |
| `status` | TINYINT | 处理状态：0=上传中，1=已入库，2=处理失败 |
| `created_at` | DATETIME | 创建时间，用于时间区间查询 |
| `updated_at` | DATETIME | 更新时间 |

### 2.4 列表查询 SQL 示例

```sql
-- 按知识库、文档名称模糊、创建时间区间查询文档总数
SELECT COUNT(*) AS total
FROM kb_document
WHERE kb_id = 'kb_001'
  AND file_name LIKE '%手册%'
  AND created_at BETWEEN '2026-11-01 00:00:00' AND '2026-11-30 23:59:59';

-- 分页查询当前页的文档列表
SELECT id, kb_id, file_name, file_format, file_size, chunk_count, status, created_at
FROM kb_document
WHERE kb_id = 'kb_001'
  AND file_name LIKE '%手册%'
  AND created_at BETWEEN '2026-11-01 00:00:00' AND '2026-11-30 23:59:59'
ORDER BY created_at DESC
LIMIT 20 OFFSET 0;

-- 根据文档 ID 查询本地存储路径（用于查看和下载）
SELECT storage_path, file_name, file_format
FROM kb_document
WHERE id = 123;

-- 不传 kb_id 时查询所有知识库，仅按文档名称模糊筛选
SELECT COUNT(*) AS total
FROM kb_document
WHERE file_name LIKE '%手册%';

SELECT id, kb_id, file_name, file_format, file_size, chunk_count, status, created_at
FROM kb_document
WHERE file_name LIKE '%手册%'
ORDER BY created_at DESC
LIMIT 20 OFFSET 0;
```

> 说明：`kb_id` 是可选条件，传入时拼入 `WHERE` 按知识库过滤，不传则不加该条件，查询范围扩展到所有知识库。
> 说明：`LIKE '%关键词%'` 的前导通配符无法使用普通索引，数据量大时可考虑全文索引，当前阶段先用 LIKE 实现。

---

## 3. Chroma 向量库设计

Chroma 不需要预先建表，通过创建 Collection 并按记录写入字段来组织数据。建议整个系统使用一个 Collection（例如 `kb_chunks`），所有知识库的片段都存进去，靠 `kb_id` 做过滤。

### 3.1 字段设计

| 字段 | 存放位置 | 类型 | 说明 |
| --- | --- | --- | --- |
| `id` | 记录 ID | string | 向量唯一 ID，建议格式 `{document_id}_{chunk_index}` |
| `embedding` | 向量值 | float[] | 由嵌入模型生成的片段向量 |
| `document` | 文档内容 | string | 切分后的片段原文 |
| `metadata.document_id` | 元数据 | int | 对应 MySQL `kb_document.id`，标明片段属于哪个文档，删除时按此字段清理 |
| `metadata.kb_id` | 元数据 | string | 所属知识库 ID |
| `metadata.file_name` | 元数据 | string | 来源文件名 |
| `metadata.chunk_index` | 元数据 | int | 片段在文档中的序号 |
| `metadata.file_format` | 元数据 | string | 文档格式 |

### 3.2 写入示例（伪代码结构）

```json
{
  "id": "123_7",
  "embedding": [0.012, -0.231, 0.884],
  "document": "本产品自购买之日起享有 12 个月保修期。",
  "metadata": {
    "document_id": 123,
    "kb_id": "kb_001",
    "file_name": "产品手册.pdf",
    "chunk_index": 7,
    "file_format": "pdf"
  }
}
```

### 3.3 删除示例（伪代码结构）

```json
{
  "where": { "document_id": 123 }
}
```

> 说明：删除文档时，按 `metadata.document_id` 过滤删除该文档的全部片段，避免残留孤儿向量。

---

## 4. 两张存储的关联关系

```text
MySQL kb_document
  id = 123  ── 一对多 ──>  Chroma 记录
                          id = 123_0
                          id = 123_1
                          id = 123_2 ...
                          每条记录的 metadata.document_id = 123
```

- 一个 MySQL 文档对应多条 Chroma 片段记录。
- 片段通过 `metadata.document_id` 找到所属文档。
- 删除文档三处联动：按 `document_id` 删向量、按 `storage_path` 删本地文件、按 `id` 删 MySQL 记录。
- 查看/下载只需查 MySQL 的 `storage_path`，不涉及向量库。

---

## 5. 待定事项

- 是否需要独立的知识库表（`kb_info`），用于管理知识库名称、描述等。
- 是否需要记录解析失败的错误信息字段。
- 向量库当前只在上传时写入、删除时清除，问答检索功能留待后续阶段。
