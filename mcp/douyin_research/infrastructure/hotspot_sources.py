"""公开榜单采集与统一字段映射。"""

import json
import re
from datetime import datetime, timezone
from urllib.parse import quote

import requests
from mcp.server.fastmcp.exceptions import ToolError

SOURCES = {
    "zhihu": ("知乎", "热榜", "https://api.zhihu.com/topstory/hot-lists/total?limit=50"),
    "kuaishou": ("快手", "首页热榜", "https://www.kuaishou.com/?isHome=1"),
    "douyin": ("抖音", "热搜榜", "https://aweme.snssdk.com/aweme/v1/hot/search/list/"),
    "bilibili": ("B站", "热搜词榜", "https://s.search.bilibili.com/main/hotword?limit=50"),
}
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def _heat(value):
    """统一数值单位，原始文本另行保留；缺失值不写成零。"""
    if value is None or value == "":
        return None
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([万亿wW]?)(?:热度)?", str(value).strip())
    if not match:
        return None
    return int(float(match[1]) * {"": 1, "万": 10000, "w": 10000, "W": 10000, "亿": 100000000}[match[2]])


def _item(identifier, title, hot, url, *, tag=None):
    return {"id": str(identifier), "title": title, "hot": _heat(hot),
            "hot_text": str(hot) if hot is not None else None, "url": url, "tag": tag}


def _zhihu(response):
    payload = response.json()
    if "error" in payload:
        raise ToolError(f"知乎接口返回 code={payload['error']['code']}：{payload['error'].get('message')}")
    return [_item(row["target"]["id"], row["target"]["title"], row.get("detail_text"),
                  f"https://www.zhihu.com/question/{row['target']['id']}",
                  tag=row.get("card_label", {}).get("type")) for row in payload["data"]]


def _douyin(response):
    payload = response.json()
    if payload["status_code"] != 0:
        raise ToolError(f"抖音接口返回 code={payload['status_code']}")
    return [_item(row["sentence_id"], row["word"], row.get("hot_value"),
                  f"https://www.douyin.com/hot/{row['sentence_id']}") for row in payload["data"]["word_list"]]


def _bilibili(response):
    payload = response.json()
    if payload["code"] != 0:
        raise ToolError(f"B站接口返回 code={payload['code']}：{payload.get('message')}")
    return [_item(row["hot_id"], row["show_name"], row.get("heat_score"),
                  f"https://search.bilibili.com/all?keyword={quote(row['keyword'], safe='')}") for row in payload["list"]]


def _kuaishou(response):
    marker = "window.__APOLLO_STATE__="
    html = response.text
    start = html.index(marker) + len(marker)
    payload, _ = json.JSONDecoder().raw_decode(html[start:].lstrip())
    state = payload["defaultClient"]
    rank_key = next(key for key in state["ROOT_QUERY"] if key.startswith("visionHotRank("))
    ranking = state[state["ROOT_QUERY"][rank_key]["id"]]
    if ranking["result"] != 1:
        raise ToolError(f"快手热榜返回 result={ranking['result']}")
    items = []
    for reference in ranking["items"]:
        row = state[reference["id"]]
        items.append(_item(row["id"], row["name"], row.get("hotValue"),
                           f"https://www.kuaishou.com/search/video?searchKey={quote(row['name'], safe='')}",
                           tag=row.get("tagType")))
    return items


PARSERS = {"zhihu": _zhihu, "kuaishou": _kuaishou, "douyin": _douyin, "bilibili": _bilibili}


def fetch_hotspots(platform, limit):
    """每次读取实际榜单，失败明确报错，不保存本地榜单缓存。"""
    name, board, url = SOURCES[platform]
    headers = {"User-Agent": USER_AGENT, "Referer": "https://www.bilibili.com/" if platform == "bilibili" else url}
    if platform == "zhihu":
        headers = {"User-Agent": "ZhihuHybrid DefaultPack/1.0.0 Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X)",
                   "Referer": "https://www.zhihu.com/"}
    try:
        response = requests.get(url, headers=headers, timeout=25)
        response.raise_for_status()
        items = PARSERS[platform](response)
    except requests.RequestException as exc:
        status = exc.response.status_code if exc.response is not None else None
        reason = f"HTTP {status}" if status else type(exc).__name__
        raise ToolError(f"{name}热点请求失败：{reason}") from exc
    except (ValueError, KeyError, IndexError, StopIteration, TypeError) as exc:
        raise ToolError(f"{name}未返回可识别的热榜，页面或接口结构需要核查") from exc
    if not items:
        raise ToolError(f"{name}返回空榜单，不能确认当前热点")
    ranked = [{"rank": index, **item} for index, item in enumerate(items, 1)]
    return {"platform": platform, "name": name, "board": board, "source_url": url,
            "fetched_at": datetime.now(timezone.utc).isoformat(), "total": len(items),
            "returned": min(limit, len(items)), "items": ranked[:limit]}
