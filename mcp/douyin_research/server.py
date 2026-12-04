"""注册抖音研究和四个平台热点工具。"""

from mcp.server.fastmcp import FastMCP

from .tools import register_tools

mcp = FastMCP(
    "media-factory-douyin-research",
    instructions="管理抖音采集作者，按作品分享链接或指定作者及条数采集完整原文，并查询抖音、快手、B站、知乎热点。"
    "采集使用 finance_start_collection，按返回标识用 douyin_research_get_task 查询；"
    "下载和转写完成后直接保存研究原文，返回实际数量和失败明细，不要求定稿或审核提交。"
    "研究仅提供素材和数据；正文、风格判断和热点筛选由宿主完成，不调用生成模型。"
    "四个平台热点工具分别返回真实榜单、来源和采集时间，平台缺失数据不能视为共同热点。",
)

register_tools(mcp)
