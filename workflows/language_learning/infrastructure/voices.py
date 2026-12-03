"""读取和更新语言学习支持语言的 Edge TTS 音色目录。"""

import asyncio
import json
from pathlib import Path

import edge_tts

from .languages import language_configurations, teaching_language

VOICE_TABLE_PATH = Path(__file__).parent / "static" / "edge_voices.json"


def _supported_languages() -> set[str]:
    targets = set(language_configurations())
    return targets | {teaching_language(language) for language in targets}


def _normalize_voices(voices: list[dict]) -> list[dict]:
    return sorted(({
        "voice_id": item["ShortName"],
        "name": item["FriendlyName"],
        "language": item["Locale"].split("-")[0].lower(),
        "locale": item["Locale"],
        "gender": item["Gender"].lower(),
    } for item in voices), key=lambda item: (item["language"], item["gender"], item["name"]))


def get_edge_tts_voices() -> list[dict]:
    """读取本地语音目录，不访问 Edge TTS 网络服务。"""
    voices = json.loads(VOICE_TABLE_PATH.read_text(encoding="utf-8"))
    return [voice for voice in voices if voice["language"] in _supported_languages()]


async def refresh_edge_tts_voices() -> int:
    """从 Edge TTS 更新当前目标语言和教学语言的本地音色目录。"""
    languages = _supported_languages()
    voices = [voice for voice in _normalize_voices(await edge_tts.list_voices()) if voice["language"] in languages]
    VOICE_TABLE_PATH.write_text(json.dumps(voices, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(voices)


if __name__ == "__main__":
    count = asyncio.run(refresh_edge_tts_voices())
    print(f"已更新 Edge TTS 本地语音目录：{count} 种")
