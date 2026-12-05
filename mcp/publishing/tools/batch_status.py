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
        status、完成数量、当前进度和错误；完整结果的 results 包含请求序号及平台回执。
    """
    return batch_status(job_path, detailed)
