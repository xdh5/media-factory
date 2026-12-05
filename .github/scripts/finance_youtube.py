"""财经 YouTube 自动任务：确定长短片素材及排期，使用共用发布服务。"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime
from zoneinfo import ZoneInfo

from tools.database.production_records import list_production_outputs
from tools.paths import PROJECT_CACHE_ROOT
from media_factory_mcp.publishing.services.account_routes import configured_account_routes, resolve_account_group
from media_factory_mcp.publishing.services.outputs import select_outputs, output_asset
from media_factory_mcp.publishing.services.publications import prepare_publications, execute_prepared_publications


def check_youtube_account() -> list[dict]:
    """核实财经自动任务使用的全部 YouTube 账号。"""
    return resolve_account_group("finance", "finance", ["youtube"])


async def check_accounts(publish_date: str) -> dict:
    routes = await asyncio.to_thread(check_youtube_account)
    return {"status": "ready", "publish_date": publish_date,
            "accounts": [row["platform_account_id"] for row in routes]}


def _publish_day(publish_date: str, variant: str) -> dict:
    if variant not in {"long", "short"}:
        raise ValueError("财经 YouTube 版本只能是 long 或 short")
    rows = list_production_outputs(publish_date=publish_date, business_line="finance")
    items = [item for item in select_outputs(rows, ["finance"]) if int(item.get("content_part") or 1) == 1]
    if not items:
        raise ValueError("找不到本期财经成片")
    routes = configured_account_routes("finance", "finance", ["youtube"])
    scheduled_at = f"{publish_date}T18:00:00+08:00"
    future = datetime.fromisoformat(scheduled_at) > datetime.now(ZoneInfo("Asia/Shanghai"))
    entries, manifests = [], {}
    for item in items:
        directory = PROJECT_CACHE_ROOT / "publishing" / item["run_id"] / item["content_kind"] / str(item["content_part"])
        part = int(item.get("content_part") or 1)
        remote_directory = item["run_id"] + (f"-part{part}" if part > 1 else "")
        prefix = f"runs/finance/{remote_directory}"
        manifest_path = directory / "youtube-publication-manifest.json"
        manifests[(item["run_id"], part)] = manifest_path
        metadata = {"object_key": f"{prefix}/manifest.json", "destination_path": str(manifest_path),
                    "parameter": "description", "read_as": "json", "json_field": "youtube_description", "overwrite": True}
        if variant == "long":
            video, assets = output_asset(item, directory)
            assets.append({"object_key": f"{prefix}/cover-widescreen.png", "destination_path": str(directory / "cover-widescreen.png"),
                           "parameter": "thumbnail_path", "overwrite": False})
        else:
            video = directory / "youtube-short.mp4"
            assets = [{"object_key": f"{prefix}/youtube-short.mp4", "destination_path": str(video),
                       "parameter": "file", "overwrite": False}]
        for route in routes:
            aliases = [f"{value}:youtube-{variant}" for value in item["publication_id_aliases"]]
            if variant == "long":
                aliases.extend(item["publication_id_aliases"])
            record = {"business_line": "finance", "run_id": item["run_id"], "content_part": part,
                      "publication_id": f"{item['production_id']}:youtube-{variant}", "publication_id_aliases": aliases,
                      "platform": "youtube", "title": item["title"]}
            parameters = {"title": item["title"], "file": str(video), "publication_id": record["publication_id"],
                          "youtube_options": {"privacy_status": "public", "category_id": "24", "language": "zh", "made_for_kids": False}}
            entries.append({"account_group": "finance", "account": route, "platform": "youtube", "record": record,
                            "parameters": parameters, "assets": [*assets, metadata],
                            "publish_mode": "scheduled" if future else "immediate", "publish_at": scheduled_at if future else "now"})
    prepared = prepare_publications(entries)
    for request, record in zip(prepared["publications"], prepared["records"], strict=True):
        manifest = json.loads(manifests[(record["run_id"], int(record["content_part"]))].read_text(encoding="utf-8"))
        target = request["targets"][0]
        target["title"] = manifest["title"] + " " + " ".join("#" + tag.lstrip("#") for tag in manifest["hashtags"])
        target["description"] = manifest["youtube_description"].rstrip() + "\n\n" + " ".join(
            "#" + tag.lstrip("#") for tag in manifest["youtube_hashtags"])
    result = execute_prepared_publications(prepared, print)
    if result["failed"]:
        raise RuntimeError(f"YouTube {variant} 发布失败：{result['failed']}")
    return result


async def publish_day(publish_date: str, variant: str) -> dict:
    return await asyncio.to_thread(_publish_day, publish_date, variant)
