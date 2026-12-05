"""Fish Audio TTS HTTP 调用。

与 edge-tts 完全独立的第二个 TTS 服务实现：
- API Key 从环境变量 FISH_AUDIO_API_KEY 读取；
- 音色传 Voice Library 的 reference_id（如 bc9e47fd83a04010ad6617ed54b92ee3）；
- 语速走请求体 prosody.speed（0.5-2.0），与 edge 的 "+20%" 写法通过 rate_to_speed 互转；
- 响应为二进制音频流（默认 mp3），无 JSON 外壳。
"""

from __future__ import annotations

import os
from pathlib import Path

import msgpack
import requests

from ._errors import EmptyTextError, FishAudioCredentialError, InvalidParameterError, SynthesisError

from .common import RequestThrottle, TTS_DEFAULT_RATE, parse_rate, parse_script, synthesize_pipeline

# Fish Audio TTS：与 edge-tts 完全独立的第二个 TTS 服务。
# API Key 从环境变量 FISH_AUDIO_API_KEY 读取；音色用 Voice Library 的 reference_id。
FISH_AUDIO_API_BASE = "https://api.fish.audio"
FISH_AUDIO_TTS_PATH = "/v1/tts"
FISH_AUDIO_MODEL = "s2.1-pro-free"  # 可用环境变量 FISH_AUDIO_MODEL 覆盖；付费 key 可改 "s2.1-pro"
FISH_AUDIO_FORMAT = "mp3"
FISH_AUDIO_MP3_BITRATE = 192
FISH_AUDIO_CHUNK_LENGTH = 200  # 100-300，默认 200
FISH_AUDIO_LATENCY = "normal"  # normal 比 balanced 稳定，适合批量旁白
FISH_AUDIO_NORMALIZE = True  # 展开数字/日期为自然朗读
# Fish Audio 语速走 prosody.speed（0.5-2.0），与 edge 的 "+20%" 写法互转见 rate_to_speed
FISH_AUDIO_CONCURRENCY = 2
FISH_AUDIO_MIN_REQUEST_INTERVAL_SECONDS = 0.8
FISH_AUDIO_CONNECT_TIMEOUT_SECONDS = 15
FISH_AUDIO_READ_TIMEOUT_SECONDS = 120

__all__ = ["generate_tts_fish"]

FISH_VOICE_PREFIX = "fish:"

_throttle_request = RequestThrottle(FISH_AUDIO_MIN_REQUEST_INTERVAL_SECONDS)


def resolve_api_key() -> str:
    api_key = (os.getenv("FISH_AUDIO_API_KEY") or "").strip()
    if not api_key:
        raise FishAudioCredentialError(
            "环境变量 FISH_AUDIO_API_KEY 未配置，无法调用 Fish Audio TTS",
            {"env_var": "FISH_AUDIO_API_KEY"},
        )
    return api_key


def resolve_reference_id(voice: str) -> str:
    """接受裸 reference_id 或 "fish:<reference_id>" 前缀写法。"""
    text = (voice or "").strip()
    if text.lower().startswith(FISH_VOICE_PREFIX):
        text = text[len(FISH_VOICE_PREFIX):].strip()
    if not text:
        raise InvalidParameterError("voice", "Fish Audio 音色不能为空（需传 reference_id 或 fish:<reference_id>）")
    return text


def rate_to_speed(rate: str) -> float:
    """edge 倍速写法转 Fish Audio prosody.speed："+20%" -> 1.2，并夹紧到 0.5-2.0。"""
    text = parse_rate(rate)
    sign = 1 if text[0] == "+" else -1
    speed = 1.0 + sign * int(text[1:-1]) / 100.0
    return round(min(max(speed, 0.5), 2.0), 4)


def synthesize_fish(text: str, output_path: Path, reference_id: str, *, speed: float = 1.0) -> None:
    """单句走 Fish Audio TTS，写出临时 MP3；只给 generate_tts_fish 内部使用。"""
    text = text.strip()
    if not text:
        raise EmptyTextError("待合成文本为空")
    api_key = resolve_api_key()
    model = (os.getenv("FISH_AUDIO_MODEL") or FISH_AUDIO_MODEL).strip()
    payload: dict = {
        "text": text,
        "reference_id": reference_id,
        "format": FISH_AUDIO_FORMAT,
        "mp3_bitrate": FISH_AUDIO_MP3_BITRATE,
        "chunk_length": FISH_AUDIO_CHUNK_LENGTH,
        "latency": FISH_AUDIO_LATENCY,
        "normalize": FISH_AUDIO_NORMALIZE,
    }
    if abs(speed - 1.0) > 1e-6:
        payload["prosody"] = {"speed": speed, "volume": 0}
    body = msgpack.packb(payload, use_bin_type=True)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/msgpack",
        "model": model,
        "User-Agent": "media-factory/1.0",
    }
    url = FISH_AUDIO_API_BASE + FISH_AUDIO_TTS_PATH
    temporary_output = output_path.with_name(f".{output_path.name}.part")
    audio_bytes = 0
    try:
        _throttle_request()
        temporary_output.unlink(missing_ok=True)
        with requests.post(url, data=body, headers=headers, stream=True, timeout=(FISH_AUDIO_CONNECT_TIMEOUT_SECONDS, FISH_AUDIO_READ_TIMEOUT_SECONDS)) as response:
            if response.status_code != 200:
                detail = response.text[:300]
                raise RuntimeError(f'HTTP {response.status_code}: {detail}')
            with temporary_output.open('wb') as target:
                for chunk in response.iter_content(chunk_size=64 * 1024):
                    if chunk:
                        target.write(chunk)
                        audio_bytes += len(chunk)
        if audio_bytes <= 0:
            raise RuntimeError('Fish Audio 未返回任何音频数据')
        temporary_output.replace(output_path)
        return
    except Exception as exc:
        temporary_output.unlink(missing_ok=True)
        raise SynthesisError(f"Fish Audio 合成失败：{type(exc).__name__}: {exc}",
                             {"exception_type": type(exc).__name__}) from exc


def _fish_speak(line: dict, raw_path: Path) -> None:
    synthesize_fish(
        line["text"],
        raw_path,
        resolve_reference_id(line["voice"]),
        speed=line["speed"],
    )


def generate_tts_fish(
    script: list[dict],
    output_path: str | Path,
    *,
    rate: str = TTS_DEFAULT_RATE,
) -> dict:
    """按数组顺序合成配音（Fish Audio）。单句传长度为 1 的 [{text, voice}]；output_path 使用 .mp3 扩展名。

    voice 为 Fish Audio reference_id；rate 沿用 edge 倍速写法（"+20%" 等），转 prosody.speed。
    """
    resolve_api_key()  # 提前失败，避免跑到一半才报缺凭据
    lines = parse_script(script, rate)
    for line in lines:
        line["speed"] = rate_to_speed(line.pop("rate"))
    return synthesize_pipeline(
        lines,
        _fish_speak,
        Path(output_path),
        concurrency=FISH_AUDIO_CONCURRENCY,
        provider="fish_audio",
    )
