"""按关键词下载 Pexels 视频素材。"""

import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from .download_material import download_material


class PexelsRequestError(RuntimeError):
    """Pexels 素材接口请求失败。"""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message)
        self.details = details or {}


def _request_json(url: str, *, headers: dict[str, str] | None = None) -> dict:
    request = Request(url, headers={"User-Agent": "media-factory/1.0", **(headers or {})})
    try:
        with urlopen(request, timeout=30) as response:
            raw = response.read(8 * 1024 * 1024 + 1)
    except HTTPError as exc:
        detail = exc.read(2048).decode("utf-8", errors="replace")
        exc.close()
        raise PexelsRequestError(
            f"视频素材接口请求失败（HTTP {exc.code}）：{detail[:300]}",
            {"url": url, "status": exc.code},
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise PexelsRequestError(f"连接视频素材接口失败：{exc}", {"url": url}) from exc
    if len(raw) > 8 * 1024 * 1024:
        raise PexelsRequestError("视频素材接口响应超过8MB", {"url": url})
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PexelsRequestError("视频素材接口返回的不是有效 JSON", {"url": url}) from exc
    if not isinstance(payload, dict):
        raise PexelsRequestError("视频素材接口必须返回 JSON 对象", {"url": url})
    return payload


def _best_variant(variants: list[dict], orientation: str, target_size: str) -> dict | None:
    valid = [
        row for row in variants
        if str(row.get("url") or row.get("link") or "").startswith("https://")
        and int(row.get("width") or 0) > 0
        and int(row.get("height") or 0) > 0
    ]
    if not valid:
        return None
    target_width, target_height = map(int, target_size.lower().split("x"))
    target_pixels = target_width * target_height

    def score(row: dict) -> tuple[int, int]:
        width, height = int(row.get("width") or 0), int(row.get("height") or 0)
        matches = (
            (orientation == "landscape" and width >= height)
            or (orientation == "portrait" and height > width)
            or (orientation == "square" and abs(width - height) <= max(width, height) * 0.15)
        )
        return (1 if matches else 0, -abs(width * height - target_pixels))
    return max(valid, key=score)


def _search_pexels(query: str, orientation: str, limit: int, api_key: str, target_size: str) -> list[dict]:
    payload = _request_json(
        "https://api.pexels.com/v1/videos/search" + "?" + urlencode({
            "query": query,
            "orientation": orientation,
            "locale": "en-US",
            "per_page": limit,
        }),
        headers={"Authorization": api_key},
    )
    results = []
    for row in payload.get("videos") or []:
        variant = _best_variant([
            {**item, "url": item.get("link")} for item in row.get("video_files") or []
            if str(item.get("file_type") or "") == "video/mp4"
        ], orientation, target_size)
        if not variant:
            continue
        user = row.get("user") if isinstance(row.get("user"), dict) else {}
        creator = str(user.get("name") or "Pexels 创作者")
        results.append({
            "provider": "pexels",
            "id": str(row.get("id") or ""),
            "title": str(row.get("url") or "").rstrip("/").rsplit("/", 1)[-1].replace("-", " "),
            "page_url": str(row.get("url") or "https://www.pexels.com"),
            "download_url": str(variant.get("url") or ""),
            "preview_url": str(row.get("image") or ""),
            "duration": float(row.get("duration") or 0),
            "width": int(variant.get("width") or 0),
            "height": int(variant.get("height") or 0),
            "creator": creator,
            "attribution": f"Video by {creator} on Pexels",
            "attribution_url": "https://www.pexels.com",
        })
    return results


def search_pexels(query: str, *, orientation: str = "landscape", limit: int = 15,
                  target_size: str = "1920x1080") -> list[dict]:
    """按关键词检索视频，保留供选片和署名使用的素材信息。"""
    load_dotenv()
    key = os.getenv("PEXELS_API_KEY")
    if not key:
        raise PexelsRequestError("缺少 PEXELS_API_KEY，无法为缺图镜头搜索实拍素材")
    return _search_pexels(query, orientation, limit, key, target_size)


def download_pexels(query: str, output_dir: str | Path, *, count: int = 1,
                    orientation: str = "landscape", target_size: str = "1920x1080") -> list[str]:
    """按关键词下载 Pexels 视频，返回本地文件路径列表。

    Args:
        query: 搜索关键词。
        output_dir: 文件保存目录。
        count: 下载数量，范围 1～40。
        orientation: 视频方向，支持 landscape、portrait、square。
        target_size: 优先选择的清晰度，例如 1920x1080。

    Returns:
        实际下载的视频文件绝对路径列表，数量受搜索结果限制。
    """
    if not 1 <= count <= 40:
        raise ValueError("count 必须为 1～40")
    if orientation not in {"landscape", "portrait", "square"}:
        raise ValueError("orientation 必须为 landscape、portrait 或 square")
    width, height = map(int, target_size.lower().split("x"))
    if width <= 0 or height <= 0:
        raise ValueError("target_size 的宽高必须大于 0")
    candidates = search_pexels(query, orientation=orientation, limit=count, target_size=target_size)
    return [download_material(row["download_url"], Path(output_dir) / f"pexels-{row['id']}.mp4")
            for row in candidates[:count]]
