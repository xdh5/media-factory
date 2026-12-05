"""统一发布 MCP 注册与服务实例。"""

import warnings
from importlib import import_module

from mcp.server.fastmcp import FastMCP

from tools.runtime_profile import publishing_enabled

warnings.filterwarnings("ignore", message=r"Field 'lifespan' has an incomplete definition.*")


mcp = FastMCP("media-factory-publishing")

_TOOL_MODULES = (
    "list_account_groups",
    "preview",
    "start_batch",
    "batch_status",
)

if publishing_enabled():
    for module in _TOOL_MODULES:
        import_module(f"{__package__}.tools.{module}")
    for module in ("records", "preparation"):
        import_module(f"{__package__}.tools.{module}").register_tools(mcp)
