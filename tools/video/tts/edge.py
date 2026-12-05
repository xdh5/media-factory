"""使用 Edge TTS 合成 MP3 配音和时间轴，音色使用完整 ID。"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import edge_tts
import edge_tts.communicate as _edge_communicate

from ._errors import (
    EmptyTextError,
    InvalidParameterError,
    SynthesisError,
)
from .common import RequestThrottle, TTS_DEFAULT_RATE, parse_script, synthesize_pipeline

# 使用现有 Edge TTS 合成端点，语音列表由上游 SDK 获取。
TTS_EDGE_WSS_URL = (
    "wss://api.msedgeservices.com/tts/cognitiveservices/websocket/v1"
    "?Ocp-Apim-Subscription-Key=6A5AA1D4EAFF4E9FB37E23D68491D6F4"
)

# Edge TTS 网络参数。降低并发可减少批量台词触发服务端限流或空音频。
TTS_CONCURRENCY = 3
TTS_CONNECT_TIMEOUT_SECONDS = 15
TTS_RECEIVE_TIMEOUT_SECONDS = 60
# 全局请求节流：相邻两次合成请求的起始最小间隔（秒），防止批量台词触发限流。
# 注意：NoAudioReceived 更常见的原因是台词里出现纯标点行（如 lone "，"），
# 排查时先核对调用方传入的台词列表。
TTS_MIN_REQUEST_INTERVAL_SECONDS = 1.5



__all__ = ["generate_tts_edge"]

# 统一使用配置中的 Edge TTS 合成端点。
_edge_communicate.WSS_URL = TTS_EDGE_WSS_URL


def _resolve_voice(voice: str) -> str:
    if re.fullmatch(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})+-[A-Za-z0-9]+Neural", voice):
        return voice
    raise InvalidParameterError("voice", "voice 必须使用完整 Edge TTS 音色 ID，例如 zh-CN-YunxiNeural")


_throttle_request = RequestThrottle(TTS_MIN_REQUEST_INTERVAL_SECONDS)


async def _speak(text: str, output_path: Path, voice: str, rate: str) -> None:
    """单句走 Edge TTS，写出临时 MP3；只给 generate_tts_edge 内部用。"""
    text = text.strip()
    if not text:
        raise EmptyTextError("待合成文本为空")
    voice_name = _resolve_voice(voice)
    temporary_output = output_path.with_name(f".{output_path.name}.part")
    audio_bytes = 0
    try:
        _throttle_request()
        temporary_output.unlink(missing_ok=True)
        communicate = edge_tts.Communicate(text, voice_name, rate=rate, boundary='WordBoundary', connect_timeout=TTS_CONNECT_TIMEOUT_SECONDS, receive_timeout=TTS_RECEIVE_TIMEOUT_SECONDS)
        with temporary_output.open('wb') as target:
            async for chunk in communicate.stream():
                if chunk['type'] == 'audio':
                    target.write(chunk['data'])
                    audio_bytes += len(chunk['data'])
        if audio_bytes <= 0:
            raise RuntimeError('Edge TTS 未返回任何音频数据')
        temporary_output.replace(output_path)
        return
    except Exception as exc:
        temporary_output.unlink(missing_ok=True)
        raise SynthesisError(f"Edge TTS 合成失败：{type(exc).__name__}: {exc}",
                             {"exception_type": type(exc).__name__}) from exc


def _edge_speak(line: dict, raw_path: Path) -> None:
    asyncio.run(_speak(line["text"], raw_path, line["voice"], line["rate"]))


def generate_tts_edge(
    script: list[dict],
    output_path: str | Path,
    *,
    rate: str = TTS_DEFAULT_RATE,
) -> dict:
    """按数组顺序合成配音（Edge TTS）。单句传长度为 1 的 [{text, voice}]；output_path 使用 .mp3 扩展名，不传 rate 为原速。"""
    lines = parse_script(script, rate)
    return synthesize_pipeline(
        lines,
        _edge_speak,
        Path(output_path),
        concurrency=TTS_CONCURRENCY,
        provider="edge",
    )
