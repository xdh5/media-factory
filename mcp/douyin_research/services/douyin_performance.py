"""只读获取当前登录抖音账号的公开作品和原始指标。"""

from datetime import datetime
from zoneinfo import ZoneInfo

from ..infrastructure.douyin_creator import read_creator_works

BEIJING_TIMEZONE = ZoneInfo("Asia/Shanghai")


def gather_douyin_works(progress=None) -> dict:
    """返回作品信息、发布时间和平台原始指标。"""
    if progress:
        progress("正在读取当前抖音账号的公开作品及原始指标")
    snapshot = read_creator_works(metrics_only=True)
    details = {str(item["id"]): item.get("metrics") or {}
               for response in snapshot["metrics"] for item in response["items"]}
    works = []
    for work in snapshot["works"]:
        work_id = str(work["aweme_id"])
        timestamp = (work.get("timer") or {}).get("public_time") or work["create_time"]
        works.append({
            "work_id": work_id,
            "title": work.get("item_title") or work.get("desc") or "",
            "published_at": datetime.fromtimestamp(timestamp, BEIJING_TIMEZONE).isoformat(),
            "duration_seconds": work["duration"] / 1000 if work.get("duration") else None,
            "statistics": work.get("statistics"),
            "metrics": details.get(work_id),
        })
    return {"observed_at": datetime.now(BEIJING_TIMEZONE).isoformat(),
            "public_works": len(works), "works": works}
