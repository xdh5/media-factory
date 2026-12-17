"""财经定稿与视频生产的业务入口。"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from PIL import Image

import workflows.finance.workflow as _production
from tools.cloudflare.r2_files import upload_file
from workflows.finance.errors.exceptions import WorkflowStepError
from workflows.finance.infrastructure.scripts import list_editorial_drafts
from workflows.finance.parameters import (
    normalize_publish_date,
)

from . import articles as a
from . import editorial as e


def finance_get_config() -> dict:
    """读取配音、素材、片头、字幕与合成的唯一生产配置。"""
    return _production.finance_get_config()


def finance_manage_drafts(action: Literal["list", "save"] = "list", missing_only: bool = True,
                           records: list[dict] | None = None) -> dict:
    """list 读取整理稿，save 保存已登记抖音来源的定稿。超过15字的台词由宿主按语义分屏，editorial.subtitle_pages 按正文非空行号保存原文片段数组。整理稿填写 source_kind="rewrite"、长短标题和四个发布话题 hashtags。"""
    if action == "list":
        return {**e.finance_list_editorial_drafts(missing_only), **a.finance_get_topics()}
    if action == "save" and records is not None:
        return e.finance_save_editorial_drafts(records)
    raise WorkflowStepError("稿件操作必须为 list 或携带 records 的 save")


def finance_start_production(publish_date: str, content_part: int = 1, aweme_id: str = "") -> dict:
    """制作整理稿长视频，按分镜搜索词下载 Pexels 实拍素材。可指定原作品编号，省略时领取已备齐封面的整理稿。"""
    return _production.finance_start_production(publish_date, content_part, aweme_id=aweme_id)


def finance_manage_cover(aweme_id: str, image_paths: dict[str, str] | None = None) -> dict:
    """领取并登记整理稿的 4:3 横版和 3:4 竖版封面。"""
    source = next(row for row in list_editorial_drafts(False)["records"] if row["aweme_id"] == aweme_id)
    editorial = source["editorial"]
    if not editorial or editorial.get("source_kind") != "rewrite":
        raise WorkflowStepError("请先保存整理稿定稿")
    ratios = {"landscape": (4, 3), "portrait": (3, 4)}
    if image_paths is None:
        return {"aweme_id": aweme_id, "topic": editorial["topic"], "article": editorial["article"],
                "title": editorial["title"], "short_title": editorial["short_title"],
                "reference_image_paths": ["mcp/finance/resources/rewrite-cover-style-reference.png"],
                "instructions": Path("mcp/finance/prompts/rewrite-cover-image.md").read_text(encoding="utf-8"),
                "image_requests": [{"id": orientation, "aspect_ratio": f"{width}:{height}",
                                    "output_path": str(Path("cache") / "finance" / "covers" / aweme_id / f"cover-{orientation}.png")}
                                   for orientation, (width, height) in ratios.items()]}
    if set(image_paths) != set(ratios):
        raise WorkflowStepError("请同时提交封面：" + "、".join(ratios))
    for orientation, (expected_width, expected_height) in ratios.items():
        with Image.open(image_paths[orientation]) as picture:
            width, height = picture.size
            if abs(width / height - expected_width / expected_height) > 0.02:
                raise WorkflowStepError(f"{orientation}封面须为{expected_width}:{expected_height}")
    assets = {}
    for orientation, value in image_paths.items():
        path = Path(value).resolve()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        stored = upload_file(path, f"finance/covers/{aweme_id}/{orientation}/{digest}{path.suffix.lower()}",
                             content_type="image/png" if path.suffix.lower() == ".png" else "image/jpeg")
        assets[orientation] = {"key": stored["key"], "url": stored["url"], "sha256": digest,
                               "title": editorial["title"], "short_title": editorial["short_title"]}
    e.finance_save_editorial_drafts([{"aweme_id": aweme_id, "editorial": {**editorial, "cover_images": assets}}])
    return {"aweme_id": aweme_id, "cover_images": assets}


def finance_get_task(workflow_id: str) -> dict:
    """查询完整视频生产流程，stage=completed代表成片已交付。"""
    return _production.get_production(workflow_id)


def finance_get_inventory(publish_date: str = "") -> dict:
    """只读查询稿件库存和近期话题；指定日期时同时返回成片及待生产分片，不占用稿件。"""
    result = {"sources": a.finance_get_source_stats(), "topics": a.finance_get_topics()}
    if publish_date:
        date = normalize_publish_date(publish_date)
        result.update({"outputs": a.finance_get_production_outputs(date),
                       "plan": a.finance_get_automation_plan(date)})
    return result


BUSINESS_TOOLS = (
    finance_get_config,
    finance_manage_drafts, finance_manage_cover, finance_start_production, finance_get_task, finance_get_inventory,
)
