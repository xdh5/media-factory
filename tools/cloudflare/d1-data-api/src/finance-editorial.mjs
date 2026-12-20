function editorialRecord(record, source, caption) {
  const draft = record.editorial;
  for (const key of ['article', 'topic', 'title', 'short_title', 'source_hook', 'db_source_hook']) {
    if (typeof draft?.[key] !== 'string' || !draft[key].trim()) throw new Error(`定稿 ${key} 必须是非空字符串`);
  }
  const hookText = value => value.replace(/[\s\p{P}\p{S}]/gu, '');
  if (!source.includes(draft.db_source_hook) || !hookText(draft.article).startsWith(hookText(draft.source_hook))) {
    throw new Error('定稿黄金钩子必须与原稿和正文开头对应');
  }
  if (draft.article.split(/\r?\n/).some(line => line.trim().length > 60)) throw new Error('定稿正文每行不能超过60字');
  if (draft.source_kind !== 'rewrite') throw new Error('财经只接受整理稿');
  if (!/^\d+$/.test(record.aweme_id)) throw new Error('整理稿必须使用抖音作品标识');
  const title = caption.replace(/(?:#[^#\s]+\s*)+$/u, '').trim();
  if (!title || title === '无文案') throw new Error('原作品没有可用标题');
  if ([...title].length <= 30) {
    if (draft.title !== title) throw new Error('原标题不超过 30 字时须沿用原标题');
  } else if (/[\r\n]/.test(draft.title) || [...draft.title].length > 30) {
    throw new Error('原标题超过 30 字时须提供一行不超过 30 字的精简标题');
  }
  const shortLength = [...draft.short_title.trim()].length;
  if (/[\r\n|]/.test(draft.short_title.trim()) || shortLength < 6 || shortLength > 16) {
    throw new Error('短标题须用一行 6～16 个字符概括原标题');
  }
  const shots = (draft.storyboard || '').split(/\r?\n/).filter(row => row.trim());
  if (shots.length !== draft.article.split(/\r?\n/).filter(row => row.trim()).length ||
      shots.some(row => !/^[A-Za-z]+(?: [A-Za-z]+){0,4}$/.test(row.trim()))) {
    throw new Error('整理稿每行正文对应一个英文搜索词，兼容最多 5 个英文单词的旧分镜');
  }
  return JSON.stringify(draft);
}

export async function listFinanceEditorialDrafts(request, env) {
  const missingOnly = new URL(request.url).searchParams.get('missing_only') !== 'false';
  const rows = await env.DB.prepare(`SELECT c.aweme_id, c.caption, c.author_name, c.transcript_corrected,
    e.content_json, u.status AS usage_status
    FROM douyin_research_contents c
    LEFT JOIN finance_editorial_drafts e ON e.aweme_id = c.aweme_id AND e.source_transcript = c.transcript_corrected
    LEFT JOIN douyin_research_script_usage u ON u.aweme_id = c.aweme_id AND u.workflow = 'finance'
    WHERE EXISTS (SELECT 1 FROM douyin_research_discoveries d WHERE d.aweme_id = c.aweme_id AND d.collection_code = 'finance')
    AND c.aweme_id NOT GLOB '*[^0-9]*'
    AND (e.aweme_id IS NULL OR json_extract(e.content_json, '$.source_kind') = 'rewrite')
    AND (u.status IS NULL OR u.status <> 'used')
    AND (? = 0 OR e.aweme_id IS NULL OR json_extract(e.content_json, '$.storyboard') IS NULL)
    ORDER BY c.created_at, c.aweme_id`).bind(Number(missingOnly)).all();
  return Response.json({ records: rows.results.map(row => ({ ...row, editorial: row.content_json ? JSON.parse(row.content_json) : null, content_json: undefined })) });
}

export async function commitFinanceEditorialDrafts(request, env) {
  const { records } = await request.json();
  if (!Array.isArray(records) || !records.length || records.length > 100) throw new Error('records 必须包含1至100篇定稿');
  const statements = [];
  for (const record of records) {
    const source = await env.DB.prepare(`SELECT c.transcript_corrected, c.caption FROM douyin_research_contents c
      WHERE c.aweme_id = ? AND NOT EXISTS (SELECT 1 FROM douyin_research_script_usage u WHERE u.aweme_id = c.aweme_id AND u.status = 'used')`).bind(record.aweme_id).first();
    if (!source) throw new Error(`稿件不存在或已经使用，不能修改：${record.aweme_id}`);
    const content = editorialRecord(record, source.transcript_corrected, source.caption);
    statements.push(env.DB.prepare(`INSERT INTO finance_editorial_drafts(aweme_id, source_transcript, content_json)
      SELECT ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM douyin_research_script_usage WHERE aweme_id = ? AND status = 'used')
      ON CONFLICT(aweme_id) DO UPDATE SET source_transcript = excluded.source_transcript, content_json = excluded.content_json, updated_at = CURRENT_TIMESTAMP
      WHERE NOT EXISTS (SELECT 1 FROM douyin_research_script_usage WHERE aweme_id = excluded.aweme_id AND status = 'used')`)
      .bind(record.aweme_id, source.transcript_corrected, content, record.aweme_id));
  }
  const results = await env.DB.batch(statements);
  return Response.json({ saved_count: results.reduce((sum, result) => sum + Number(result.meta.changes), 0) });
}

export async function listUsedFinanceEditorialDrafts(request, env) {
  const runIds = new URL(request.url).searchParams.get('run_ids')?.split(',') ?? [];
  if (runIds.length < 1 || runIds.length > 100 || runIds.some(id => !id.trim() || id.length > 200)) {
    throw new Error('run_ids 必须包含 1 至 100 个财经生产批次');
  }
  const { results } = await env.DB.prepare(`SELECT u.run_id, u.aweme_id, e.content_json
    FROM douyin_research_script_usage u
    JOIN finance_editorial_drafts e ON e.aweme_id = u.aweme_id
    WHERE u.workflow = 'finance' AND u.status = 'used'
      AND u.run_id IN (SELECT value FROM json_each(?))
    ORDER BY u.run_id, u.aweme_id`).bind(JSON.stringify(runIds)).all();
  return Response.json({ records: results.map(({ content_json, ...row }) => ({
    ...row, editorial: JSON.parse(content_json),
  })) });
}
