"""财经图片视频的统一生产工作流。"""

import asyncio
import json
from datetime import date as calendar_date
from pathlib import Path

from filelock import FileLock
from tools.task_runner import submit_task as runner_submit_task
from .steps import drafts
from .steps.source import prepare_source_draft
from .steps.storyboard import prepare_storyboard
from .steps.materials import prepare_image_materials
from .steps.compose import _finish_video_and_commit_source_usage
from .steps.delivery import upload_finance_assets_to_r2
from .infrastructure.storyboard_images import restore_storyboard_images
from .infrastructure.tasks import state_path_for, read_state, save_state, get_production
from .infrastructure.reservations import _release_on_failure, _return_failed_source, _renew_source
from .parameters import normalize_publish_date
from .errors.exceptions import WorkflowStepError
from .schemas import ProductionResult


def finance_get_config() -> dict:
    """读取本工作流的配音、片头和成片配置。"""
    return drafts.finance_get_production_config()


def _submit_production(state_path: Path, state: dict, production_source: str) -> dict:
    config = finance_get_config()

    def work(progress=None):
        current = read_state(state["workflow_id"])
        draft = json.loads(Path(current["draft_path"]).read_text(encoding="utf-8"))
        image_root = state_path.parent / "generated-images"
        image_root.mkdir(parents=True, exist_ok=True)
        if progress:
            progress("从 R2 下载定稿分镜图片")
        restored = restore_storyboard_images(draft["source_aweme_id"], draft["storyboard"], image_root)
        shot_count = len([row for row in draft["storyboard"].splitlines() if row.strip()])
        shot_ids = [f"shot-{i:03d}" for i in range(1, shot_count + 1)]
        if progress:
            progress("准备配音和分镜时间轴")
        current["stage"] = "preparing"
        save_state(state_path, current)
        prepare_storyboard(current["draft_path"], tts_config=config["tts_config"])
        materials = prepare_image_materials(current["draft_path"], [restored[shot_id] for shot_id in shot_ids])
        current.update({"material_manifest_path": materials["manifest_path"], "stage": "rendering"})
        save_state(state_path, current)
        result = _finish_video_and_commit_source_usage(current["draft_path"],
            production_config=config["production_config"], material_manifest_path=materials["manifest_path"],
            production_source=production_source, progress=progress)
        if progress:
            progress("上传成片和发布资产到 R2")
        remote = upload_finance_assets_to_r2(result["manifest_path"])
        current["stage"] = "completed"
        save_state(state_path, current)
        return {**result, "r2": remote, "stage": "completed", "workflow_id": current["workflow_id"]}

    task = runner_submit_task(cache_dir=state_path.parent, run_id=state["run_id"],
                              step="production", fn=_release_on_failure(state_path, work))
    save_state(state_path.with_name("production-task.json"), {"task_path": task["task_path"]})
    return {"workflow_id": state["workflow_id"], "status": task["status"]}


def finance_start_production(publish_date: str, content_part: int = 1, *, aweme_id: str = "",
                             production_source: str = "local_mcp") -> dict:
    """按日期和分片启动或恢复同一生产流程，只返回 workflow_id。"""
    date = calendar_date.fromisoformat(publish_date).isoformat()
    if content_part < 1:
        raise WorkflowStepError("内容分片必须为正整数")
    workflow_id = f"finance-{date.replace('-', '')}-part{content_part}"
    state_path = state_path_for(workflow_id)
    if not state_path.exists():
        normalize_publish_date(date)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(state_path.with_suffix(".lock")):
        if state_path.exists():
            state = read_state(workflow_id)
            if state.get("reservation") and state["stage"] != "completed" and not _renew_source(state)["renewed"]:
                _return_failed_source(state_path)
                state = read_state(workflow_id)
            if aweme_id and state.get("source") and str(state["source"]["aweme_id"]) != aweme_id:
                raise WorkflowStepError("该日期生产任务已绑定其他稿件")
            if state["stage"] == "completed":
                return {"workflow_id": workflow_id, "stage": "completed"}
            if "draft_path" in state:
                return _submit_production(state_path, state, production_source)
        else:
            state = {"workflow_id": workflow_id, "run_id": f"run-{date.replace('-', '')}",
                     "publish_date": date, "content_part": content_part, "stage": "reserving"}
            save_state(state_path, state)
        if "source" not in state:
            selected = drafts.finance_get_source_script(aweme_id)
            state.update({"source": selected["source"], "reservation": selected["reservation"]})
            save_state(state_path, state)
        try:
            state.update(prepare_source_draft(state, date, content_part))
            save_state(state_path, state)
            return _submit_production(state_path, state, production_source)
        except BaseException:
            _return_failed_source(state_path)
            raise


async def _wait_phase(workflow_id: str) -> dict:
    while True:
        result = await asyncio.to_thread(get_production, workflow_id)
        if result.get("done"):
            if result["status"] != "succeeded":
                raise RuntimeError(str(result.get("error")))
            return result["result"]
        await asyncio.sleep(1)


async def run(publish_date: str, content_part: int = 1, *,
              production_source: str = "local_mcp", aweme_id: str = "") -> ProductionResult:
    """读取已定稿内容与分镜图片，完成视频制作和远端交付。

    Args:
        publish_date: 北京时间计划日期，格式为 YYYY-MM-DD。
        content_part: 同一天第几条内容，从 1 开始。
        production_source: 生产来源，local_mcp 或 github_workflow。
        aweme_id: 指定原稿作品编号，留空时领取可用稿件。

    Returns:
        制作结果、远端资产地址和已登记的成片记录。
    """
    started = await asyncio.to_thread(finance_start_production, publish_date, content_part,
                                      aweme_id=aweme_id, production_source=production_source)
    manifest = await _wait_phase(started["workflow_id"])
    return {"manifest": manifest, "r2": manifest["r2"], "production_outputs": manifest["r2"]["production_outputs"]}
