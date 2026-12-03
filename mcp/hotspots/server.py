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
    instructions="提供抖音热搜主榜、快手首页热榜、B站热搜词榜和知乎热榜查询。"
    "按目标平台选择对应工具；查询多个平台时分别调用。四个工具共用limit参数和结构化榜单结果。",
)

for handler in (
    hotspots_get_zhihu,
    hotspots_get_kuaishou,
    hotspots_get_douyin,
    hotspots_get_bilibili,
):
    mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))(handler)
