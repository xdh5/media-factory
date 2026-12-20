"""财经原稿内容校验与宿主定稿保存。"""

import re

from workflows.finance.parameters import ARTICLE_MAX_LINE_LENGTH
from workflows.finance.errors.exceptions import WorkflowStepError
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
    title, short_title = str(editorial.get("title") or "").strip(), editorial.get("short_title") or ""
    original_title = re.sub(r"(?:#[^#\s]+\s*)+$", "", caption).strip()
    if not original_title or original_title == "无文案":
        raise WorkflowStepError("原作品没有可用标题")
    if len(original_title) <= 30:
        if title and title != original_title:
            raise WorkflowStepError("原作品标题不超过 30 字时，整理稿须沿用原作品标题")
        final_title = original_title
    else:
        if not title or not re.fullmatch(r"[^\r\n]{1,30}", title):
            raise WorkflowStepError("原作品标题超过 30 字，整理稿须提供一行不超过 30 字的精简标题")
        final_title = title
    if not isinstance(short_title, str) or not re.fullmatch(r"[^\r\n|]{6,16}", short_title.strip()):
        raise WorkflowStepError("短标题须用一行 6～16 个字符概括原标题")
    short_title = short_title.strip()
    metadata = {"title": final_title, "short_title": short_title}
    storyboard = str(editorial.get("storyboard") or "").strip()
    shots = [row for row in storyboard.splitlines() if row.strip()]
    narration = [row for row in article["article"].splitlines() if row.strip()]
    # 旧稿补登记封面时沿用已保存的分屏，不要求重做正文。
    unchanged = previous and previous.get("article") == article["article"] and previous.get("storyboard")
    if unchanged and "subtitle_pages" in previous:
        editorial.setdefault("subtitle_pages", previous["subtitle_pages"])
    if unchanged:
        shots = [row.rsplit("|", 1)[-1].strip() for row in shots]
        keyword_pattern = r"[A-Za-z]+(?: [A-Za-z]+){0,4}"
        keyword_error = "旧分镜每行正文须对应 1～5 个空格分隔的英文搜索词"
    else:
        keyword_pattern = r"[A-Za-z]+(?: [A-Za-z]+){2}"
        keyword_error = "每行正文须对应 3 个空格分隔的英文搜索词（如 library desk notebook）"
    if len(shots) != len(narration) or any(
        not re.fullmatch(keyword_pattern, row.strip()) for row in shots
    ):
        raise WorkflowStepError(keyword_error)
    storyboard = "\n".join(row.strip() for row in shots)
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
