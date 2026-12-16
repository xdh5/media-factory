function editorialRecord(record, source, caption) {
  const draft = record.editorial;
  for (const key of ['article', 'topic', 'title', 'short_title', 'source_hook', 'db_source_hook']) {
    if (typeof draft?.[key] !== 'string' || !draft[key].trim()) throw new Error(`定稿 ${key} 必须是非空字符串`);
  }
  const bare = value => value.replace(/\s+/g, '');
  const hookText = value => value.replace(/[\s\p{P}\p{S}]/gu, '');
  if (!source.includes(draft.db_source_hook) || !hookText(draft.article).startsWith(hookText(draft.source_hook))) {
    throw new Error('定稿黄金钩子必须与原稿和正文开头对应');
  }
  if (draft.article.split(/\r?\n/).some(line => line.trim().length > 60)) throw new Error('定稿正文每行不能超过60字');
  if (draft.source_kind === 'rewrite') {
    if (!/^\d+$/.test(record.aweme_id)) throw new Error('整理稿必须使用抖音作品标识');
    const title = caption.replace(/(?:#[^#\s]+\s*)+$/u, '').trim();
    if (title === '无文案' || draft.title !== title) throw new Error('整理稿须沿用原作品标题');
    const length = [...title].length;
    const shortLength = [...draft.short_title].length;
    if (!title.includes(draft.short_title) || shortLength < Math.min(6, length) || shortLength > 16) {
      throw new Error('短标题须从原标题连续截取 6～16 字，不足 6 字时沿用全题');
    }
    const shots = (draft.storyboard || '').split(/\r?\n/).filter(row => row.trim());
    if (shots.length !== draft.article.split(/\r?\n/).filter(row => row.trim()).length ||
        shots.some(row => row.split('|').length !== 2 || row.split('|').some(field => !field.trim()))) {
      throw new Error('整理稿每行正文须对应一条画面描述和搜索关键词');
    }
    return JSON.stringify(draft);
  }
  if (draft.title.length < 12 || draft.title.length > 26 || draft.short_title.length < 6 || draft.short_title.length > 16) throw new Error('定稿标题长度不符合要求');
  if (!Array.isArray(draft.hashtags) || new Set(draft.hashtags).size !== 4 || draft.hashtags.length !== 4) throw new Error('定稿必须有四个不同标签');
  if (!Array.isArray(draft.cover_lines) || draft.cover_lines.length < 1 || draft.cover_lines.length > 3 || bare(draft.cover_lines.join('')) !== bare(draft.title)) throw new Error('封面断行必须与标题一致');
  if (!Array.isArray(draft.cover_highlights) || !draft.cover_highlights.length || draft.cover_highlights.some(word => !word || !draft.title.includes(word))) throw new Error('封面重点词必须来自标题');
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
    AND (u.status IS NULL OR u.status <> 'used')
    AND (? = 0 OR e.aweme_id IS NULL OR json_extract(e.content_json, '$.storyboard') IS NULL)
    ORDER BY c.created_at, c.aweme_id`).bind(Number(missingOnly)).all();
  return Response.json({ records: rows.results.map(row => ({ ...row, editorial: row.content_json ? JSON.parse(row.content_json) : null, content_json: undefined })) });
}

export async function commitFinanceEditorialDrafts(request, env) {
  const { records } = await request.json();
  if (!Array.isArray(records) || !records.length || records.length > 100) throw new Error('records 必须包含1至100篇定稿');
  const statements = [];
  const editorialIndexes = [];
  for (const record of records) {
    let source = await env.DB.prepare(`SELECT c.transcript_corrected, c.caption FROM douyin_research_contents c
      WHERE c.aweme_id = ? AND NOT EXISTS (SELECT 1 FROM douyin_research_script_usage u WHERE u.aweme_id = c.aweme_id AND u.status = 'used')`).bind(record.aweme_id).first();
    if (!source && record.source_kind === 'original') {
      if (!/^original-[a-f0-9]{32}$/.test(record.aweme_id)) throw new Error('宿主原创稿标识格式不正确');
      if (await env.DB.prepare('SELECT aweme_id FROM douyin_research_contents WHERE aweme_id=?').bind(record.aweme_id).first()) {
        throw new Error(`原创稿已使用，不能修改：${record.aweme_id}`);
      }
      source = { transcript_corrected: record.editorial.article };
      editorialRecord(record, source.transcript_corrected);
      statements.push(env.DB.prepare(`INSERT INTO douyin_research_contents
        (aweme_id, author_name, caption, transcript_raw, transcript_corrected, aweme_url)
        VALUES (?, '宿主原创', ?, ?, ?, '')`)
        .bind(record.aweme_id, record.editorial.title, source.transcript_corrected, source.transcript_corrected));
      statements.push(env.DB.prepare(`INSERT INTO douyin_research_discoveries
        (aweme_id, collection_code, search_keyword, search_rank) VALUES (?, 'finance', '宿主原创', 1)`)
        .bind(record.aweme_id));
    }
    if (!source) throw new Error(`稿件不存在或已经使用，不能修改：${record.aweme_id}`);
    const content = editorialRecord(record, source.transcript_corrected, source.caption);
    editorialIndexes.push(statements.length);
    statements.push(env.DB.prepare(`INSERT INTO finance_editorial_drafts(aweme_id, source_transcript, content_json)
      SELECT ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM douyin_research_script_usage WHERE aweme_id = ? AND status = 'used')
      ON CONFLICT(aweme_id) DO UPDATE SET source_transcript = excluded.source_transcript, content_json = excluded.content_json, updated_at = CURRENT_TIMESTAMP
      WHERE NOT EXISTS (SELECT 1 FROM douyin_research_script_usage WHERE aweme_id = excluded.aweme_id AND status = 'used')`)
      .bind(record.aweme_id, source.transcript_corrected, content, record.aweme_id));
  }
  const results = await env.DB.batch(statements);
  return Response.json({ saved_count: editorialIndexes.reduce((sum, index) => sum + Number(results[index].meta.changes), 0) });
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
