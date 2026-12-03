"""财经 MCP 注册与服务实例。"""

import warnings

warnings.filterwarnings("ignore", message=r"Field 'lifespan' has an incomplete definition.*")

from mcp.server.fastmcp import FastMCP
from media_factory_mcp.finance.config.server import SERVER_NAME, SERVER_INSTRUCTIONS
from .tools import register_tools
from .resources.reference_image import read_storyboard_reference
from .services.author_styles import read_methodology

def create_server() -> FastMCP:
    """创建并注册财经 MCP。"""
    server = FastMCP(SERVER_NAME, instructions=SERVER_INSTRUCTIONS)
    register_tools(server)
    server.resource("finance://storyboard/style-reference", mime_type="image/png")(read_storyboard_reference)
    server.resource("finance://author-style/{name}", mime_type="text/markdown")(read_methodology)
    return server

mcp = create_server()
