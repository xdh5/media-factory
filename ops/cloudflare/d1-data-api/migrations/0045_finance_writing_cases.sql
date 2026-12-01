-- 优秀稿件全文库，标题选稿后直接读取正文。
CREATE TABLE finance_writing_cases (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  content TEXT NOT NULL CHECK(length(trim(content)) > 0),
  metadata_json TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(metadata_json)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
INSERT INTO finance_writing_cases(id,title,content,metadata_json,created_at,updated_at)
SELECT json_extract(metadata_json,'$.source_aweme_id'),title,content,metadata_json,created_at,updated_at
FROM knowledge_documents
WHERE knowledge_base='writing-cases' AND deleted=0
  AND json_extract(metadata_json,'$.stage')='writing-primary';

-- 历史原文留在数据库，停止产生向量同步任务。
DROP TRIGGER knowledge_document_insert;
DROP TRIGGER knowledge_document_revision;
