"""语言生产计划、词包领取与入库词表整理。"""

from __future__ import annotations
import json, re, unicodedata
from media_factory_mcp.infrastructure.database.production_records import list_production_outputs
from workflows.language_learning.infrastructure.packs import claim_language_learning_pack
from workflows.language_learning.steps.files import video_content_kind, production_dirs
from workflows.language_learning.steps.files import WORKFLOW_ID
from media_factory_mcp.infrastructure.production_dates import normalize_publish_date, production_run_id
from workflows.language_learning.infrastructure.voices import get_edge_tts_voices
from workflows.language_learning.infrastructure.languages import normalize_target_languages, learning_mode, teaching_language, language_name, language_voice
from workflows.language_learning.errors.exceptions import VocabularyHistoryError
from media_factory_mcp.infrastructure.publish_media.local_assets import current_language_outputs
from workflows.language_learning.errors.mapping import _map_error
from workflows.language_learning.schemas import ProductionCheck
from workflows.language_learning.parameters import LANGUAGES, VIDEO_FORMATS


def normalize_english_word(value: str) -> str:
    """归一化英语单词：NFKC + 大小写折叠 + 弯引号替换 + 空白折叠，与词库入库口径一致。"""
    normalized = unicodedata.normalize("NFKC", str(value or "")).casefold().replace("’", "'")
    return re.sub(r"\s+", " ", normalized).strip()


def _word_entries(words_by_mode: dict) -> list[dict]:
    entries: dict[str, dict] = {}
    for mode, words in words_by_mode.items():
        for item in words:
            english = str(item.get("english") or "").strip()
            normalized = normalize_english_word(english)
            if not normalized:
                raise VocabularyHistoryError(f"{mode} 词表存在空的英语单词")
            entry = entries.setdefault(
                normalized,
                {"english": english, "normalized_english": normalized, "modes": {}},
            )
            entry["modes"][mode] = dict(item)
    if not entries:
        raise VocabularyHistoryError("单词历史不能为空")
    return list(entries.values())


def build_database_word_entries(words_by_mode: dict) -> list[dict]:
    """生成随成片交付清单传递、待产出成功后入库的单词数据。"""
    return [
        {
            "english": entry["english"],
            "normalized_english": entry["normalized_english"],
            "word_json": json.dumps(entry, ensure_ascii=False, separators=(",", ":")),
        }
        for entry in _word_entries(words_by_mode)
    ]


def language_learning_get_production_config(topic: str, target_languages: list[str]) -> dict:
    """按目标语言生成卡片、教学配音与交付参数。"""
    selected = normalize_target_languages(target_languages)
    config = {"voices": {}, "learning_modes": [], "publish_config": {}}
    available_voices = get_edge_tts_voices()
    preferred_teaching_voices = {"en": "en-US-GuyNeural", "zh": "zh-CN-YunxiNeural"}
    for language in selected:
        teaching = teaching_language(language)
        male_voices = [voice for voice in available_voices if voice["language"] == teaching and voice["gender"] == "male"]
        if not male_voices:
            raise ValueError(f"教学语言 {teaching} 尚无配置的男声音色")
        teaching_voice = next((voice for voice in male_voices if voice["voice_id"] == preferred_teaching_voices.get(teaching)), None)
        if teaching_voice is None:
            preferred_locale = {"en": "en-US", "zh": "zh-CN"}.get(teaching)
            teaching_voice = next((voice for voice in male_voices if voice["locale"] == preferred_locale), male_voices[0])
        target_voice = language_voice(language)
        if not any(voice["voice_id"] == target_voice and voice["gender"] == "female" for voice in available_voices):
            raise ValueError(f"目标语言 {language} 配置的女声音色 {target_voice} 不在 Edge TTS 当前语音表中")
        config["voices"][language] = {
            "teaching": teaching_voice["voice_id"],
            "target": target_voice,
            "question": LANGUAGES[language]["question_voice"],
            "question_text": LANGUAGES[language]["question_text"],
        }
    config["learning_modes"] = [learning_mode(language) for language in selected]
    config["publish_config"] = {}
    for language in selected:
        name = language_name(language)
        config["publish_config"][learning_mode(language)] = {
            "tags": ["#learnchinese", "#chinesevocabulary", "#mandarinchinese", "#dailychinese"] if language == "zh"
                else [f"#学{name}", f"#{name}单词", f"#{name}入门", f"#每日{name}"],
            "short_title": f"中文{topic}怎么说" if language == "zh" else f"{name}单词怎么说",
        }
    return config


def language_learning_check_production_output(publish_date: str, *, target_languages: list[str]) -> ProductionCheck:
    """检查指定日期和目标语言是否已有成片。"""
    try:
        selected = normalize_target_languages(target_languages)
        modes = [learning_mode(language) for language in selected]
        normalized_date = normalize_publish_date(publish_date)
        records = list_production_outputs(
            publish_date=normalized_date, business_line=WORKFLOW_ID,
        )
        outputs = current_language_outputs(records)
        expected_kinds = {
            video_content_kind(mode, video_format)
            for mode in modes
            for video_format in VIDEO_FORMATS
        }
        existing_kinds = {
            row["content_kind"]
            for row in outputs
            if row.get("r2_url") and row["content_kind"] in expected_kinds
        }
        return {
            "publish_date": normalized_date,
            "target_languages": selected,
            "has_output": bool(existing_kinds),
        }
    except Exception as exc:
        raise _map_error(exc) from exc


def language_learning_claim_pack(publish_date: str, target_languages: list[str]) -> dict:
    """为 GitHub 生产领取一个包含十张已验收透明主体图的词包。"""
    try:
        run_id = production_run_id(publish_date)
        pack = claim_language_learning_pack(run_id=run_id, publish_date=publish_date, target_languages=target_languages)
        cache_root, output_root = production_dirs(run_id)
        cache_root.mkdir(parents=True, exist_ok=True); output_root.mkdir(parents=True, exist_ok=True)
        return {"run_id": run_id, "publish_date": publish_date, "cache_dir": str(cache_root), "output_dir": str(output_root), "pack": pack}
    except Exception as exc:
        raise _map_error(exc) from exc
