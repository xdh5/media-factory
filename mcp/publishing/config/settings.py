"""统一发布 MCP 路径配置。"""

from media_factory_mcp.infrastructure.paths import PROJECT_CACHE_ROOT, PROJECT_ROOT as PROJECT_ROOT

MCP_ID = "publishing"
CACHE_ROOT = PROJECT_CACHE_ROOT / MCP_ID
