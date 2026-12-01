"""按作者主页、发布时间和真实点赞数准备完整参考原文。"""

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from tools.download_video import download
from tools.list_author_works import list_author_works, resolve_author_nickname, resolve_author_profile
from tools.paths import PROJECT_CACHE_ROOT
from tools.task_runner import submit_task
from tools.transcribe import transcribe

from ..infrastructure.data_api import knowledge_request


def collect_writing_sources(profile_url: str, count: int, min_likes: int, scan_limit: int,
                            directory: Path, progress=None) -> dict:
    """返回逐篇完整转写与筛选证据，内容分析和入库由宿主完成。"""
    author = resolve_author_profile(profile_url)
    nickname = resolve_author_nickname(profile_url)
    if progress:
        progress("读取作者近期作品和点赞指标")
    works = list({row['aweme_id']: row for row in list_author_works(profile_url, scan_limit)}.values())
    videos = [row for row in works if row['is_video'] and not row['is_top']]
    if any(not isinstance(row['statistics'].get('digg_count'), int) for row in videos):
        raise ValueError('平台未返回完整点赞数，不能确认高赞作品')
    candidates = sorted((row for row in videos if row['statistics']['digg_count'] >= min_likes),
                        key=lambda row: row['published_at'], reverse=True)
    selection = candidates[:count]
    evidence = {'observed_at': datetime.now(timezone.utc).isoformat(), 'author': nickname,
                **author, 'scan_limit': scan_limit, 'scanned_count': len(works),
                'min_likes': min_likes, 'eligible_count': len(candidates), 'selected': selection,
                'scanned_works': works, 'exclude_pinned': True}
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'selection.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    if len(selection) != count:
        raise ValueError(f'近期作品中只有 {len(selection)} 条达到 {min_likes} 赞，未达到要求的 {count} 条')
    saved, cursor = {}, ''
    while True:
        page = knowledge_request('writing_sources', author_name=nickname, cursor=cursor, limit=100)
        saved.update({row['aweme_id']: row for row in page['records']})
        cursor = page['next_cursor']
        if not cursor:
            break
    records = []
    for index, work in enumerate(selection, 1):
        if progress:
            progress(f'准备第 {index}/{count} 篇完整原文')
        target = PROJECT_CACHE_ROOT / 'knowledge' / 'writing-sources' / 'works' / work['aweme_id'] / 'source.json'
        if target.is_file():
            record = {**json.loads(target.read_text(encoding='utf-8')), **work}
        elif work['aweme_id'] in saved:
            source = saved[work['aweme_id']]
            record = {**work, 'transcript_raw': source['transcript_raw'],
                      'transcript_corrected': source['transcript_corrected'], 'transcription_source': 'saved_source'}
        else:
            downloaded = download(work['work_url'], target.parent / 'source.mp4')
            recognized = transcribe(downloaded['video_path'], language='zh', filename=f"参考作品{work['aweme_id']}")
            original = str(recognized.get('raw_text') or recognized.get('text') or '').strip()
            if not original:
                raise ValueError(f"作品 {work['aweme_id']} 完整转写为空")
            record = {**work, 'transcript_raw': original, 'transcription_source': 'full_video_asr'}
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
        records.append(record)
    return {**evidence, 'records': records, 'complete': len(records) == count}


def start_collect_writing_sources(profile_url: str, count: int, min_likes: int, scan_limit: int) -> dict:
    run_id = f'writing-sources-{time.time_ns()}'
    directory = PROJECT_CACHE_ROOT / 'knowledge' / 'writing-sources' / run_id
    def work(progress=None):
        return collect_writing_sources(profile_url, count, min_likes, scan_limit, directory, progress)
    return {**submit_task(cache_dir=directory, run_id=run_id, step='collect_writing_sources', fn=work),
            'poll_tool': 'knowledge_get_collection_task'}
