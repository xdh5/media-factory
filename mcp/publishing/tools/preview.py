"""预览明确的发布清单。"""

from ..server import mcp
from tools.publishing.publications import preview_publications


@mcp.tool()
def publishing_preview(entries: list[dict]) -> dict:
    """查看这次发什么、发给谁、什么时候发，并标出重复项。

    Args:
        entries: 与 publishing_prepare_publications 相同的内容清单，包含账号、内容记录、
            发布时间、平台参数和素材位置；无须先下载素材。
    Returns:
        plan：逐项显示账号、内容、时间和是否重复；pending_count、existing_count 分别是待发数和重复数。
        不检查登录，不下载或上传文件。
    """
    return preview_publications(entries)
