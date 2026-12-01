"""按作者采集完整写作案例，不切片、不调用向量服务。"""

import json
from datetime import datetime, timezone

from tools.download_video import download
from tools.list_author_works import list_author_works
from tools.paths import PROJECT_CACHE_ROOT
from tools.transcribe import transcribe

from .writing_cases import finance_get_writing_case, finance_list_writing_cases


def collect_writing_cases(profile_url, count, min_likes, scan_limit, directory, progress=None):
    works = list_author_works(profile_url, scan_limit)
    eligible = [row for row in works if row["is_video"] and row["statistics"].get("digg_count", -1) >= min_likes]
    eligible.sort(key=lambda row: row["published_at"], reverse=True)
    selected = list({row["aweme_id"]: row for row in eligible}.values())[:count]
    directory.mkdir(parents=True, exist_ok=True)
    selection = {"profile_url": profile_url, "observed_at": datetime.now(timezone.utc).isoformat(),
                 "min_likes": min_likes, "scanned": len(works), "requested": count, "selected": selected}
    (directory / "selection.json").write_text(json.dumps(selection, ensure_ascii=False, indent=2), encoding="utf-8")
    if len(selected) < count:
        raise ValueError(f"仅找到{len(selected)}篇达到{min_likes}赞的稿件，未达到{count}篇")
    existing, cursor = set(), ""
    while True:
        page = finance_list_writing_cases(cursor=cursor)
        existing.update(row["id"] for row in page["records"])
        cursor = page["next_cursor"]
        if not cursor:
            break
    records = []
    for index, work in enumerate(selected, 1):
        if progress:
            progress(f"准备第{index}/{count}篇完整原文")
        identity = work["aweme_id"]
        if identity in existing:
            records.append(finance_get_writing_case(identity)["record"])
            continue
        target = PROJECT_CACHE_ROOT / "writing-cases" / "works" / identity / "source.json"
        if target.is_file():
            source = json.loads(target.read_text(encoding="utf-8"))
            original = source["transcript_raw"]
        else:
            video = download(work["work_url"], target.parent / "source.mp4")
            transcription = transcribe(video["video_path"], language="zh", filename=f"参考作品{identity}")
            original = str(transcription.get("raw_text") or transcription.get("text") or "").strip()
            if not original:
                raise ValueError(f"作品{identity}完整转写为空")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps({**work, "transcript_raw": original}, ensure_ascii=False), encoding="utf-8")
        records.append({"id": identity, "title": work["title"].split("#", 1)[0].strip(), "content": original,
                        "metadata": {**work, "source_profile_url": profile_url, "observed_at": selection["observed_at"],
                                     "transcription_status": "full_asr_not_audio_proofread"}})
    return {**selection, "records": records, "complete": len(records) == count}
