"""财经生产任务状态的本地存取和进度查询。"""

import json
import re
from pathlib import Path

from tools.task_runner import poll_task
from workflows.finance.parameters import production_dirs
from workflows.finance.errors.exceptions import WorkflowStepError
from workflows.finance.schemas import ProductionState


def state_path_for(workflow_id: str) -> Path:
    match = re.fullmatch(r"finance-(\d{8})-part([1-9]\d*)", workflow_id)
    if match is None:
        raise WorkflowStepError("workflow_id 格式必须为 finance-YYYYMMDD-partN")
    cache_root, _ = production_dirs(f"run-{match[1]}", int(match[2]))
    return cache_root / "production-workflow.json"


def read_state(workflow_id: str) -> ProductionState:
    return json.loads(state_path_for(workflow_id).read_text(encoding="utf-8"))


def save_state(path: Path, state: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def get_production(workflow_id: str) -> dict:
    """通过流程 ID 查询当前任务，不向调用方暴露内部状态和稿件路径。"""
    state = read_state(workflow_id)
    task_file = state_path_for(workflow_id).with_name("production-task.json")
    if not task_file.exists():
        return {"workflow_id": workflow_id, "stage": state["stage"], "done": False}
    task = poll_task(task_path=json.loads(task_file.read_text(encoding="utf-8"))["task_path"])
    return {key: value for key, value in task.items() if key != "task_path"} | {
        "workflow_id": workflow_id, "stage": state["stage"]}
