"""抖音研究 MCP 注册。"""

from importlib import import_module

from mcp.server.fastmcp import FastMCP

mcp = FastMCP(
    "douyin-research",
    instructions="管理抖音研究作者名单，并保存媒体分析 MCP 提炼的作者风格档案、分析报告和写作 Skill。",
)

for _tool_module in ("manage_authors", "save_author_style"):
    import_module(f"{__package__}.tools.{_tool_module}")

__all__ = ["mcp"]
