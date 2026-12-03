"""语言目录、生产日期和路径操作的公共入口。"""

from pathlib import Path

from tools.paths import (
    PROJECT_CACHE_ROOT as PROJECT_CACHE_ROOT,
    PROJECT_DATA_ROOT as PROJECT_DATA_ROOT,
    PROJECT_OUTPUT_ROOT as PROJECT_OUTPUT_ROOT,
    PROJECT_ROOT as PROJECT_ROOT,
    PROJECT_STATIC_ROOT as PROJECT_STATIC_ROOT,
    PROJECT_TMP_ROOT as PROJECT_TMP_ROOT,
)
from tools.production_dates import (
    BEIJING_TIMEZONE as BEIJING_TIMEZONE,
    normalize_publish_date as normalize_publish_date,
    production_run_id as production_run_id,
    publish_date_from_run_id as publish_date_from_run_id,
)
from workflows.language_learning.parameters import WORKFLOW_ID
from .languages import (
    language_configuration,
    language_configurations,
    language_name,
    language_voice,
    learning_mode,
    normalize_pack_words,
    normalize_target_languages,
    target_language_from_mode,
    teaching_language,
)


def production_dirs(run_id: str) -> tuple[Path, Path]:
    """返回本次生产的缓存目录和输出目录。"""
    rid = str(run_id).strip()
    return PROJECT_CACHE_ROOT / WORKFLOW_ID / rid, PROJECT_OUTPUT_ROOT / WORKFLOW_ID / rid


def video_content_kind(learning_mode: str, video_format: str = "standard") -> str:
    """生成带视频版本后缀的成片类型标识。"""
    mode = str(learning_mode or "").strip()
    video_type = str(video_format or "standard").strip() or "standard"
    return mode if video_type == "standard" else f"{mode}-{video_type}"


def video_production_id(
    source: str,
    run_id: str,
    learning_mode: str,
    video_format: str,
    part: int,
) -> str:
    """生成包含来源、批次、语言方向和分段序号的幂等生产标识。"""
    return (
        f"{source}:{WORKFLOW_ID}:{run_id}:"
        f"{video_content_kind(learning_mode, video_format)}:{int(part)}"
    )
