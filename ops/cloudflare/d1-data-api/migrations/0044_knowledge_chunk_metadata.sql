-- 保留结构化切片的标题、章节和原始元素来源，旧片段默认空元数据。
ALTER TABLE knowledge_chunks ADD COLUMN metadata_json TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(metadata_json));
