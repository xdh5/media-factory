"""当前抖音账号公开作品与原始指标的后台入口。"""

from tools.paths import PROJECT_CACHE_ROOT
from tools.task_runner import submit_task as runner_submit_task
from media_factory_mcp.douyin_research.services.douyin_performance import gather_douyin_works


def finance_start_douyin_analysis() -> dict:
    """只读获取当前登录抖音账号的公开作品和平台原始指标，不读取财经发布记录或定稿。用 douyin_research_get_task 读取结果。"""
    result = runner_submit_task(
        cache_dir=PROJECT_CACHE_ROOT / "douyin_research" / "douyin-analysis",
        run_id="finance-douyin-works",
        step="collect_douyin_works",
        fn=gather_douyin_works,
    )
    return {**result, "poll_tool": "douyin_research_get_task"}
