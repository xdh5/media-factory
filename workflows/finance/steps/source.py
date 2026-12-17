"""将已定稿内容保存为本次制作输入。"""

import json

from workflows.finance.parameters import CONTENT_KIND, DRAFT_FILE_NAME, MCP_ID, production_dirs
from workflows.finance.errors.exceptions import WorkflowStepError


def prepare_source_draft(state: dict, date: str, content_part: int) -> dict:
    """直接使用领取稿件的定稿，保存制作所需的目录和占用信息。"""
    source, reservation = state["source"], state["reservation"]
    editorial = source["editorial"]
    if editorial.get("source_kind") != "rewrite":
        raise WorkflowStepError("财经视频只使用整理稿")
    run_id = state["run_id"]
    cache_root, output_root = production_dirs(run_id, content_part)
    cache_root.mkdir(parents=True, exist_ok=True)
    output_root.mkdir(parents=True, exist_ok=True)
    draft_path = cache_root / DRAFT_FILE_NAME
    record_id = int(run_id.removeprefix("run-")) if content_part == 1 else int(
        f"{run_id.removeprefix('run-')}{content_part:02d}")
    draft = {
        **editorial,
        "version": 1, "line": MCP_ID, "content_kind": CONTENT_KIND,
        "status": "ready_for_production", "database_status": "pending_production",
        "run_id": run_id, "content_part": content_part, "publish_date": date,
        "topic_record_id": record_id,
        "source_aweme_id": str(source["aweme_id"]),
        "source_reservation_token": str(reservation["reservation_token"]),
        "source_database_status": "reserved",
        "db_source_hook": editorial.get("db_source_hook") or editorial["source_hook"],
        "cache_dir": str(cache_root), "output_dir": str(output_root),
        "draft_path": str(draft_path),
    }
    draft_path.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"draft_path": str(draft_path), "stage": "preparing"}
