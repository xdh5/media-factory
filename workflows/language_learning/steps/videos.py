"""按语言方向和视频格式调用合成步骤并登记成片。"""

import json
from pathlib import Path

from tools.database.production_records import commit_production_outputs
from tools.resources import package_resource_path
from workflows.language_learning.config import (
    publish_date_from_run_id,
    production_dirs,
    video_content_kind,
    video_production_id,
)
from workflows.language_learning.errors.exceptions import VocabularyVideoError
from workflows.language_learning.steps.compose import _one_mode, _one_quiz_mode
from workflows.language_learning.schemas import VIDEO_FORMATS

COUNTDOWN_AUDIO_PATH = package_resource_path("workflows", "language_learning", "infrastructure", "static", "countdown.mp3")
def create_vocabulary_videos(
    card_dirs: dict[str, str],
    words_by_mode: dict,
    run_id: str,
    topic: str = "",
    production_source: str = "local_mcp",
    *,
    voices: dict[str, dict[str, str]],
    hashtags_by_mode: dict[str, list[str]] | None = None,
    pending_outputs: list[dict],
) -> dict:
    modes = list(card_dirs)
    if not modes:
        raise VocabularyVideoError("card_dirs 至少需要一个受支持的语言方向，值为卡片文件夹路径")
    if production_source not in {"local_mcp", "github_workflow"}:
        raise VocabularyVideoError("production_source 必须是 local_mcp 或 github_workflow")
    requested = {
        (item["learning_mode"], item["video_format"]) for item in pending_outputs
    }
    formats = [video_format for video_format in VIDEO_FORMATS if any(item[1] == video_format for item in requested)]
    unsupported_formats = sorted({item[1] for item in requested} - set(VIDEO_FORMATS))
    if unsupported_formats:
        raise VocabularyVideoError(f"video_formats 包含不支持的格式：{unsupported_formats}")
    resolved_countdown_audio = None
    if "quiz" in formats:
        resolved_countdown_audio = COUNTDOWN_AUDIO_PATH.resolve()
        if not resolved_countdown_audio.is_file():
            raise VocabularyVideoError(
                f"生成 quiz 问答版需要倒计时音轨，默认文件不存在：{COUNTDOWN_AUDIO_PATH}"
            )
    cache_root, output_root = production_dirs(run_id)
    output_root.mkdir(parents=True, exist_ok=True)
    results_by_key: dict[tuple[str, str], dict] = {}
    # 出片已在 MCP 后台线程中运行，按顺序做，避免进程退出时再开线程池。
    for mode in modes:
        card_dir = Path(card_dirs[mode]).resolve()
        words = words_by_mode.get(mode) or []
        mode_cache = cache_root / mode
        if "standard" in formats and (mode, "standard") in requested:
            results_by_key[(mode, "standard")] = _one_mode(
                mode,
                card_dir,
                words,
                mode_cache,
                output_root,
                str(topic).strip(),
                voices,
                run_id,
            )
        if "quiz" in formats and resolved_countdown_audio is not None and (mode, "quiz") in requested:
            results_by_key[(mode, "quiz")] = _one_quiz_mode(
                mode,
                card_dir,
                words,
                mode_cache,
                output_root,
                str(topic).strip(),
                voices,
                resolved_countdown_audio,
            )
    results = [
        results_by_key[(mode, video_format)]
        for mode in modes
        for video_format in formats
        if (mode, video_format) in results_by_key
    ]
    publish_date = publish_date_from_run_id(run_id)
    payload = {
        "topic": str(topic).strip(),
        "run_id": run_id,
        "publish_date": publish_date,
        "production_source": production_source,
        "cache_dir": str(cache_root),
        "output_dir": str(output_root),
        "learning_modes": modes,
        "video_formats": formats,
        "videos": results,
    }
    if production_source == "local_mcp":
        configured_hashtags = hashtags_by_mode or {}
        payload["production_outputs"] = commit_production_outputs([
            {
                "production_id": video_production_id(
                    "local_mcp",
                    run_id,
                    video["learning_mode"],
                    video["video_format"],
                    part["part"],
                ),
                "run_id": run_id,
                "publish_date": publish_date,
                "business_line": "language_learning",
                "content_kind": video_content_kind(video["learning_mode"], video["video_format"]),
                "content_part": part["part"],
                "title": part["title"],
                "hashtags": " ".join(
                    f"#{str(tag).strip().lstrip('#')}"
                    for tag in configured_hashtags.get(video["learning_mode"], [])
                    if str(tag).strip().lstrip("#")
                ),
                "source": "local_mcp",
                "local_path": part["output_path"],
                "r2_url": None,
                "r2_expires_at": None,
            }
            for video in results
            for part in video["video_parts"]
        ])
    return payload
