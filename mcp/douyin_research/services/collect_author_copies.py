"""获取指定作者的作品并直接保存研究原文。"""

from pathlib import Path

from media_factory_mcp.douyin_research.services.list_author_works import list_author_works, resolve_author_profile
from workflows.finance.errors.exceptions import WorkflowStepError
from ..infrastructure.collection import list_saved_script_ids
from .collect_copy import collect_copy


def collect_author_copies(profile_url: str, count: int, cache_dir: str | Path, *, progress=None) -> dict:
    """选择指定条数的最新未入库视频，逐条处理并报告实际结果。"""
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 300:
        raise WorkflowStepError("作品条数必须是 1 到 300 的整数")
    author = resolve_author_profile(profile_url)
    works = list_author_works(author["profile_url"], min(1000, count * 20))
    works.sort(key=lambda work: work["published_at"], reverse=True)
    seen = set(list_saved_script_ids())
    selected = []
    for work in works:
        if not work["is_video"] or work["aweme_id"] in seen:
            continue
        selected.append(work)
        seen.add(work["aweme_id"])
        if len(selected) == count:
            break
    records, failures = [], []
    saved_count = duplicate_count = 0
    root = Path(cache_dir).resolve()
    for index, work in enumerate(selected, 1):
        if progress:
            progress(f"获取第{index}/{len(selected)}条作品：{work['aweme_id']}")
        try:
            result = collect_copy(work["work_url"], root / work["aweme_id"],
                                  source={**work, "search_rank": index})
        except Exception as error:
            failures.append({"aweme_id": work["aweme_id"], "message": str(error)})
            continue
        records.extend(result["records"])
        saved_count += result["saved_count"]
        duplicate_count += result["duplicate_count"]
    return {**author, "requested_count": count, "selected_count": len(selected),
            "collected_count": len(records), "saved_count": saved_count, "duplicate_count": duplicate_count,
            "completed": len(records) == count, "records": records,
            "transcription_status": "原始转写，未校听", "failures": failures}
