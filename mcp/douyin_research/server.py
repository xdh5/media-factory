"""抖音研究 MCP 注册。"""

from importlib import import_module

from mcp.server.fastmcp import FastMCP

mcp = FastMCP(
    "douyin-research",
    instructions="管理抖音研究作者名单，保存作者风格蒸馏结果，并将抖音作品与各业务线的发布记录匹配。",
)

for _tool_module in ("manage_authors", "save_author_style", "match_publications", "rewrite_sources"):
    import_module(f"{__package__}.tools.{_tool_module}")

__all__ = ["mcp"]
