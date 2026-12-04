"""注册抖音研究工具，热点查询标记为只读。"""

from mcp.types import ToolAnnotations

from .collection import finance_manage_authors, finance_start_collection, douyin_research_get_task
from .media import douyin_research_download_video, douyin_research_transcribe_video
from ..workflows.douyin_analysis import finance_start_douyin_analysis
from .author_styles import douyin_research_prepare_author_style, douyin_research_manage_author_styles, douyin_research_get_style_alchemy_reference
from .hotspots import hotspots_get_douyin, hotspots_get_kuaishou, hotspots_get_bilibili, hotspots_get_zhihu


def register_tools(server) -> None:
    """注册作者、作品获取和四个平台热点。"""
    for handler in (finance_manage_authors, finance_start_collection,
                    douyin_research_download_video, douyin_research_transcribe_video,
                    finance_start_douyin_analysis, douyin_research_get_task,
                    douyin_research_prepare_author_style, douyin_research_manage_author_styles,
                    douyin_research_get_style_alchemy_reference):
        server.tool()(handler)
    for handler in (hotspots_get_douyin, hotspots_get_kuaishou, hotspots_get_bilibili, hotspots_get_zhihu):
        server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))(handler)
