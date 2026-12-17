"""读取 D1 作者风格与财经作者档案。"""

from typing import Literal

from tools.cloudflare.database.author_styles import get_author_style, list_author_styles


def finance_manage_author_styles(action: Literal["list", "get"] = "list", author: str = "") -> dict:
    """只读访问 D1 作者风格。list列出档案，get读取指定或默认档案。

    author可用作者主页、账号ID或唯一昵称；省略时读取 D1 默认作者。
    蒸馏由媒体分析MCP准备，保存和设置默认作者由抖音研究MCP写入 D1。
    """
    if action == "list":
        return {"records": list_author_styles()}
    if action == "get":
        return get_author_style(author)
    raise ValueError("仅支持 list 和 get")
