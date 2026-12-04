"""采集指定作者的作品。"""

from __future__ import annotations

import time

from media_factory_mcp.infrastructure.task_runner import submit_task as runner_submit_task
from media_factory_mcp.infrastructure.paths import PROJECT_CACHE_ROOT
from media_factory_mcp.douyin_research.services.collect_author_copies import collect_author_copies
from workflows.finance.errors.mapping import _map_error


def finance_start_collect_author_copies(profile_url: str, count: int) -> dict:
    """采集指定作者最新且未入库的作品。

    profile_url为作者主页或账号标识，count是本次获取的条数。
    下载和转写后直接保存研究原文，返回实际数量与失败明细。
    立即返回 task_path，用 douyin_research_get_task 轮询至 done=true。
    """
    try:
        run_id = f"run-{time.time_ns()}"
        cache_dir = PROJECT_CACHE_ROOT / "douyin_research" / run_id

        def _work(progress) -> dict:
            return collect_author_copies(profile_url, count, cache_dir, progress=progress)

        started = runner_submit_task(
            cache_dir=cache_dir,
            run_id=run_id,
            step="collect_finance_author_copies",
            fn=_work,
        )
        return started
    except Exception as extra:
        raise _map_error(extra) from extra
