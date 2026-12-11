"""拼接财经镜头并合成字幕、贴纸、配音和背景音乐。"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Callable

from .stickers import generate_account_sticker
from workflows.finance.production_config import DEFAULT_PRODUCTION_CONFIG, VIDEO_ENCODING
from tools.video.subtitle import generate_subtitles

from ._compose_shots import compose_shots, _hash_file
from ._mix_body import mix_body
from ._errors import InvalidParameterError, MediaProbeError
from ._ffmpeg import _probe
from ._size import parse_size

__all__ = ["compose_finance_video"]

ProgressCallback = Callable[[str], None]


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _compose_item(shot: dict) -> dict:
    item = {"id": shot["id"]}
    segment = str(shot.get("segment_path") or "").strip()
    if segment:
        item["segment_path"] = segment
        return item
    item["image_path"] = shot["image_path"]
    for key in ("duration", "motion"):
        if shot.get(key) is not None:
            item[key] = shot[key]
    return item


def _subtitle_cues(shots: list[dict], shot_results: list[dict]) -> list[dict]:
    by_id = {str(shot.get("id") or "").strip(): shot for shot in shots}
    cues: list[dict] = []
    cursor = 0.0
    for result in shot_results:
        source = by_id.get(str(result["id"])) or {}
        duration = float(result.get("duration") or 0)
        language = str(source.get("subtitle_language") or "zh")
        lines = source.get("subtitle_lines")
        if isinstance(lines, list) and lines:
            for item in lines:
                if not isinstance(item, dict):
                    continue
                text = item.get("text")
                if isinstance(text, list):
                    if not text:
                        continue
                else:
                    text = str(text or "").strip()
                    if not text:
                        continue
                start = cursor + max(0.0, float(item.get("start") or 0))
                end = cursor + min(duration, float(item.get("end") or duration))
                if end <= start:
                    end = min(cursor + duration, start + 0.08)
                cue = {
                    "start": round(start, 3),
                    "end": round(end, 3),
                    "text": text,
                    "language": language,
                }
                if isinstance(item.get("ends_sentence"), bool):
                    cue["ends_sentence"] = item["ends_sentence"]
                position = item.get("position")
                if isinstance(position, dict) and position:
                    cue["position"] = position
                cues.append(cue)
        else:
            text = str(source.get("subtitle") or "").strip()
            if text:
                cues.append({
                    "start": cursor,
                    "end": cursor + duration,
                    "text": text,
                    "language": language,
                })
        cursor += duration
    return cues


def subtitle_plain_text(text) -> str:
    """提取含高亮片段的字幕原文，供宿主译文映射与渲染共用。"""
    if isinstance(text, list):
        return "".join(str(item.get("text") or "") if isinstance(item, dict) else str(item) for item in text).strip()
    return str(text).strip()


def _sticker_overlays(names: list[str] | tuple[str, ...] | None, cache_root: Path, height: int, style: dict | None = None) -> list[dict]:
    overlays: list[dict] = []
    for index, name in enumerate(names or ()):
        sticker = str(name or "").strip()
        if not sticker:
            continue
        if sticker not in {"account", "rec"}:
            raise InvalidParameterError("stickers", f"财经工作流不支持贴纸 {sticker!r}")
        overlays.append(generate_account_sticker(cache_root / f"sticker-{index:02d}-{sticker}.mov", height, style))
    return overlays


def compose_finance_video(
    shots: list[dict],
    output_path: str | Path,
    cache_dir: str | Path,
    *,
    size: str,
    tts_path: str | Path,
    bgm_path: str | Path | None = None,
    cover_path: str | Path | None = None,
    cover_duration: float | None = None,
    stickers: list[str] | tuple[str, ...] | None = None,
    force_shot_ids: list[str] | None = None,
    opening_sfx: list[dict] | None = None,
    bgm_start_seconds: float | None = None,
    bgm_gain: float | None = None,
    bgm_fade_in_seconds: float = DEFAULT_PRODUCTION_CONFIG["production_config"]["bgm_fade_in_seconds"],
    bgm_fade_out_seconds: float = DEFAULT_PRODUCTION_CONFIG["production_config"]["bgm_fade_out_seconds"],
    sticker_style: dict | None = None,
    subtitle_style: dict | None = None,
    subtitle_position: dict | None = None,
    extra_ass_paths: list[str | Path] | None = None,
    progress: ProgressCallback | None = None,
) -> dict:
    """拼接财经镜头并合成配音、BGM、字幕、贴纸和封面。"""
    if not isinstance(shots, list) or not shots:
        raise InvalidParameterError("shots", "shots 必须是至少一个镜头")
    started = time.monotonic()
    cache_root = Path(cache_dir).resolve()
    cache_root.mkdir(parents=True, exist_ok=True)
    destination = Path(output_path).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)

    if progress:
        progress("正在渲染镜头")
    composed = compose_shots(
        [_compose_item(shot) for shot in shots],
        cache_root / "composed.mp4",
        cache_root / "shots",
        size=size,
        force_shot_ids=force_shot_ids,
        progress=progress,
    )
    body_video_path = composed["output_path"]
    compose_seconds = time.monotonic() - started
    width, height = parse_size(size)
    cues = _subtitle_cues(shots, composed["shots"])
    overlays = _sticker_overlays(stickers, cache_root, height, sticker_style)
    ass_path = None
    fontsdir = None
    if cues:
        subtitles = generate_subtitles(
            cues,
            cache_root / "timeline.ass",
            width,
            height,
            style=subtitle_style,
            position=subtitle_position,
        )
        ass_path = subtitles["output_path"]
        fontsdir = subtitles["fontsdir"]
    if progress:
        progress("正在合成配音与字幕")
    extra_ass = list(extra_ass_paths or [])
    opening_sfx_items = list(opening_sfx or [])
    mix_settings = dict(
        tts_path=tts_path,
        bgm_path=None if bgm_path is None else (str(bgm_path).strip() or None),
        ass_path=ass_path,
        extra_ass_paths=extra_ass,
        fontsdir=fontsdir,
        overlays=overlays or None,
        cover_path=str(cover_path or "").strip() or None,
        cover_duration=cover_duration,
        opening_sfx=opening_sfx_items,
        bgm_start_seconds=bgm_start_seconds,
        bgm_gain=bgm_gain,
        bgm_fade_in_seconds=bgm_fade_in_seconds,
        bgm_fade_out_seconds=bgm_fade_out_seconds,
    )
    # 成片已编码但后续登记失败时，重试只重做登记；输入或样式变化才重新烧字幕。
    files = [Path(body_video_path), Path(tts_path), *map(Path, extra_ass)]
    files += [Path(value) for value in (bgm_path, cover_path, ass_path) if value]
    files += [Path(item["path"]) for item in opening_sfx_items]
    files += [Path(item.get("path") or item["output_path"]) for item in overlays]
    files += sorted(Path(__file__).parent.glob("*.py"))
    fonts = [{"path": str(path), "size": path.stat().st_size, "mtime_ns": path.stat().st_mtime_ns}
             for path in sorted(Path(fontsdir).rglob("*")) if path.is_file()] if fontsdir else []
    signature = hashlib.sha256(json.dumps({"files": [_hash_file(path) for path in files],
                                          "fonts": fonts, "settings": mix_settings, "encoding": VIDEO_ENCODING},
                                         sort_keys=True, default=str).encode()).hexdigest()
    final_metadata = cache_root / "final-render.json"
    body = None
    cache_hit = False
    mix_started = time.monotonic()
    if final_metadata.is_file() and destination.is_file():
        try:
            cached = json.loads(final_metadata.read_text(encoding="utf-8"))
            stat = destination.stat()
            if (cached.get("signature") == signature and cached.get("bytes") == stat.st_size
                    and cached.get("mtime_ns") == stat.st_mtime_ns):
                body = {"output_path": str(destination), "duration": _probe(destination)["duration"]}
                cache_hit = True
                if progress:
                    progress("已复用最终成片，跳过重复烧字幕和编码")
        except (OSError, ValueError, MediaProbeError):
            pass
    if body is None:
        body = mix_body(body_video_path, destination, **mix_settings)
        stat = destination.stat()
        temporary_metadata = final_metadata.with_suffix(".json.tmp")
        temporary_metadata.write_text(json.dumps({"signature": signature, "bytes": stat.st_size,
                                                  "mtime_ns": stat.st_mtime_ns}), encoding="utf-8")
        temporary_metadata.replace(final_metadata)
    return {
        "output_path": body["output_path"],
        "duration": body["duration"],
        "body_duration": composed["duration"],
        "shot_count": composed["shot_count"],
        "cache_hit": cache_hit,
        "timings": {"compose_seconds": round(compose_seconds, 3),
                    "mix_seconds": round(time.monotonic() - mix_started, 3),
                    "total_seconds": round(time.monotonic() - started, 3)},
    }
