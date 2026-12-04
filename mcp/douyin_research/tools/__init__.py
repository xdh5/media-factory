"""注册抖音研究工具，热点查询标记为只读。"""

from mcp.types import ToolAnnotations

from .collection import finance_manage_authors, finance_start_collection, finance_finalize_collection, douyin_research_get_task
from .hotspots import hotspots_get_douyin, hotspots_get_kuaishou, hotspots_get_bilibili, hotspots_get_zhihu


def register_tools(server) -> None:
    """注册作者、采集闭环和四个平台热点。"""
    for handler in (finance_manage_authors, finance_start_collection, finance_finalize_collection, douyin_research_get_task):
        server.tool()(handler)
    for handler in (hotspots_get_douyin, hotspots_get_kuaishou, hotspots_get_bilibili, hotspots_get_zhihu):
        server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))(handler)
