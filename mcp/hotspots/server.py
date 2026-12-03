"""注册四个平台的只读热点工具。"""

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .tools import (
    hotspots_get_bilibili,
    hotspots_get_douyin,
    hotspots_get_kuaishou,
    hotspots_get_xiaohongshu,
)

mcp = FastMCP(
    "media-factory-hotspots",
    instructions="读取小红书、快手、抖音和B站的当前公开热榜。返回榜单位置、标题、热度、链接及采集时间。"
    "热度仅在各自平台内解释，不等于搜索人数或播放量，不跨平台直接比较。"
    "采集时间不是热点发生时间，当前榜单不证明持续升温。主题筛选由宿主完成。"
    "平台限制、网络失败和榜单结构变化作为工具错误返回，不提供虚构榜单。",
)

for handler in (
    hotspots_get_xiaohongshu,
    hotspots_get_kuaishou,
    hotspots_get_douyin,
    hotspots_get_bilibili,
):
    mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))(handler)
