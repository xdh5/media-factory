"""提交通用发布清单。"""

from ..server import mcp
from tools.publishing.batches import start_batch


@mcp.tool()
def publishing_start_batch(prepared: dict) -> dict:
    """开始批量发布或预约，每条成功后自动核对并保存回执。

    Args:
        prepared: publishing_prepare_publications 返回的完整准备结果，包含 publications、records 和 existing。将整份结果传入，无须重新组装发布请求或手填成功状态。
    Returns:
        返回 job_path、任务状态和提示；已全部发布时返回 skipped。
        后台先检查全部账号，任一失败整批不发送。部分内容失败时保留已成功的回执和记录。
        发布进度、跳过数量、保存记录数量和错误通过 publishing_batch_status 查询。
    """
    return start_batch(prepared)
