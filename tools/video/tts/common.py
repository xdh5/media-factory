"""Edge、Fish Audio 和 Azure 共用的分段合成、音频拼接与时间轴计算。"""

from __future__ import annotations

import shutil
import re
import json
import subprocess
import tempfile
import threading
import time
import wave
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable

from ._errors import (
    AudioProcessingError,
    FFmpegNotFoundError,
    InvalidOutputPathError,
    InvalidParameterError,
    SynthesisError,
)

__all__ = [
    "Speaker",
    "RequestThrottle",
    "parse_script",
    "parse_rate",
    "run_ffmpeg",
    "synthesize_pipeline",
]

# speak(line, raw_path)：单句合成，line 为解析后的台词 dict（text/voice/语速字段由各服务自定），
# raw_path 为语音服务原始音频的输出路径（MP3 或 WAV）。
Speaker = Callable[[dict, Path], None]


class RequestThrottle:
    """同一语音服务的并发请求共用起始时间间隔。"""

    def __init__(self, interval: float):
        self.interval = interval
        self.lock = threading.Lock()
        self.last_request = 0.0

    def __call__(self) -> None:
        with self.lock:
            wait = self.interval - (time.monotonic() - self.last_request)
            if wait > 0:
                time.sleep(wait)
            self.last_request = time.monotonic()


TTS_DEFAULT_RATE = "+0%"


def parse_rate(value: object) -> str:
    """校验统一语速格式，例如 +0%、+20%、-10%。"""
    rate = TTS_DEFAULT_RATE if value is None else str(value).strip()
    if not re.fullmatch(r"[+-]\d+%", rate):
        raise InvalidParameterError("rate", "rate 必须是 +0%、+20%、-10% 等百分比格式")
    return rate


def parse_script(script: object, default_rate: str, *, extra_fields: tuple[str, ...] = ()) -> list[dict]:
    """校验台词数组、正文、音色和字段，补齐每句语速。"""
    if not isinstance(script, list) or not script:
        raise InvalidParameterError("script", "script 必须是非空数组，每一项包含 text 和 voice")
    default_rate = parse_rate(default_rate)
    lines = []
    for index, item in enumerate(script, 1):
        if not isinstance(item, dict):
            raise InvalidParameterError("script", f"第 {index} 项必须是对象，且包含 text 和 voice")
        unknown = sorted(set(item) - {"text", "voice", "rate", *extra_fields})
        if unknown:
            raise InvalidParameterError("script", f"第 {index} 项含未知字段 {unknown}")
        text = str(item.get("text") or "").strip()
        voice = str(item.get("voice") or "").strip()
        if not text or not voice:
            raise InvalidParameterError("script", f"第 {index} 项 text 和 voice 不能为空")
        lines.append({"text": text, "voice": voice,
                      "rate": parse_rate(item.get("rate", default_rate)),
                      **{key: item[key] for key in extra_fields if key in item}})
    return lines


def run_ffmpeg(ffmpeg: str, command: list[str], context: str) -> None:
    result = subprocess.run(
        [ffmpeg, "-y", *command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or "").strip()[-1200:]
        raise AudioProcessingError(f"{context}：{detail or '未知 FFmpeg 错误'}")


def synthesize_pipeline(
    lines: list[dict],
    speak: Speaker,
    output_path: Path,
    *,
    concurrency: int,
    provider: str,
) -> dict:
    """按数组顺序合成配音。单句传长度为 1 的 [{text, voice}]，输出路径扩展名须与服务格式一致。"""
    output_path = Path(output_path)
    extension = ".wav" if provider == "azure" else ".mp3"
    if output_path.suffix.lower() != extension:
        raise InvalidOutputPathError(str(output_path), extension)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FFmpegNotFoundError()

    with tempfile.TemporaryDirectory(prefix="tts-generate-") as temporary:
        temporary_dir = Path(temporary)
        segments: list[dict | None] = [None] * len(lines)
        cancel_pending = threading.Event()

        def _synthesize_line(index: int, line: dict) -> dict:
            if cancel_pending.is_set():
                raise AudioProcessingError(f"第 {index} 行因其他台词合成失败而取消")
            raw_path = temporary_dir / f"line-{index:04d}{output_path.suffix}"
            try:
                speak(line, raw_path)
            except Exception as exc:
                raise SynthesisError(
                    f"第 {index} 行 TTS 合成失败：{exc}",
                    {"line_index": index, "text_preview": line["text"][:80], "voice": line["voice"]},
                ) from exc
            if cancel_pending.is_set():
                raise AudioProcessingError(f"第 {index} 行因其他台词合成失败而取消")
            probe = subprocess.run(
                [shutil.which('ffprobe') or 'ffprobe', '-v', 'error', '-show_entries',
                 'format=duration', '-of', 'json', str(raw_path)],
                capture_output=True, text=True, check=True,
            )
            duration = float(json.loads(probe.stdout)['format']['duration'])
            return {'audio_path': str(raw_path), 'duration': duration}

        first_error: Exception | None = None
        executor = ThreadPoolExecutor(
            max_workers=max(1, min(concurrency, len(lines))),
            thread_name_prefix="tts-generate",
        )
        try:
            futures = {
                executor.submit(_synthesize_line, index, line): index - 1
                for index, line in enumerate(lines, 1)
            }
            for future in as_completed(futures):
                try:
                    segments[futures[future]] = future.result()
                except Exception as exc:
                    first_error = exc
                    cancel_pending.set()
                    for pending in futures:
                        if pending is not future:
                            pending.cancel()
                    break
        finally:
            executor.shutdown(wait=True, cancel_futures=True)
        if first_error:
            raise first_error

        if provider == 'azure':
            with wave.open(str(output_path), 'wb') as target:
                with wave.open(segments[0]['audio_path'], 'rb') as first:
                    target.setparams(first.getparams())
                for segment in segments:
                    with wave.open(segment['audio_path'], 'rb') as source:
                        target.writeframes(source.readframes(source.getnframes()))
        else:
            concat_file = temporary_dir / 'segments.txt'
            concat_file.write_text(
                ''.join(f"file '{Path(segment['audio_path']).as_posix()}'\n" for segment in segments),
                encoding='utf-8',
            )
            run_ffmpeg(ffmpeg, ['-f', 'concat', '-safe', '0', '-i', str(concat_file),
                               '-c:a', 'copy', str(output_path)], '拼接原始配音失败')

    timeline: list[dict] = []
    cursor = 0.0
    for index, (line, seg) in enumerate(zip(lines, segments), 1):
        start = cursor
        cursor += seg["duration"]
        end = cursor
        extras = {key: value for key, value in line.items() if key not in ("text", "voice")}
        timeline.append({
            "id": f"L{index:03d}",
            "text": line["text"],
            "voice": line["voice"],
            **extras,
            "start": round(start, 6),
            "end": round(end, 6),
            "duration": round(seg["duration"], 6),
        })

    return {
        "line_count": len(timeline),
        "total_duration": round(cursor, 6),
        "timeline": timeline,
        "output_path": str(output_path),
        "provider": provider,
    }
