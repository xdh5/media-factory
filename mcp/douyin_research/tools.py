"""抖音研究作者管理工具。"""

from types import ModuleType
from typing import Annotated, Literal

from fastmcp import FastMCP
from fastmcp.dependencies import Depends
from mcp.types import ToolAnnotations
from pydantic import Field, JsonValue

from .services import authors


def get_author_service() -> ModuleType:
    """注入 Factory 作者名单服务。"""
    return authors


def register_tools(mcp: FastMCP) -> None:
    """注册作者名单管理工具。"""

    @mcp.tool(annotations=ToolAnnotations(openWorldHint=True))
    def analysis_manage_authors(
        action: Annotated[
            Literal["list", "add", "remove"],
            Field(
                description="操作：list 查询、add 添加或更新、remove 删除，默认 list。"
            ),
        ] = "list",
        profile_url: Annotated[
            str,
            Field(description="作者主页、分享文字或账号标识；add 和 remove 时必填。"),
        ] = "",
        display_name: Annotated[
            str, Field(description="作者显示名；添加时留空会读取平台昵称。")
        ] = "",
        *,
        service: ModuleType = Depends(get_author_service),
    ) -> Annotated[
        dict[str, JsonValue],
        Field(
            description="authors 为当前作者名单，author_count 为数量；增删操作还返回 author，昵称读取异常时附带 nickname_warning。"
        ),
    ]:
        """保存你想持续研究的抖音作者，或查看、移除名单中的作者。

        重复添加会更新作者信息；名单保存在 Cloudflare 数据库。

        入参：
            action：操作：list 查询、add 添加或更新、remove 删除，默认 list。
            profile_url：作者主页、分享文字或账号标识；add 和 remove 时必填。
            display_name：作者显示名；添加时留空会读取平台昵称。

        出参：
            authors 为当前作者名单，author_count 为数量；增删操作还返回 author，昵称读取异常时附带 nickname_warning。"""
        if action == "list":
            return service.analysis_list_source_authors()
        if action == "add":
            changed = service.analysis_add_source_author(profile_url, display_name)
        else:
            changed = service.analysis_remove_source_author(profile_url)
        return {**changed, **service.analysis_list_source_authors()}
