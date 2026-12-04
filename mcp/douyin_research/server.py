"""注册抖音研究和四个平台热点工具。"""

from mcp.server.fastmcp import FastMCP

from .tools import register_tools

mcp = FastMCP(
    "media-factory-douyin-research",
    instructions="管理抖音采集作者，按作品分享链接或指定作者及条数采集完整原文，并查询抖音、快手、B站、知乎热点。"
    "采集使用 finance_start_collection，按返回标识用 douyin_research_get_task 查询；"
    "原文由宿主校对、审核，使用 finance_finalize_collection 提交，配额不足时继续处理返回的续采任务。"
    "研究仅提供素材和数据；正文、风格判断和热点筛选由宿主完成，不调用生成模型。"
    "需要定稿时由宿主结合财经写作档案原创生成，工具按现有协议校验和保存。"
    "四个平台热点工具分别返回真实榜单、来源和采集时间，平台缺失数据不能视为共同热点。",
)

register_tools(mcp)
