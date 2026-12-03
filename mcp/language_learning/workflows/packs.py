"""预制词包的词表校验、主体切图与验收入库。"""

import uuid
from pathlib import Path
from typing import Annotated

from pydantic import Field

from media_factory_mcp.language_learning.infrastructure.packs import (
    commit_language_learning_pack, list_language_learning_pack_topics,
)
from media_factory_mcp.language_learning.schemas import (
    BilingualVocabulary, PackCommitResult, PackId, PackPreparationResult, PackReleaseResult,
    PackSubjectSheetResult, PackWordsResult, PublishDate, SubjectSheetPath, SubjectSheetReview,
    Topic, VisualLayout,
)
from media_factory_mcp.language_learning.services.prompt_service import (
    build_subject_sheet_prompt, build_vocabulary_prompt, parse_vocabulary_response,
    build_visual_validation_prompt, build_sheet_validation_prompt,
)
from media_factory_mcp.language_learning.services.subject_cutouts import (
    approved_subject_cutout_paths, require_transparent_subject_sheet,
    review_subject_sheet, validate_subject_sheet,
)
from media_factory_mcp.language_learning.services.vocabulary import list_recent_words
from tools.r2_files import upload_file
from workflows.language_learning.errors.exceptions import LanguageLearningError
from workflows.language_learning.parameters import MINIMUM_NEW_WORDS, WORD_HISTORY_DAYS, pack_cutout_cache_dir
from workflows.language_learning.tools.packs import normalize_english_word

from .tasks import _map_error


def _require_new_pack_topic(topic: str) -> str:
    """在生成词表前查询已入库主题。"""
    clean_topic = topic.strip()
    if clean_topic.casefold() in {item.strip().casefold() for item in list_language_learning_pack_topics()}:
        raise LanguageLearningError(f"预制图包主题 {clean_topic} 已存在，请更换新主题")
    return clean_topic


def language_learning_prepare_pack(topic: Topic) -> PackPreparationResult:
    """创建可复用词包的制作标识，检查主题是否已入库，并返回中英、韩英词表生成提示词和近期词库。宿主生成词表后调用validate_pack_words。"""
    try:
        topic = _require_new_pack_topic(topic)
        return PackPreparationResult(
            pack_id=f"language-pack-{uuid.uuid4().hex}", topic=topic, learning_modes=["en-zh", "en-ko"],
            vocabulary_prompt=build_vocabulary_prompt(topic, ["en-zh", "en-ko"], list_recent_words()),
            next_tool="language_learning_validate_pack_words",
        )
    except Exception as exc:
        raise _map_error(exc) from exc


def language_learning_validate_pack_words(
    pack_id: PackId, topic: Topic,
    response_text: Annotated[str, Field(min_length=1, description="按prepare_pack提示词生成的完整纯文本双语词表，包含英文主题和十行词汇")],
) -> PackWordsResult:
    """提交宿主生成的双语词表，校验十个概念、语言字段、主题一致性和近期新词比例。返回结构化词表、透明主体图生成提示词和十个主体框的定位提示词。"""
    try:
        topic = _require_new_pack_topic(topic)
        words = parse_vocabulary_response(response_text, ["en-zh", "en-ko"])
        if words["_topic_english"].casefold() != topic.casefold():
            raise LanguageLearningError("词包英文主题必须与 topic 完全一致")
        recent = {normalize_english_word(word) for word in list_recent_words()}
        english = [item["english"].strip() for item in words["en-zh"]]
        if len([word for word in english if normalize_english_word(word) not in recent]) < MINIMUM_NEW_WORDS:
            raise LanguageLearningError(f"词包至少需要 {MINIMUM_NEW_WORDS} 个最近 {WORD_HISTORY_DAYS} 天未使用的新词")
        return PackWordsResult(
            pack_id=pack_id, topic=topic, words=words, word_count=len(english),
            subject_sheet_prompt=build_subject_sheet_prompt(topic, words["en-zh"])["subject_sheet_prompt"],
            visual_validation_prompt=build_visual_validation_prompt(),
            next_tool="language_learning_validate_pack_subject_sheet",
        )
    except Exception as exc:
        raise _map_error(exc) from exc


def language_learning_validate_pack_subject_sheet(
    pack_id: PackId, subject_sheet_path: SubjectSheetPath,
    visual_layout: Annotated[VisualLayout, Field(description="宿主按定位提示词确定的十个主体框及定位说明")],
) -> PackSubjectSheetResult:
    """按宿主提供的十个主体框校验透明PNG并裁切。返回各主体检查结果、切图路径和整体验收图，以及宿主验收提示词；查看验收图后调用commit_pack提交结论。"""
    try:
        result = validate_subject_sheet(subject_sheet_path, visual_layout.model_dump(mode="json"), pack_cutout_cache_dir(pack_id))
        return PackSubjectSheetResult(
            **result, review_prompt=build_sheet_validation_prompt(),
            next_tool="language_learning_commit_pack" if result["valid"] else "language_learning_validate_pack_subject_sheet",
        )
    except Exception as exc:
        raise _map_error(exc) from exc


def language_learning_commit_pack(
    pack_id: PackId, topic: Topic,
    words: Annotated[BilingualVocabulary, Field(description="validate_pack_words返回的完整words对象")],
    subject_sheet_path: SubjectSheetPath,
    review: Annotated[SubjectSheetReview, Field(description="宿主查看validate_pack_subject_sheet返回的实际切图验收图后给出的结论")],
) -> PackCommitResult:
    """提交宿主对实际切图的验收结论。合格时上传十张透明主体图并将双语词包入库；需要修正时返回问题和修正动作。返回入库状态、验收结果及保存后的词包。"""
    try:
        path = Path(subject_sheet_path).resolve()
        if not path.is_file() or path.suffix.lower() != ".png":
            raise LanguageLearningError(f"subject_sheet_path 必须是存在的透明 PNG：{path}")
        require_transparent_subject_sheet(path)
        inspection = review_subject_sheet(path, pack_cutout_cache_dir(pack_id), review.model_dump(mode="json"))
        if not inspection["approved"]:
            return PackCommitResult(status="needs_revision", review=inspection, pack=None,
                                    next_tool="language_learning_validate_pack_subject_sheet")
        paths = approved_subject_cutout_paths(path, pack_cutout_cache_dir(pack_id))
        urls = [upload_file(cutout, f"language-learning-packs/{pack_id}/subjects/{index:02d}.png",
                            content_type="image/png")["url"] for index, cutout in enumerate(paths, 1)]
        pack = commit_language_learning_pack({"pack_id": pack_id, "topic": topic,
                                             "words": words.model_dump(mode="json", by_alias=True), "image_urls": urls})
        return PackCommitResult(status="committed", review=inspection, pack=pack,
                                next_tool="language_learning_get_context")
    except Exception as exc:
        raise _map_error(exc) from exc


def language_learning_release_pack(publish_date: PublishDate) -> PackReleaseResult:
    """生产失败或中断后归还该计划日期预留的词包。返回实际归还的词包标识，供后续重新启动生产。"""
    from workflows.language_learning.tools.packs import language_learning_release_pack as release_pack
    return PackReleaseResult(**release_pack(publish_date))
