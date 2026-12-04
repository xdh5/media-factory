"""读取本地作者风格与财经写作上下文。"""

from typing import Literal

from media_factory_mcp.douyin_research.infrastructure.author_styles import get_style, list_styles
from ..services.author_styles import writing_context


def finance_manage_author_styles(action: Literal["list", "get", "write"] = "list", author: str = "") -> dict:
    """只读访问本地作者风格。list列出档案，get读取指定或默认档案，write附带正文和标签要求。

    author可用作者主页、账号ID、本地风格标识或唯一昵称；省略时读取本地默认作者。
    蒸馏、保存和设置默认作者由抖音研究MCP完成；本入口不访问风格数据库。
    """
    if action == "list":
        return list_styles()
    if action == "get":
        return get_style(author)
    return writing_context(author)
