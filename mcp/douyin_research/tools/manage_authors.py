"""查询、添加和删除抖音研究作者。"""

from typing import Annotated

from mcp.types import ToolAnnotations
from pydantic import Field

from ..server import mcp
from ..services import authors
from .schemas import AuthorAction, AuthorListResult, AuthorManagementResult, DisplayName


@mcp.tool(annotations=ToolAnnotations(openWorldHint=True))
def analysis_manage_authors(
    action: Annotated[AuthorAction, Field(description="查询、添加或删除作者。")] = "list",
    profile_url: Annotated[str, Field(description="作者抖音主页；添加或删除时必填。")] = "",
    display_name: Annotated[DisplayName, Field(description="作者显示名；添加时可留空以读取抖音昵称。")] = "",
) -> AuthorListResult | AuthorManagementResult:
    """查看抖音研究作者，或按主页添加、更新和删除作者。

    入参：
        action：list 查询名单、add 添加或更新、remove 删除，默认 list。
        profile_url：作者主页链接；add 和 remove 时必填。
        display_name：添加时使用的显示名；留空会尝试读取抖音昵称。

    出参：
        返回 authors 和 author_count。增删操作还返回变更的 author；昵称读取失败时返回 nickname_warning。
        作者及风格档案按抖音账号标识关联，保存在 Cloudflare D1。
    """
    if action == "list":
        return AuthorListResult(**authors.analysis_list_source_authors())

    if action == "add":
        changed = authors.analysis_add_source_author(profile_url, display_name)
    else:
        changed = authors.analysis_remove_source_author(profile_url)

    return AuthorManagementResult(
        **authors.analysis_list_source_authors(),
        action=action,
        author=changed.get("author"),
        nickname_warning=changed.get("nickname_warning"),
    )
