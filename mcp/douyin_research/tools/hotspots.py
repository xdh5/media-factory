"""四个平台的热点查询接口。"""

from typing import Annotated

from pydantic import Field

from ..infrastructure.hotspot_sources import fetch_hotspots
from ..schemas.hotspots import HotspotRankingResult

Limit = Annotated[int, Field(ge=1, le=100, description="最多返回的热点条数，按平台原榜单顺序截取；不足时返回实际条数")]


def hotspots_get_zhihu(limit: Limit = 50) -> HotspotRankingResult:
    """查询知乎当前热榜，用于了解近期热门问题和发现选题。按榜单顺序返回问题标题、排名、热度和问题链接，并提供采集时间。通过limit指定最多返回条数。"""
    return HotspotRankingResult(**fetch_hotspots("zhihu", limit))


def hotspots_get_kuaishou(limit: Limit = 50) -> HotspotRankingResult:
    """查询快手当前首页热榜，用于了解热门话题和发现选题。按榜单顺序返回热点标题、排名、热度和搜索链接，保留置顶标记，并提供采集时间。通过limit指定最多返回条数。"""
    return HotspotRankingResult(**fetch_hotspots("kuaishou", limit))


def hotspots_get_douyin(limit: Limit = 50) -> HotspotRankingResult:
    """查询抖音当前热搜主榜，用于了解热门话题和发现选题。按榜单顺序返回热点标题、排名、热度和热点页链接，并提供采集时间。通过limit指定最多返回条数。"""
    return HotspotRankingResult(**fetch_hotspots("douyin", limit))


def hotspots_get_bilibili(limit: Limit = 50) -> HotspotRankingResult:
    """查询B站当前站内热搜词榜，用于了解热门搜索话题和发现选题。按榜单顺序返回热搜标题、排名、热度和搜索链接，并提供采集时间。通过limit指定最多返回条数。"""
    return HotspotRankingResult(**fetch_hotspots("bilibili", limit))
