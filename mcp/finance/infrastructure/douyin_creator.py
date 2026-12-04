"""使用 Factory 采集 Cookie 直接读取抖音创作者作品和指标。"""

import os

import requests
from dotenv import load_dotenv

from media_factory_mcp.infrastructure.paths import PROJECT_ROOT
from media_factory_mcp.douyin_research.services.list_author_works._profile import get_profile


CREATOR_ORIGIN = "https://creator.douyin.com"
WORK_LIST_PATH = "/janus/douyin/creator/pc/work_list"
WORK_METRICS_PATH = "/web/api/creator/item/mget"


def _read(session: requests.Session, path: str, params: dict, headers=None) -> dict:
    response = session.get(CREATOR_ORIGIN + path, params=params, headers=headers, timeout=30)
    response.raise_for_status()
    try:
        result = response.json()
    except requests.exceptions.JSONDecodeError as exc:
        raise RuntimeError("抖音创作者接口未返回 JSON，请检查 DY_COOKIES 登录状态或平台验证要求") from exc
    if result.get("status_code") != 0:
        raise RuntimeError(
            f"抖音创作者接口业务状态码 {result.get('status_code')}；"
            "请在创作者中心核实登录，并更新 Factory 的 DY_CREATOR_COOKIES，不能仅凭 Cookie 存在判定授权有效"
        )
    return result


def read_creator_works(*, metrics_only: bool = False) -> dict:
    """返回公开作品和原始指标；只读取 DY_CREATOR_COOKIES 当前登录账号。"""
    load_dotenv(PROJECT_ROOT / ".env")
    cookie = os.getenv("DY_CREATOR_COOKIES", "").strip()
    if not cookie:
        raise RuntimeError("缺少 DY_CREATOR_COOKIES，请在 Factory 配置抖音创作者登录 Cookie")
    with requests.Session() as session:
        session.headers.update({
            "Cookie": cookie,
            "User-Agent": get_profile()["ua"],
            "Referer": CREATOR_ORIGIN + "/creator-micro/content/manage",
        })
        works = []
        cursor = 0
        while True:
            response = _read(session, WORK_LIST_PATH, {
                "status": 0, "count": 12, "max_cursor": cursor,
                "scene": "star_atlas", "device_platform": "android", "aid": 1128,
            })
            data = response.get("data", response)
            items = data.get("aweme_list", data.get("work_list"))
            if not isinstance(items, list):
                raise RuntimeError("抖音创作者接口未返回作品列表")
            for work in items:
                status = work.get("status") or {}
                if (work.get("status_value") == 102 and status.get("private_status") == 0
                        and all(status.get(key) is False for key in (
                            "is_private", "self_see", "is_delete", "is_prohibited", "in_reviewing"))):
                    works.append(work)
            if not data.get("has_more"):
                break
            next_cursor = data.get("max_cursor", data.get("cursor"))
            if next_cursor is None or str(next_cursor) == str(cursor):
                raise RuntimeError("抖音作品分页游标未前进")
            cursor = next_cursor
        metrics = []
        for work in works:
            work_id = work.get("aweme_id", work.get("item_id"))
            if not work_id:
                raise RuntimeError("抖音作品缺少作品 ID")
            response = _read(session, WORK_METRICS_PATH, {
                "ids": work_id, "fields": "metrics" if metrics_only else "metrics,review,play_info",
            }, {"Agw-Js-Conv": "str"})
            if not any(str(item.get("id")) == str(work_id) for item in response.get("items", [])):
                raise RuntimeError(f"抖音指标接口未返回作品 {work_id} 的指标")
            metrics.append(response)
    return {"works": works, "metrics": metrics}
