"""校验宿主生成的词表并保存待入库词包。"""

import uuid
from typing import Annotated

from pydantic import Field

from media_factory_mcp.language_learning.services.packs import list_language_learning_pack_topics
from media_factory_mcp.language_learning.services.validated_vocabulary import save_validated_vocabulary
from media_factory_mcp.language_learning.tools.schemas import PackWordsResult, TargetLanguages, Topic
from media_factory_mcp.language_learning.services.prompt_service import (
    build_subject_sheet_prompt,
    build_visual_validation_prompt,
    parse_vocabulary_response,
)
from media_factory_mcp.language_learning.services.vocabulary import list_recent_words
from mcp.types import ToolAnnotations
from workflows.language_learning.errors.exceptions import LanguageLearningError
from workflows.language_learning.errors.mapping import _map_error
from workflows.language_learning.infrastructure.languages import normalize_target_languages
from workflows.language_learning.infrastructure.vocabulary import DEFAULT_WORD_HISTORY_DAYS
from media_factory_mcp.language_learning.services.vocabulary import MINIMUM_NEW_PACK_WORDS
from workflows.language_learning.steps.packs import normalize_english_word
from ..server import mcp


def _require_new_pack_topic(topic: str, target_languages: list[str]) -> str:
    clean_topic = topic.strip()
    existing = list_language_learning_pack_topics(target_languages)
    if clean_topic.casefold() in {item.strip().casefold() for item in existing}:
        raise LanguageLearningError(f"预制图包主题 {clean_topic} 已存在，请更换新主题")
    return clean_topic


@mcp.tool(annotations=ToolAnnotations(openWorldHint=True))
def language_learning_validate_pack_words(
    topic: Topic,
    target_languages: TargetLanguages,
    response_text: Annotated[
        str,
        Field(
            min_length=1,
            description="按词表提示词生成的完整 JSON：_topic_english、languages；各语言含十个 english、chinese、target、pronunciation 词条",
        ),
    ],
) -> PackWordsResult:
    """提交宿主生成的所选语言 JSON 词表，校验目标语言覆盖、字段、主题和新词比例。通过后返回 pack_id、结构化词表、主体图生成提示词和定位提示词。"""
    try:
        selected_languages = normalize_target_languages(target_languages)
        clean_topic = _require_new_pack_topic(topic, selected_languages)
        words = parse_vocabulary_response(response_text, selected_languages)
        if words["_topic_english"].casefold() != clean_topic.casefold():
            raise LanguageLearningError("词包英文主题必须与 topic 完全一致")
        recent = {normalize_english_word(word) for word in list_recent_words()}
        english = [item["english"].strip() for item in words["languages"][selected_languages[0]]]
        new_words = [word for word in english if normalize_english_word(word) not in recent]
        if len(new_words) < MINIMUM_NEW_PACK_WORDS:
            raise LanguageLearningError(f"词包至少需要 {MINIMUM_NEW_PACK_WORDS} 个最近 {DEFAULT_WORD_HISTORY_DAYS} 天未使用的新词")
        result = PackWordsResult(
            pack_id=f"language-pack-{uuid.uuid4().hex}",
            topic=clean_topic,
            words=words,
            word_count=len(english),
            subject_sheet_prompt=build_subject_sheet_prompt(
                clean_topic, words["languages"][selected_languages[0]],
            )["subject_sheet_prompt"],
            visual_validation_prompt=build_visual_validation_prompt(),
            next_tool="language_learning_crop_pack_subjects",
        )
        save_validated_vocabulary(result.pack_id, result.topic, result.words.model_dump(mode="json", by_alias=True))
        return result
    except Exception as exc:
        raise _map_error(exc) from exc
