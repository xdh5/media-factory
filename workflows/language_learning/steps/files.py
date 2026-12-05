"""语言学习生产目录、文件名和产物标识。"""

from pathlib import Path

from tools.paths import PROJECT_CACHE_ROOT, PROJECT_OUTPUT_ROOT
WORKFLOW_ID = "language_learning"


def safe_filename(value: str) -> str:
    """替换系统不允许出现在文件名中的字符。"""
    invalid = '<>:"/\\|?*'
    name = "".join("_" if character in invalid else character for character in str(value or "").strip())
    name = name.rstrip(" .")
    if not name:
        raise ValueError("标题为空，无法生成文件名")
    return name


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


def current_language_outputs(rows: list[dict]) -> list[dict]:
    """优先选整条原版，旧版必须同时具备两段。"""
    standard = {"en-zh", "en-ko"}
    grouped: dict[tuple[str, str, str], dict[int, dict]] = {}
    for row in rows:
        if row["content_kind"] in standard:
            key = (row["source"], row["run_id"], row["content_kind"])
            grouped.setdefault(key, {})[int(row["content_part"])] = row
    selected = set()
    for parts in grouped.values():
        first = parts.get(1)
        if first is None:
            continue
        if first["title"].endswith(" 1/2"):
            if 2 not in parts:
                continue
            selected.add(id(parts[2]))
        selected.add(id(first))
    return [row for row in rows if row["content_kind"] not in standard or id(row) in selected]
