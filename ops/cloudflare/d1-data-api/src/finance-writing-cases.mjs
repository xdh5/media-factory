import { jsonResponse, requiredText, positiveInteger, errorResponse } from './api-common.mjs';

export async function handleWritingCases(request, env, url) {
  if (url.pathname !== '/v1/finance-writing-cases') return null;
  if (request.method === 'GET') {
    const id = url.searchParams.get('id');
    if (id) {
      const row = await env.DB.prepare('SELECT * FROM finance_writing_cases WHERE id=?').bind(id).first();
      if (!row) return errorResponse('NOT_FOUND', '案例不存在', 404);
      const { metadata_json, ...record } = row;
      return jsonResponse({ record: { ...record, metadata: JSON.parse(metadata_json) } });
    }
    const limit = positiveInteger(url.searchParams.get('limit') || 100, 'limit', 100);
    const cursor = url.searchParams.get('cursor') || '';
    const count = await env.DB.prepare('SELECT count(*) AS total FROM finance_writing_cases').first();
    const result = await env.DB.prepare('SELECT id,title,length(content) AS characters FROM finance_writing_cases WHERE id>? ORDER BY id LIMIT ?').bind(cursor,limit).all();
    const records = result.results;
    return jsonResponse({ records, total: count.total, next_cursor: records.length===limit ? records.at(-1).id : '' });
  }
  if (request.method === 'POST') {
    const body = await request.json();
    if (!Array.isArray(body.records) || !body.records.length || body.records.length > 50) throw new Error('records 必须包含1到50篇完整稿件');
    const statements = body.records.map(item => {
      const id = requiredText(item.id, 'id', 64);
      const title = requiredText(item.title, 'title', 300);
      const content = requiredText(item.content, 'content', 100000);
      if (!item.metadata || typeof item.metadata !== 'object' || Array.isArray(item.metadata)) throw new Error('metadata 必须是对象');
      const metadata = JSON.stringify(item.metadata);
      if (metadata.length > 12000) throw new Error('metadata 不能超过12000字符');
      return env.DB.prepare(`INSERT INTO finance_writing_cases(id,title,content,metadata_json) VALUES(?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET title=excluded.title,content=excluded.content,metadata_json=excluded.metadata_json,updated_at=CURRENT_TIMESTAMP`).bind(id,title,content,metadata);
    });
    await env.DB.batch(statements);
    return jsonResponse({ saved: statements.length });
  }
  return errorResponse('METHOD_NOT_ALLOWED', '请求方法不支持', 405);
}
