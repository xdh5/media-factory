"""保存语音识别原文及宿主提交的文字校对结果。"""

import json
from pathlib import Path

from media_factory_mcp.infrastructure.paths import PROJECT_CACHE_ROOT
from media_factory_mcp.infrastructure.resources import package_resource_path
from media_factory_mcp.douyin_research.services.transcribe import transcribe
from workflows.finance.errors.exceptions import WorkflowStepError


def transcribe_media(media_path: str, language: str, directory: Path) -> dict:
    """调用现有语音识别服务，保存原文并提供宿主校对要求。"""
    recognized = transcribe(media_path, language=language)
    directory.mkdir(parents=True, exist_ok=True)
    raw_path = directory / "raw.txt"
    raw_path.write_text(recognized["raw_text"], encoding="utf-8")
    record_path = directory / "transcription.json"
    result = {**recognized, "media_path": str(Path(media_path).resolve()),
              "transcription_path": str(record_path), "raw_text_path": str(raw_path),
              "status": "awaiting_host_correction", "needs_host_correction": True,
              "correction_prompt": package_resource_path(
                  "media_factory_mcp", "douyin_research", "prompts", "transcription-correction.md",
              ).read_text(encoding="utf-8")}
    record_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def save_corrected_transcription(transcription_path: str, corrected_text: str) -> dict:
    """保存宿主校对文字，保留原始识别文本和对应的时间片段。"""
    path = Path(transcription_path).resolve()
    if path.name != "transcription.json" or not path.is_relative_to(PROJECT_CACHE_ROOT / "douyin_research"):
        raise WorkflowStepError("请使用转写任务返回的 transcription_path")
    text = corrected_text.strip()
    if not text:
        raise WorkflowStepError("校对文字不能为空")
    result = json.loads(path.read_text(encoding="utf-8"))
    text_path = path.parent / "text.txt"
    text_path.write_text(text, encoding="utf-8")
    result.update(text=text, text_path=str(text_path), status="corrected_by_host", needs_host_correction=False)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
