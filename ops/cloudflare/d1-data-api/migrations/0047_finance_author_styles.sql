-- 按作者保存宿主提炼的风格档案、分析报告和写作技能。
CREATE TABLE finance_author_styles (
  author_id TEXT PRIMARY KEY,
  display_name TEXT NOT NULL,
  profile_url TEXT NOT NULL,
  style_profile_json TEXT NOT NULL CHECK(json_valid(style_profile_json)),
  analysis_report TEXT NOT NULL,
  writing_skill TEXT NOT NULL,
  sample_manifest_json TEXT NOT NULL CHECK(json_valid(sample_manifest_json)),
  is_default INTEGER NOT NULL DEFAULT 0 CHECK(is_default IN (0,1)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX finance_author_styles_default ON finance_author_styles(is_default) WHERE is_default=1;
