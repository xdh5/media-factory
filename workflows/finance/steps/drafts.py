"""财经生产稿件领取、读写与计划查询。"""

from __future__ import annotations
from workflows.finance.errors.exceptions import DraftNotFoundError, WorkflowStepError
import json, re
from pathlib import Path
from workflows.finance.parameters import (
    AUTOMATION_DAILY_OUTPUT_COUNT,
    FINANCE_PUBLICATION_TIMES,
    normalize_publish_date,
    MCP_ID,
    DEFAULT_PRODUCTION_CONFIG,
    SOURCE_COLLECTION_CODE,
    SOURCE_RESERVATION_MINUTES,
)
from tools.cloudflare.database.production_records import list_production_outputs
from copy import deepcopy
from workflows.finance.infrastructure.scripts import reserve_source_script
from workflows.finance.errors.mapping import _map_error


def bare_text(text: str) -> str:
    """去掉全部空白与标点，只保留字符，用于跨层文本比对。"""
    return re.sub(r"[\s\W_]+", "", str(text or ""))


_SERIAL_REFERENCE_PATTERN = re.compile(
    r"第[0-9０-９一二两三四五六七八九十百千]+[集期话]"
    r"|上[一那]?[集期]"
    r"|下[一那]?[集期]"
    r"|这[一那][集期]"
    r"|上[一]?[条个支]视频"
    r"|上回|前情回顾|往期"
)


def validate_publication_hashtags(value: object) -> list[str]:
    """校验财经视频的四个发布话题，内部保存时不带井号。"""
    if not isinstance(value, list) or len(value) != 4 or any(
        not isinstance(tag, str) or not re.fullmatch(r"[^#\s]+", tag) for tag in value
    ) or len(set(value)) != 4:
        raise WorkflowStepError("定稿 hashtags 须包含四个不同的话题，话题不带井号或空白")
    return value


def load_draft(path: str | Path, label: str) -> tuple[Path, dict]:
    resolved = Path(path).resolve()
    if not resolved.is_file():
        raise DraftNotFoundError(f"{label}不存在：{resolved}", {"path": str(resolved)})
    try:
        payload = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise WorkflowStepError(f"读取{label}失败：{resolved}。{exc}") from exc
    if not isinstance(payload, dict):
        raise WorkflowStepError(f"{label}必须是 JSON 对象：{resolved}")
    return resolved, payload


def save_source_usage(draft_path: str | Path, usage: dict) -> dict:
    resolved, draft = load_draft(draft_path, "财经稿件")
    draft["source_database_status"] = "used"
    draft["source_usage"] = usage
    resolved.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    return draft


def finance_get_production_config() -> dict:
    """返回财经生产唯一标准配置，供 Agent 与 GitHub Runner 共用。"""
    return deepcopy(DEFAULT_PRODUCTION_CONFIG)


def finance_get_source_script(aweme_id: str = "") -> dict:
    """从已收集的财经文案中选择并临时占用一条未使用的稿件。"""
    try:
        return reserve_source_script(
            collection_code=SOURCE_COLLECTION_CODE,
            workflow=MCP_ID,
            reservation_minutes=SOURCE_RESERVATION_MINUTES,
            aweme_id=aweme_id,
        )
    except Exception as exc:
        raise _map_error(exc) from exc


def finance_get_automation_plan(publish_date: str) -> dict:
    """按计划发布日期返回 GitHub 财经待生产分片；每天目标数量由 workflow 统一维护。"""
    try:
        normalized_date = normalize_publish_date(publish_date)
        records = list_production_outputs(publish_date=normalized_date, business_line=MCP_ID)
        existing_parts = {
            int(item.get("content_part") or 1)
            for item in records
            if 1 <= int(item.get("content_part") or 1) <= AUTOMATION_DAILY_OUTPUT_COUNT
        }
        pending_parts = [
            part
            for part in range(1, AUTOMATION_DAILY_OUTPUT_COUNT + 1)
            if part not in existing_parts
        ]
        return {
            "publish_date": normalized_date,
            "should_generate": bool(pending_parts),
            "output_count": len(records),
            "desired_output_count": AUTOMATION_DAILY_OUTPUT_COUNT,
            "pending_content_parts": pending_parts,
            "publication_times": dict(enumerate(FINANCE_PUBLICATION_TIMES, 1)),
            "skip_reason": "" if pending_parts else f"该计划发布日期已有 {len(existing_parts)} 条财经成片记录，已达到每日目标",
        }
    except Exception as exc:
        raise _map_error(exc) from exc
