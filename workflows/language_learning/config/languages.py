"""目标语言、教学语言和词包格式的统一规则。"""

import re
from functools import lru_cache

import json
from tools.generate_tts._constants import TTS_VOICES
from tools.resources import package_resource_path


@lru_cache(maxsize=1)
def language_configurations() -> dict:
    """读取当前已配置的目标语言及其语音。"""
    path = package_resource_path("workflows", "language_learning", "config", "languages.json")
    return json.loads(path.read_text(encoding="utf-8"))


def language_configuration(language: str) -> dict:
    """读取一种已配置目标语言，未配置时明确报告缺项。"""
    configurations = language_configurations()
    if language not in configurations:
        raise ValueError(f"目标语言 {language} 尚未配置，请先在 workflows/language_learning/config/languages.json 配置名称和音色")
    return configurations[language]


def normalize_target_languages(target_languages: list[str]) -> list[str]:
    """校验并去重当前已配置的目标语言代码。"""
    if not target_languages:
        raise ValueError("至少选择一种目标语言")
    result = []
    for language in target_languages:
        if re.fullmatch(r"[a-z]{2,3}", language) is None:
            raise ValueError("目标语言使用小写 ISO 语言代码，例如 zh、ko")
        language_configuration(language)
        if language not in result:
            result.append(language)
    return result


def teaching_language(target_language: str) -> str:
    """中文使用英文教学，其他语言使用中文教学。"""
    return "en" if target_language == "zh" else "zh"


def learning_mode(target_language: str) -> str:
    """中韩沿用已有成片标识，其他语言按教学方向命名。"""
    return {"zh": "en-zh", "ko": "en-ko"}.get(target_language, f"zh-{target_language}")


def target_language_from_mode(mode: str) -> str:
    """从成片标识取得目标语言。"""
    return mode.rsplit("-", 1)[-1]


def language_name(language: str, display_language: str = "zh") -> str:
    """读取配置中的目标语言名称。"""
    configuration = language_configuration(language)
    return configuration["english_name" if display_language == "en" else "name"]


def language_voice(language: str) -> str:
    """读取目标语言音色，英文仅作为中文的教学配音。"""
    if language == "en":
        return "en-US-AriaNeural"
    return language_configuration(language)["voice"]


def normalize_pack_words(words: dict) -> dict:
    """读取新词表格式或已有中韩库存词表。"""
    if "languages" in words:
        return words
    languages = {}
    for language, mode in (("zh", "en-zh"), ("ko", "en-ko")):
        if mode in words:
            languages[language] = [{"english": row["english"], "chinese": row["chinese"],
                "target": row["chinese"] if language == "zh" else row["korean"],
                "pronunciation": row["romanization"]} for row in words[mode]]
    return {"_topic_english": words["_topic_english"], "languages": languages}
