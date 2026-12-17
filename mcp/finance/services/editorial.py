"""财经原稿内容校验与宿主定稿保存。"""

import hashlib
import re

from workflows.finance.parameters import ARTICLE_MAX_LINE_LENGTH
from workflows.finance.errors.exceptions import WorkflowStepError
from workflows.finance.steps.subtitle_pages import validate_subtitle_pages
from workflows.finance.steps.drafts import bare_text, validate_metadata, _cover_lines, _cover_highlights, _SERIAL_REFERENCE_PATTERN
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


def validate_cover(title: str, editorial: dict) -> dict:
    lines = _cover_lines(editorial.get("cover_lines"))
    if bare_text("".join(lines)) != bare_text(title):
        raise WorkflowStepError("封面各行拼接后的文字必须与确定标题一致")
    highlights = _cover_highlights(title, editorial.get("cover_highlights"))
    return {"cover_lines": lines, "cover_highlights": highlights}


def validate_editorial(source_text: str, editorial: dict, caption: str = "", previous: dict | None = None) -> dict:
    """检查正文、黄金钩子、标题标签及封面定稿。"""
    if not isinstance(editorial, dict):
        raise WorkflowStepError("正常稿件必须提供 editorial 定稿对象")
    original_hook = str(editorial.get("db_source_hook") or "").strip()
    validate_source_hook(source_text, original_hook)
    article = validate_article(editorial)
    if _SERIAL_REFERENCE_PATTERN.search(article["article"]):
        raise WorkflowStepError("定稿正文不能包含连载指涉")
    rewrite = editorial.get("source_kind") == "rewrite"
    title, short_title = editorial.get("title") or "", editorial.get("short_title") or ""
    if rewrite:
        original_title = re.sub(r"(?:#[^#\s]+\s*)+$", "", caption).strip()
        if not original_title or original_title == "无文案":
            raise WorkflowStepError("原作品没有可用标题")
        if title and title != original_title:
            raise WorkflowStepError("整理稿须沿用原作品标题")
        if short_title not in original_title or not min(6, len(original_title)) <= len(short_title) <= 16:
            raise WorkflowStepError("短标题须从原标题连续截取 6～16 字，不足 6 字时沿用全题")
        metadata = {"title": original_title, "short_title": short_title}
        editorial = {key: value for key, value in editorial.items()
                     if not key.startswith(("youtube_", "toutiao_"))
                     and key not in {"hashtags", "micro_summary", "cover_lines", "cover_highlights", "storyboard_status"}}
        visual = {}
    else:
        metadata = validate_metadata(title, short_title, editorial.get("hashtags") or [])
        visual = validate_cover(metadata["title"], editorial)
    storyboard = str(editorial.get("storyboard") or "").strip()
    shots = [row for row in storyboard.splitlines() if row.strip()]
    narration = [row for row in article["article"].splitlines() if row.strip()]
    # 旧稿补登记封面时沿用已保存的分屏，不要求重做正文。
    unchanged = previous and previous.get("article") == article["article"] and previous.get("storyboard")
    if unchanged and "subtitle_pages" in previous:
        editorial.setdefault("subtitle_pages", previous["subtitle_pages"])
    if "subtitle_pages" in editorial or (not unchanged and editorial.get("storyboard_status") != "pending"):
        validate_subtitle_pages(narration, editorial.get("subtitle_pages", {}))
    selection = editorial.get('youtube_short_selection')
    if selection is not None:
        if not 1 <= selection['start_line'] <= selection['end_line'] <= len(narration):
            raise WorkflowStepError('YouTube切片行号须位于正文范围内')
        title_lines = selection['title_lines']
        if len(title_lines) not in (1, 2) or ''.join(title_lines) != metadata['title']:
            raise WorkflowStepError('YouTube切片标题须将完整标题拆成一至两行')
        tags = editorial['youtube_hashtags']
        if len(tags) != 10 or len(set(tags)) != 10 or any(not tag or '#' in tag or any(c.isspace() for c in tag) for tag in tags):
            raise WorkflowStepError('YouTube标签须为10个不带井号和空格的不重复词')
        if not editorial['youtube_description'].strip():
            raise WorkflowStepError('YouTube长视频说明不能为空')
    if rewrite and any(not all(field.strip() for field in row.split("|")) for row in shots):
        raise WorkflowStepError("整理稿的画面描述和搜索关键词不能为空")
    if editorial.get("storyboard_status") != "pending" and (len(shots) != len(narration) or any(len(row.split("|")) != 2 for row in shots)):
        raise WorkflowStepError("storyboard 须与正文逐行对应，格式为：画面描述|搜索关键词")
    topic = str(editorial.get("topic") or (metadata["title"] if rewrite else "")).strip()
    if not topic:
        raise WorkflowStepError("定稿 topic 不能为空")
    return {**editorial, **article, **metadata, **visual, "topic": topic, "storyboard": storyboard, "db_source_hook": original_hook}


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


def create_original_drafts(records: list[dict]) -> dict:
    """将宿主原创稿作为独立来源入库，使用原创标识保留创作记录。"""
    validated = []
    for record in records:
        editorial = {**record["editorial"], "source_kind": "original"}
        editorial["db_source_hook"] = editorial["source_hook"]
        content = validate_editorial(editorial["article"], editorial)
        identifier = "original-" + hashlib.sha256(content["article"].encode("utf-8")).hexdigest()[:32]
        validated.append({"aweme_id": identifier, "source_kind": "original", "editorial": content})
    return {**write_editorial_drafts(validated), "aweme_ids": [row["aweme_id"] for row in validated]}
