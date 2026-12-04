"""Factory 抖音研究 MCP 注册与启动。"""

from fastmcp import FastMCP

from .tools import register_tools

mcp = FastMCP(
    "douyin-research",
    instructions="管理 Factory 的抖音研究作者名单，支持查看、添加、更新和删除。作品采集、热点和指标查询使用独立媒体分析 MCP。",
)
register_tools(mcp)

if __name__ == "__main__":
    mcp.run(transport="stdio", show_banner=False)
