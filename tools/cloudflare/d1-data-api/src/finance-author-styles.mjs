import { jsonResponse, requiredText, errorResponse } from './api-common.mjs';

export async function handleAuthorStyles(request, env, url) {
  if (url.pathname !== '/v1/finance-author-styles') return null;
  if (request.method === 'GET') {
    const author = url.searchParams.get('author_id');
    if (author || url.searchParams.get('default') === '1') {
      const statement = author
        ? env.DB.prepare('SELECT * FROM finance_author_styles WHERE author_id=?').bind(author)
        : env.DB.prepare('SELECT * FROM finance_author_styles WHERE is_default=1');
      const row = await statement.first();
      if (!row) return errorResponse('NOT_FOUND', '作者风格档案尚未保存', 404);
      const { style_profile_json, sample_manifest_json, ...record } = row;
      return jsonResponse({ record: { ...record, style_profile: JSON.parse(style_profile_json), sample_manifest: JSON.parse(sample_manifest_json) } });
    }
    const result = await env.DB.prepare(`SELECT author_id,display_name,profile_url,is_default,
      json_array_length(sample_manifest_json) AS sample_count,updated_at FROM finance_author_styles ORDER BY display_name`).all();
    return jsonResponse({ records: result.results });
  }
  if (request.method === 'POST') {
    const body = await request.json();
    const id = requiredText(body.author_id, 'author_id', 300);
    const statements = [];
    if (body.action === 'set_default') {
      if (!await env.DB.prepare('SELECT author_id FROM finance_author_styles WHERE author_id=?').bind(id).first()) {
        return errorResponse('NOT_FOUND', '作者风格档案尚未保存', 404);
      }
      statements.push(env.DB.prepare('UPDATE finance_author_styles SET is_default=0 WHERE is_default=1'));
      statements.push(env.DB.prepare('UPDATE finance_author_styles SET is_default=1 WHERE author_id=?').bind(id));
    } else {
      const author = await env.DB.prepare(
        'SELECT sec_user_id,display_name,profile_url FROM finance_source_authors WHERE sec_user_id=?',
      ).bind(id).first();
      if (!author) return errorResponse('FINANCE_AUTHOR_NOT_FOUND', '请先把作者加入抖音研究作者名单', 404);
      const name = String(author.display_name || requiredText(body.display_name, 'display_name', 200));
      const profileUrl = String(author.profile_url);
      const report = requiredText(body.analysis_report, 'analysis_report', 80000);
      const skill = requiredText(body.writing_skill, 'writing_skill', 50000);
      if (!body.style_profile || typeof body.style_profile !== 'object' || Array.isArray(body.style_profile)) throw new Error('style_profile 必须是对象');
      if (!Array.isArray(body.sample_manifest) || body.sample_manifest.length < 5 || body.sample_manifest.length > 50) throw new Error('风格档案需要5到50篇样本');
      if (body.make_default === true) statements.push(env.DB.prepare('UPDATE finance_author_styles SET is_default=0 WHERE is_default=1'));
      statements.push(env.DB.prepare(`INSERT INTO finance_author_styles
        (author_id,display_name,profile_url,style_profile_json,analysis_report,writing_skill,sample_manifest_json,is_default)
        VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(author_id) DO UPDATE SET
        display_name=excluded.display_name,profile_url=excluded.profile_url,style_profile_json=excluded.style_profile_json,
        analysis_report=excluded.analysis_report,writing_skill=excluded.writing_skill,sample_manifest_json=excluded.sample_manifest_json,
        is_default=CASE WHEN excluded.is_default=1 THEN 1 ELSE finance_author_styles.is_default END,updated_at=CURRENT_TIMESTAMP`)
        .bind(id,name,profileUrl,JSON.stringify(body.style_profile),report,skill,JSON.stringify(body.sample_manifest),body.make_default === true ? 1 : 0));
    }
    await env.DB.batch(statements);
    return jsonResponse({ saved: true, author_id: id });
  }
  return errorResponse('METHOD_NOT_ALLOWED', '请求方法不支持', 405);
}
