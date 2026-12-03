"""注册四个平台的只读热点工具。"""

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .tools import (
    hotspots_get_bilibili,
    hotspots_get_douyin,
    hotspots_get_kuaishou,
    hotspots_get_zhihu,
)

mcp = FastMCP(
    "media-factory-hotspots",
    instructions="查询抖音、快手、B站和知乎热点，返回排名、标题、热度、链接和采集时间。",
)

for handler in (
    hotspots_get_zhihu,
    hotspots_get_kuaishou,
    hotspots_get_douyin,
    hotspots_get_bilibili,
):
    mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))(handler)
