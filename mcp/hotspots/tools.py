"""四个平台的热点查询接口。"""

from typing import Annotated

from pydantic import Field

from .infrastructure.sources import fetch_hotspots

Limit = Annotated[int, Field(ge=1, le=100, description="最多返回条数，按原榜单顺序截取")]


def hotspots_get_zhihu(limit: Limit = 50) -> dict:
    """获取知乎热榜。"""
    return fetch_hotspots("zhihu", limit)


def hotspots_get_kuaishou(limit: Limit = 50) -> dict:
    """获取快手首页热榜，保留置顶标记和平台原始顺序。"""
    return fetch_hotspots("kuaishou", limit)


def hotspots_get_douyin(limit: Limit = 50) -> dict:
    """获取抖音热搜榜。"""
    return fetch_hotspots("douyin", limit)


def hotspots_get_bilibili(limit: Limit = 50) -> dict:
    """获取B站站内热搜词榜。"""
    return fetch_hotspots("bilibili", limit)
