"""获取单条抖音作品并保存研究原文。"""

from __future__ import annotations

import time

from tools.task_runner import submit_task as runner_submit_task
from tools.paths import PROJECT_CACHE_ROOT
from media_factory_mcp.douyin_research.services.collect_copy import collect_copy
from workflows.finance.errors.mapping import _map_error


def finance_start_collect_copy(share_text: str) -> dict:
    """下载并转写一条抖音链接，直接保存研究原文。

    立即返回 task_path，用 douyin_research_get_task 轮询至 done=true。
    """
    try:
        run_id = f"run-{time.time_ns()}"
        cache_dir = PROJECT_CACHE_ROOT / "douyin_research" / run_id

        def _work() -> dict:
            return collect_copy(
                share_text,
                cache_dir,
            )

        started = runner_submit_task(
            cache_dir=cache_dir,
            run_id=run_id,
            step="collect_finance_copy",
            fn=_work,
        )
        return started
    except Exception as exc:
        raise _map_error(exc) from exc
