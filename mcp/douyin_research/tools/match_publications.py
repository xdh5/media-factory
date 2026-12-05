"""将抖音作品与已发布或已预约的抖音内容匹配。"""

from typing import Annotated

from mcp.types import ToolAnnotations
from pydantic import Field

from ..server import mcp
from ..services.publications import match_douyin_publications
from .schemas import DouyinPublicationMatchResult, DouyinWorkInput


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
def analysis_match_douyin_publications(
    works: Annotated[list[DouyinWorkInput], Field(description="抖音作品列表，每项带 work_id、title、published_at 和可选指标字段。")],
) -> DouyinPublicationMatchResult:
    """把抖音作品与数据库里的抖音发布记录关联，便于按作品查看发布信息。

    入参：
        works：抖音作品列表，每项必须包含 work_id、title、published_at；其他指标字段会原样保留。

    出参：
        返回 work_count、matched_count 和逐条匹配结果。优先按作品 ID 匹配，其次按标题和北京时间日期匹配。
        每条结果包含原始作品数据、match_status、matched_by 和 publication；不读取或返回任何业务稿件。
    """
    return DouyinPublicationMatchResult(**match_douyin_publications(
        [work.model_dump(mode="json") for work in works]
    ))
