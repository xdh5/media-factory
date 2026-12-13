"""查看发布任务进度。"""

from ..server import mcp
from tools.publishing.batches import batch_status


@mcp.tool()
def publishing_batch_status(job_path: str, detailed: bool = False) -> dict:
    """查看发布任务进度和结果。

    Args:
        job_path: publishing_start_batch 返回的任务文件路径。
        detailed: 默认返回摘要；传 true 时包含各份清单的实际发布回执。
    Returns:
        active_requests 按从 1 开始的清单序号列出所有进行中的任务，current_request 表示其中一项。
        results 按回执到达顺序记录，使用从 0 开始的 request_index 对应原清单。
    """
    return batch_status(job_path, detailed)
