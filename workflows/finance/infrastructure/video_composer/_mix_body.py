"""片身一次合成：烧字幕、叠贴图、叠配音与可选 BGM / 片头音效 / 封面帧。"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from uuid import uuid4

from ._constants import (
    VIDEO_AUDIO_CHANNELS,
    VIDEO_AUDIO_CODEC,
    VIDEO_AUDIO_RATE,
    VIDEO_FFMPEG_TIMEOUT_SECONDS,
    VIDEO_FPS,
)
from ._errors import FFmpegNotFoundError, InvalidParameterError, RenderError
from ._ffmpeg import _encode_video_args, _filter_path, _probe, _run, _validate_file
from ._output_name import _output_path
from workflows.finance.production_config import DEFAULT_PRODUCTION_CONFIG
from ._overlay import normalize_overlays, overlay_filtergraph, overlay_input_args

__all__ = ["mix_body"]


def _padded_bgm(bgm: Path, duration: float) -> tuple[Path, Path | None]:
    """BGM 比片长短时，用 concat demuxer 无损循环补长（-stream_loop 对 mp3 在
    filter_complex 场景下会静音失效）。

    统一返回 (BGM 路径, 临时目录或 None)；无需补长时临时目录为 None。
    """
    info = _probe(bgm)
    bgm_duration = float(info["duration"] or 0)
    if bgm_duration <= 0 or bgm_duration >= duration:
        return bgm, None
    repeats = int(duration / bgm_duration) + 2
    workdir = Path(tempfile.mkdtemp(prefix="bgm-pad-"))
    list_file = workdir / "list.txt"
    list_file.write_text("".join(f"file '{bgm.as_posix()}'\n" for _ in range(repeats)), encoding="utf-8")
    padded = workdir / "bgm-padded.wav"
    command = [
        shutil.which("ffmpeg"), "-y", "-f", "concat", "-safe", "0",
        "-i", str(list_file), "-ar", "48000", "-ac", "2",
        "-c:a", "pcm_s16le", str(padded),
    ]
    _run(command, "循环补长 BGM", timeout_seconds=120)
    return padded, workdir


def mix_body(
    video_path: str | Path,
    output_path: str | Path,
    *,
    tts_path: str | Path,
    bgm_path: str | Path | None = None,
    ass_path: str | Path | None = None,
    extra_ass_paths: list[str | Path] | None = None,
    fontsdir: str | Path | None = None,
    overlays: list[dict] | None = None,
    cover_path: str | Path | None = None,
    cover_duration: float | None = None,
    opening_sfx: list[dict] | None = None,
    bgm_start_seconds: float | None = None,
    bgm_gain: float | None = None,
    bgm_fade_in_seconds: float = DEFAULT_PRODUCTION_CONFIG["production_config"]["bgm_fade_in_seconds"],
    bgm_fade_out_seconds: float = DEFAULT_PRODUCTION_CONFIG["production_config"]["bgm_fade_out_seconds"],
) -> dict:
    """画面烧字幕/贴纸/封面（如有）并重编码；叠 TTS 与可选 BGM、提示音。"""
    video = _validate_file(video_path, "video_path")
    tts = _validate_file(tts_path, "tts_path")
    bgm = _validate_file(bgm_path, "bgm_path") if bgm_path else None
    if bgm is not None and bgm_gain is None:
        raise InvalidParameterError("bgm_gain", "使用背景音乐时必须由业务传入音量增益")
    cover = _validate_file(cover_path, "cover_path") if cover_path else None
    ass = None
    if ass_path is not None:
        ass = _validate_file(ass_path, "ass_path")
        if ass.suffix.lower() != ".ass":
            raise InvalidParameterError("ass_path", "字幕必须是 .ass 文件")
    layers = normalize_overlays(overlays)
    sfx_items = []
    for index, item in enumerate(opening_sfx or []):
        if not isinstance(item, dict):
            raise InvalidParameterError(f"opening_sfx[{index}]", "每项必须是对象")
        sfx_items.append({
            "path": _validate_file(item.get("path"), f"opening_sfx[{index}].path"),
            "start": max(0.0, float(item.get("start") or 0)),
            "duration": max(0.05, float(item.get("duration") or 0.05)),
            "gain": float(item.get("gain") or 1.0),
        })
    destination = _output_path(output_path)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FFmpegNotFoundError("ffmpeg")
    probe = _probe(video)
    duration = probe["duration"]
    timeout_seconds = max(VIDEO_FFMPEG_TIMEOUT_SECONDS, duration * 40)
    video_stream = next(
        (item for item in probe.get("streams") or [] if item.get("codec_type") == "video"),
        {},
    )
    width = int(video_stream.get("width") or 0)
    height = int(video_stream.get("height") or 0)
    if width <= 0 or height <= 0:
        raise RenderError("无法读取成片画面尺寸")

    command = [ffmpeg, "-y", "-i", str(video), "-i", str(tts)]
    next_index = 2
    bgm_index = None
    padded_bgm_dir: Path | None = None
    if bgm is not None:
        bgm_index = next_index
        padded, padded_bgm_dir = _padded_bgm(bgm, duration)
        command.extend(["-i", str(padded)])
        next_index += 1
    sfx_indices = []
    for item in sfx_items:
        sfx_indices.append(next_index)
        command.extend(["-i", str(item["path"])])
        next_index += 1
    cover_index = None
    cover_frames = 0
    if cover is not None:
        try:
            cover_seconds = float(cover_duration or 0)
        except (TypeError, ValueError) as extra:
            raise InvalidParameterError("cover_duration", "有封面时 cover_duration 必须是正数") from extra
        if cover_seconds <= 0:
            raise InvalidParameterError("cover_duration", "有封面时 cover_duration 必须大于 0")
        cover_frames = max(1, round(cover_seconds * VIDEO_FPS))
        cover_index = next_index
        command.extend(["-loop", "1", "-framerate", str(VIDEO_FPS), "-i", str(cover)])
        next_index += 1
    command.extend(overlay_input_args(layers))
    overlay_start = next_index

    extra_ass = []
    for index, value in enumerate(extra_ass_paths or []):
        path = _validate_file(value, f"extra_ass_paths[{index}]")
        if path.suffix.lower() != ".ass":
            raise InvalidParameterError(f"extra_ass_paths[{index}]", "附加字幕图层必须是 .ass 文件")
        extra_ass.append(path)
    video_chains: list[str] = []
    current = "0:v"
    encode_video = bool(ass or extra_ass or layers or cover is not None)
    if ass is not None:
        subtitle_filter = f"subtitles='{_filter_path(ass)}'"
        if fontsdir is not None:
            font_directory = Path(fontsdir).resolve()
            if not font_directory.is_dir():
                raise InvalidParameterError("fontsdir", f"字体目录不存在：{font_directory}")
            subtitle_filter += f":fontsdir='{_filter_path(font_directory)}'"
        video_chains.append(f"[{current}]{subtitle_filter}[subtitled]")
        current = "subtitled"
    for index, path in enumerate(extra_ass):
        input_label = current
        output_label = f"extra_ass_{index}"
        filter_value = f"subtitles='{_filter_path(path)}'"
        if fontsdir is not None:
            filter_value += f":fontsdir='{_filter_path(Path(fontsdir).resolve())}'"
        video_chains.append(f"[{input_label}]{filter_value}[{output_label}]")
        current = output_label
    if layers:
        video_chains.append(overlay_filtergraph(current, layers, overlay_start))
        current = "vout"
    if cover_index is not None:
        video_chains.append(
            f"[{cover_index}:v]scale={width}:{height}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={width}:{height},setsar=1,trim=end_frame={cover_frames},setpts=PTS-STARTPTS[cover]"
        )
        video_chains.append(
            f"[{current}][cover]overlay=0:0:enable='lt(n,{cover_frames})':eof_action=pass[video]"
        )
        video_map = "[video]"
    elif current == "0:v":
        video_map = "0:v:0"
    else:
        video_map = f"[{current}]"

    audio_chains = [
        f"[1:a]aresample={VIDEO_AUDIO_RATE},aformat=channel_layouts=stereo,"
        f"atrim=0:{duration:.9f},asetpts=PTS-STARTPTS[tts]",
    ]
    mix_labels = ["[tts]"]
    if bgm_index is not None:
        fade_out_start = max(0.0, duration - bgm_fade_out_seconds)
        try:
            bgm_start = max(0.0, float(bgm_start_seconds or 0))
        except (TypeError, ValueError) as extra:
            raise InvalidParameterError("bgm_start_seconds", "必须是数字") from extra
        if bgm_start >= duration:
            raise InvalidParameterError(
                "bgm_start_seconds",
                f"BGM 起播时间 {bgm_start:.3f}s 不能大于等于成片时长 {duration:.3f}s",
            )
        audio_chains.append(
            f"[{bgm_index}:a]atrim=0:{duration:.9f},asetpts=PTS-STARTPTS,"
            f"aresample={VIDEO_AUDIO_RATE},aformat=channel_layouts=stereo,"
            f"volume={float(bgm_gain):.6f},"
            f"afade=t=in:st={bgm_start:.3f}:d={bgm_fade_in_seconds:.3f},"
            f"afade=t=out:st={fade_out_start:.3f}:d={bgm_fade_out_seconds:.3f}[bgm]"
        )
        mix_labels.append("[bgm]")
    for index, item in enumerate(sfx_items):
        delay_ms = round(item["start"] * 1000)
        label = f"sfx{index}"
        audio_chains.append(
            f"[{sfx_indices[index]}:a]atrim=0:{item['duration']:.6f},asetpts=PTS-STARTPTS,"
            f"aresample={VIDEO_AUDIO_RATE},aformat=channel_layouts=stereo,"
            f"volume={item['gain']:.3f},adelay={delay_ms}:all=1[{label}]"
        )
        mix_labels.append(f"[{label}]")
    if len(mix_labels) == 1:
        audio_map = "[tts]"
    else:
        audio_chains.append(
            "".join(mix_labels)
            + f"amix=inputs={len(mix_labels)}:duration=first:normalize=0[a]"
        )
        audio_map = "[a]"

    filter_parts = [*video_chains, *audio_chains]
    command.extend(["-filter_complex", ";".join(filter_parts), "-map", video_map, "-map", audio_map])
    command.extend(["-t", f"{duration:.9f}"])
    if encode_video:
        command.extend(_encode_video_args(still_image=False))
    else:
        command.extend(["-c:v", "copy"])
    command.extend([
        "-c:a", VIDEO_AUDIO_CODEC, "-ar", str(VIDEO_AUDIO_RATE), "-ac", str(VIDEO_AUDIO_CHANNELS),
        "-movflags", "+faststart",
    ])
    temporary = destination.with_name(f".{destination.stem}-{uuid4().hex}.tmp.mp4")
    command.append(str(temporary))
    try:
        _run(command, "片身合成", timeout_seconds=timeout_seconds)
        _probe(temporary)
        os.replace(temporary, destination)
    finally:
        if temporary.exists():
            temporary.unlink(missing_ok=True)
        if padded_bgm_dir is not None:
            shutil.rmtree(padded_bgm_dir, ignore_errors=True)
    result = _probe(destination)
    return {"output_path": str(destination), "duration": round(result["duration"], 6)}
