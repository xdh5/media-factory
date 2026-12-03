"""语言学习成片步骤使用的媒体信息读取。"""

import json
import shutil
import subprocess
from pathlib import Path

from workflows.language_learning.errors.exceptions import VocabularyVideoError


def _executable(name: str) -> str:
    executable = shutil.which(name)
    if not executable:
        raise VocabularyVideoError(f"找不到 {name}，无法处理语言学习成片")
    return executable


def _probe(path: Path) -> dict:
    result = subprocess.run(
        [
            _executable("ffprobe"), "-v", "error", "-show_entries",
            "format=duration:stream=codec_type,width,height", "-of", "json", str(path),
        ],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    if result.returncode != 0:
        raise VocabularyVideoError(f"读取媒体信息失败：{path}")
    try:
        payload = json.loads(result.stdout or "{}")
        duration = float((payload.get("format") or {}).get("duration") or 0)
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise VocabularyVideoError(f"无法读取媒体时长：{path}") from error
    if duration <= 0:
        raise VocabularyVideoError(f"媒体时长无效：{path}")
    return {"duration": duration, "streams": payload.get("streams") or []}
