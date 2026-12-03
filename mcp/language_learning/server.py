"""语言学习 MCP 注册与服务实例。"""

import warnings
from importlib import import_module

warnings.filterwarnings("ignore", message=r"Field 'lifespan' has an incomplete definition.*")

from mcp.server.fastmcp import FastMCP

from .config import SERVER_INSTRUCTIONS, SERVER_NAME

mcp = FastMCP(SERVER_NAME, instructions=SERVER_INSTRUCTIONS)

_TOOL_MODULES = (
    "get_pack_deduplication",
    "get_production_plan",
    "validate_pack_words",
    "crop_pack_subjects",
    "commit_pack",
    "start_production",
    "poll_task",
)

for _tool_module in _TOOL_MODULES:
    import_module(f"{__package__}.tools.{_tool_module}")

__all__ = ["mcp"]
