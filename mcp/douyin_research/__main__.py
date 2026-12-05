"""启动抖音研究 MCP。"""

from .server import mcp


if __name__ == "__main__":
    mcp.run(transport="stdio", show_banner=False)
