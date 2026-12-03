"""四个平台的热点查询接口。"""

from typing import Annotated

from pydantic import Field

from .infrastructure.sources import fetch_hotspots

Limit = Annotated[int, Field(ge=1, le=100, description="最多返回条数，按原榜单顺序截取")]


def hotspots_get_xiaohongshu(limit: Limit = 50) -> dict:
    """获取小红书搜索热榜；平台限制访问时返回实际错误，不代表没有热点。"""
    return fetch_hotspots("xiaohongshu", limit)


def hotspots_get_kuaishou(limit: Limit = 50) -> dict:
    """获取快手首页热榜，保留置顶标记和平台原始顺序。"""
    return fetch_hotspots("kuaishou", limit)


def hotspots_get_douyin(limit: Limit = 50) -> dict:
    """获取抖音热搜榜，只读取主榜，不混入上升榜。"""
    return fetch_hotspots("douyin", limit)


def hotspots_get_bilibili(limit: Limit = 50) -> dict:
    """获取B站站内热搜词榜，返回平台热度而非热门视频播放量。"""
    return fetch_hotspots("bilibili", limit)
