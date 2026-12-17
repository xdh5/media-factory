"""财经原稿内容校验与宿主定稿保存。"""

import re

from workflows.finance.parameters import ARTICLE_MAX_LINE_LENGTH, SUBTITLE_PAGE_LENGTH
from workflows.finance.errors.exceptions import WorkflowStepError
from tools.video.subtitle import InvalidParameterError, validate_subtitle_pages
from workflows.finance.steps.drafts import bare_text, validate_publication_hashtags, _SERIAL_REFERENCE_PATTERN
from workflows.finance.infrastructure.scripts import list_editorial_drafts
from media_factory_mcp.finance.infrastructure.collection import write_editorial_drafts

def validate_source_hook(source_text: str, hook: str) -> None:
    source = str(source_text or "").strip()
    if not hook or hook not in source:
        raise WorkflowStepError("db_source_hook 必须是数据库原稿中的连续原文片段")


def validate_article(editorial: dict) -> dict:
    processed_hook = str(editorial["source_hook"]).strip()
    article = str(editorial.get("article") or "").strip()
    if not bare_text(article).startswith(bare_text(processed_hook)):
        raise WorkflowStepError("正文必须以定稿黄金钩子开头")
    long_lines = [(index, len(line.strip())) for index, line in enumerate(article.splitlines(), 1) if len(line.strip()) > ARTICLE_MAX_LINE_LENGTH]
    if long_lines:
        detail = "、".join(f"第{index}行 {size}字" for index, size in long_lines)
        raise WorkflowStepError(f"正文存在超过 {ARTICLE_MAX_LINE_LENGTH} 字的行：{detail}", {"long_lines": long_lines})
    return {"article": article, "source_hook": processed_hook, "replacements": editorial.get("replacements") or []}


def validate_editorial(source_text: str, editorial: dict, caption: str = "", previous: dict | None = None) -> dict:
    """检查整理稿正文、来源、原标题和分镜。"""
    if not isinstance(editorial, dict):
        raise WorkflowStepError("正常稿件必须提供 editorial 定稿对象")
    original_hook = str(editorial.get("db_source_hook") or "").strip()
    validate_source_hook(source_text, original_hook)
    article = validate_article(editorial)
    if _SERIAL_REFERENCE_PATTERN.search(article["article"]):
        raise WorkflowStepError("定稿正文不能包含连载指涉")
    if editorial.get("source_kind") != "rewrite":
        raise WorkflowStepError("财经只接受整理稿")
    title, short_title = editorial.get("title") or "", editorial.get("short_title") or ""
    original_title = re.sub(r"(?:#[^#\s]+\s*)+$", "", caption).strip()
    if not original_title or original_title == "无文案":
        raise WorkflowStepError("原作品没有可用标题")
    if title and title != original_title:
        raise WorkflowStepError("整理稿须沿用原作品标题")
    if short_title not in original_title or not min(6, len(original_title)) <= len(short_title) <= 16:
        raise WorkflowStepError("短标题须从原标题连续截取 6～16 字，不足 6 字时沿用全题")
    metadata = {"title": original_title, "short_title": short_title}
    storyboard = str(editorial.get("storyboard") or "").strip()
    shots = [row for row in storyboard.splitlines() if row.strip()]
    narration = [row for row in article["article"].splitlines() if row.strip()]
    # 旧稿补登记封面时沿用已保存的分屏，不要求重做正文。
    unchanged = previous and previous.get("article") == article["article"] and previous.get("storyboard")
    if unchanged and "subtitle_pages" in previous:
        editorial.setdefault("subtitle_pages", previous["subtitle_pages"])
    try:
        validate_subtitle_pages(narration, editorial.get("subtitle_pages", {}), max_characters=SUBTITLE_PAGE_LENGTH)
    except InvalidParameterError as error:
        raise WorkflowStepError(error.message) from error
    if len(shots) != len(narration) or any(len(row.split("|")) != 2 or
            not all(field.strip() for field in row.split("|")) for row in shots):
        raise WorkflowStepError("每行正文须对应一条画面描述和搜索关键词")
    return {**article, **metadata, "source_kind": "rewrite", "topic": original_title,
            "storyboard": storyboard, "db_source_hook": original_hook,
            "subtitle_pages": editorial.get("subtitle_pages", {}),
            "cover_images": editorial.get("cover_images", {}),
            "hashtags": validate_publication_hashtags(editorial.get("hashtags"))}


def save_editorial_drafts(records: list[dict]) -> dict:
    """保存宿主 Agent 编写的未使用稿件定稿。"""
    sources = {row["aweme_id"]: row for row in list_editorial_drafts(False)["records"]}
    validated = []
    for record in records:
        source = sources.get(str(record["aweme_id"]))
        if source is None:
            raise WorkflowStepError("只能定稿未使用的财经稿件")
        content = validate_editorial(source["transcript_corrected"], record["editorial"], source["caption"],
                                     source.get("editorial"))
        validated.append({"aweme_id": record["aweme_id"], "editorial": content})
    return write_editorial_drafts(validated)
