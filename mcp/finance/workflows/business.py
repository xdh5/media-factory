"""财经定稿与视频生产的业务入口。"""
from __future__ import annotations

import hashlib
from pathlib import Path

from media_factory_mcp.finance.resources.reference_image import (
    image_generation_reference,
)
from PIL import Image

import workflows.finance.workflow as _production
from tools.cloudflare.r2_files import upload_file
from workflows.finance.errors.exceptions import WorkflowStepError
from workflows.finance.infrastructure.scripts import list_editorial_drafts
from workflows.finance.infrastructure.storyboard_images import (
    save_storyboard_images,
    storyboard_hash,
)
from workflows.finance.parameters import (
    normalize_publish_date,
)

from . import articles as a
from . import editorial as e
from ..services.editorial import create_original_drafts


def finance_get_config() -> dict:
    """读取配音、素材、片头、字幕与合成的唯一生产配置。"""
    return {**_production.finance_get_config(), "image_generation_reference": image_generation_reference()}


def finance_manage_drafts(action: str = "list", missing_only: bool = True,
                           records: list[dict] | None = None) -> dict:
    """list 读取稿件，create 新增原创稿，save 保存已有来源。超过15字的台词由宿主按语义分屏，editorial.subtitle_pages 按正文非空行号保存原文片段数组。整理稿填写 source_kind="rewrite"，配套文案只需长短标题。"""
    if action == "list":
        return {**e.finance_list_editorial_drafts(missing_only), **a.finance_get_topics()}
    if action == "save" and records is not None:
        return e.finance_save_editorial_drafts(records)
    if action == "create" and records is not None:
        return create_original_drafts(records)
    raise WorkflowStepError("稿件操作必须为 list 或携带 records 的 save、create")


def finance_start_production(publish_date: str, content_part: int = 1, aweme_id: str = "") -> dict:
    """制作财经视频。整理稿指定原作品 aweme_id，留空自动领取原创稿。缺图镜头按搜索词下载 Pexels 视频。"""
    return _production.finance_start_production(publish_date, content_part, aweme_id=aweme_id)


def finance_manage_cover(aweme_id: str, image_paths: dict[str, str] | None = None) -> dict:
    """领取并登记封面。整理稿提交 landscape、portrait，原创稿另需 widescreen。"""
    source = next(row for row in list_editorial_drafts(False)["records"] if row["aweme_id"] == aweme_id)
    editorial = source["editorial"]
    rewrite = editorial.get("source_kind") == "rewrite"
    ratios = {"landscape": (4, 3), "portrait": (3, 4)}
    if not rewrite:
        ratios["widescreen"] = (16, 9)
    if image_paths is None:
        references = (("rewrite-cover-style-reference.png",) if rewrite else
                      ("cover-style-reference.png", "storyboard-style-reference.png"))
        return {"aweme_id": aweme_id, "topic": editorial["topic"], "article": editorial["article"],
                "title": editorial["title"], "short_title": editorial["short_title"],
                "highlighted_words": editorial.get("cover_highlights", []),
                "reference_image_paths": [str(Path("mcp/finance/resources") / name) for name in references],
                "instructions": (Path("mcp/finance/prompts") / ("rewrite-cover-image.md" if rewrite else "cover-image.md")).read_text(encoding="utf-8"),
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


def finance_manage_storyboard_images(aweme_id: str, image_paths: list[str] | None = None) -> dict:
    """按未使用稿件准备生图清单；传入逐镜 image_paths 则上传 R2 并入库，供 GitHub Runner 下载使用。"""
    source = next(row for row in list_editorial_drafts(False)["records"] if row["aweme_id"] == aweme_id)
    editorial = source["editorial"]
    if editorial.get("source_kind") == "rewrite":
        raise WorkflowStepError("整理稿仅交付画面描述和搜索关键词，无需分镜图片")
    rows = [row for row in editorial["storyboard"].splitlines() if row.strip()]
    if image_paths is not None:
        if len(image_paths) != len(rows):
            raise WorkflowStepError(f"本稿需要 {len(rows)} 张分镜图片")
        return save_storyboard_images(aweme_id, editorial["storyboard"],
                                      {f"shot-{i:03d}": path for i, path in enumerate(image_paths, 1)})
    image_root = Path("cache") / "finance" / "storyboard-images" / aweme_id / storyboard_hash(editorial["storyboard"])
    image_root.mkdir(parents=True, exist_ok=True)
    narration = [row for row in editorial["article"].splitlines() if row.strip()]
    return {"aweme_id": aweme_id, "image_generation_reference": image_generation_reference(),
            "image_requests": [
                {"id": f"shot-{i:03d}", "description": row.split("|", 1)[0], "narration": text,
                 "output_path": str(image_root / f"shot-{i:03d}.png")}
                for i, (row, text) in enumerate(zip(rows, narration), 1)]}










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
    finance_manage_drafts, finance_manage_cover, finance_manage_storyboard_images, finance_start_production, finance_get_task, finance_get_inventory,
)
