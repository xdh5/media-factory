"""抖音研究 MCP 标准输入输出启动入口。"""

from .server import mcp

if __name__ == "__main__":
    mcp.run(transport="stdio")
