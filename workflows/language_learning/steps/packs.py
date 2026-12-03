"""语言生产计划、词包领取与入库词表整理。"""

from __future__ import annotations
import json, re, unicodedata
from tools.database.production_records import list_production_outputs
from workflows.language_learning.infrastructure.packs import claim_language_learning_pack
from workflows.language_learning.config import (
    video_content_kind,
    WORKFLOW_ID,
    normalize_publish_date,
    production_dirs,
    production_run_id,
)
from workflows.language_learning.config.voices import get_edge_tts_voices
from workflows.language_learning.config import (
    normalize_target_languages, learning_mode, teaching_language, language_name, language_voice,
)
from workflows.language_learning.errors.exceptions import VocabularyHistoryError
from tools.publish_media.local_assets import current_language_outputs
from workflows.language_learning.errors.mapping import _map_error
from workflows.language_learning.schemas import VIDEO_FORMATS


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


def language_learning_get_production_plan(publish_date: str, *, target_languages: list[str], production_outputs: list[dict] | None = None) -> dict:
    """返回指定日期和语言的成片生产计划。"""
    try:
        selected = normalize_target_languages(target_languages)
        modes = [learning_mode(language) for language in selected]
        normalized_date = normalize_publish_date(publish_date)
        records = production_outputs if production_outputs is not None else list_production_outputs(
            publish_date=normalized_date, business_line=WORKFLOW_ID,
        )
        outputs = current_language_outputs(records)
        github_outputs = [row for row in outputs if row.get("source") == "github_workflow" and row.get("r2_url")]
        existing_run_id = str(github_outputs[0].get("run_id") or "") if github_outputs else ""
        expected = [
            {"learning_mode": mode, "video_format": video_format, "content_part": 1}
            for mode in modes
            for video_format in VIDEO_FORMATS
        ]
        existing_kinds = {row["content_kind"] for row in outputs if int(row["content_part"]) == 1}
        pending_outputs = [item for item in expected if video_content_kind(item["learning_mode"], item["video_format"]) not in existing_kinds]
        should_generate = bool(pending_outputs)
        return {
            "publish_date": normalized_date,
            "target_languages": selected,
            "teaching_languages": {language: teaching_language(language) for language in selected},
            "should_generate": should_generate,
            "pending_outputs": pending_outputs,
            "completed_outputs": [row for row in outputs if row.get("r2_url")],
            "desired_output_count": len(expected),
            "existing_run_id": existing_run_id,
            "skip_reason": "" if should_generate else f"该计划发布日期已有 {len(outputs)} 条成片记录",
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
