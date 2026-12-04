"""读取图片提示词并校验词表。"""

from __future__ import annotations

from media_factory_mcp.infrastructure.resources import package_resource_path

import re

from workflows.language_learning.infrastructure.languages import normalize_target_languages
from media_factory_mcp.language_learning.tools.schemas import MultilingualVocabulary
import json
from workflows.language_learning.errors.exceptions import InvalidVocabularyError
from media_factory_mcp.language_learning.services.vocabulary import PACK_WORD_COUNT

_PROMPTS_DIR = package_resource_path("media_factory_mcp", "language_learning", "prompts")


def _read_prompt(name: str) -> str:
    path = _PROMPTS_DIR / name
    if not path.is_file():
        raise InvalidVocabularyError(f"Prompt 模板不存在：{path}")
    return path.read_text(encoding="utf-8").strip()


def _validation_prompt(template: str) -> dict:
    return {
        "system_prompt": "只返回符合指定字段的 JSON 对象。",
        "user_prompt": _read_prompt(template),
    }


def build_visual_validation_prompt() -> dict:
    """定位主体边界框。"""
    return _validation_prompt("subject-location.md")


def build_sheet_validation_prompt() -> dict:
    """验收实际透明切图。"""
    return _validation_prompt("cutout-review.md")


def _normalize_korean_romanization(korean: str, romanization: str, row_index: int) -> str:
    """统一连字符并强制韩语罗马音与韩文音节逐一对应。"""
    normalized = re.sub(r"[‐‑‒–—−]", "-", str(romanization or "").strip())
    syllable_count = sum("가" <= character <= "힣" for character in str(korean or ""))
    # 模型常把词界写为空格、音节界写为连字符；两者都表示音节边界，可确定性归一。
    parts = [part.strip() for part in re.split(r"[-\s]+", normalized) if part.strip()]
    if syllable_count and (len(parts) != syllable_count or any(not part for part in parts)):
        raise InvalidVocabularyError(
            f"第 {row_index} 行韩语罗马音必须按 {syllable_count} 个韩文音节用半角连字符分隔："
            f"{korean}｜{romanization}"
        )
    return "-".join(parts)


def build_subject_sheet_prompt(topic: str, words: list[dict]) -> dict:
    clean_topic = str(topic or "").strip()
    if re.fullmatch(r"[A-Za-z]+", clean_topic) is None:
        raise InvalidVocabularyError("语言学习主题必须是一个不含空格的英文单词")
    if len(words) != PACK_WORD_COUNT:
        raise InvalidVocabularyError(f"主体图需要 {PACK_WORD_COUNT} 个单词，现在只有 {len(words)} 个")
    word_list = "\n".join(
        f"{index}. {str(word.get('english') or '').strip()}"
        for index, word in enumerate(words, 1)
    )
    if any(not line.split(". ", 1)[-1] for line in word_list.splitlines()):
        raise InvalidVocabularyError("每个单词都必须有 english 字段")
    prompt = _read_prompt("subject-sheet.md").format(topic=clean_topic, word_list=word_list)
    return {"topic": clean_topic, "subject_sheet_prompt": prompt}


def parse_vocabulary_response(content: str, target_languages: list[str]) -> dict:
    """校验 JSON 词表结构、语言覆盖、概念顺序与发音格式。"""
    selected = normalize_target_languages(target_languages)
    vocabulary = MultilingualVocabulary.model_validate(json.loads(content))
    if set(vocabulary.languages) != set(selected):
        raise InvalidVocabularyError("词表语言必须与 target_languages 完全一致")
    reference = None
    for language in selected:
        rows = vocabulary.languages[language]
        concepts = [row.english.strip().casefold() for row in rows]
        if len(set(concepts)) != PACK_WORD_COUNT:
            raise InvalidVocabularyError("每种语言必须包含十个互不重复的英语概念")
        meanings = [(row.english.strip().casefold(), row.chinese.strip()) for row in rows]
        if reference is None:
            reference = meanings
        elif meanings != reference:
            raise InvalidVocabularyError("各语言词表的英语概念和中文释义必须按相同顺序排列")
        for index, row in enumerate(rows, 1):
            if language == "ko":
                row.pronunciation = _normalize_korean_romanization(row.target, row.pronunciation, index)
            if language == "zh" and row.target.strip() != row.chinese.strip():
                raise InvalidVocabularyError("中文目标词必须与中文释义一致")
    return vocabulary.model_dump(mode="json", by_alias=True)
