"""财经生产阶段实现与完整编排。"""
from __future__ import annotations
import asyncio
import json
import re
from datetime import date as calendar_date
from filelock import FileLock
from pathlib import Path
from functools import wraps
from threading import Event, Thread
from .tools import drafts as a, assemble_finance_video as d
from workflows.finance.parameters import MATERIAL_GENERATED_IMAGES, SOURCE_RESERVATION_MINUTES, normalize_publish_date, production_dirs
from workflows.finance.errors.exceptions import WorkflowStepError
from media_factory_mcp.infrastructure.task_runner import submit_task as runner_submit_task
from workflows.finance.tools.storyboard import prepare_storyboard
from workflows.finance.tools.assemble_finance_video import upload_finance_assets_to_r2
from media_factory_mcp.infrastructure.task_runner import poll_task
from workflows.finance.tools.storyboard_images import restore_storyboard_images
from workflows.finance.infrastructure.scripts import release_source_script, renew_source_script

def finance_get_config():
    return a.finance_get_production_config()


def _state_path(workflow_id: str) -> Path:
    match = re.fullmatch(r"finance-(\d{8})-part([1-9]\d*)", workflow_id)
    if match is None:
        raise WorkflowStepError("workflow_id 格式必须为 finance-YYYYMMDD-partN")
    cache_root, _ = production_dirs(f"run-{match[1]}", int(match[2]))
    return cache_root / "production-workflow.json"


def _read_state(workflow_id: str) -> dict:
    return json.loads(_state_path(workflow_id).read_text(encoding="utf-8"))


def _return_failed_source(state_path: Path) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if not state.get("reservation"):
        return
    released = release_source_script(aweme_id=str(state["source"]["aweme_id"]), workflow="finance",
                                    reservation_token=str(state["reservation"]["reservation_token"]))
    if not released["used"]:
        for key in ("source", "reservation", "draft_path", "storyboard_context", "material_manifest_path"):
            state.pop(key, None)
        state["stage"] = "reserving"
        _save_state(state_path, state)


def _release_on_failure(state_path: Path, work):
    @wraps(work)
    def wrapped(*args, **kwargs):
        stopped = Event()
        def renew():
            while not stopped.wait(300):
                state = json.loads(state_path.read_text(encoding="utf-8"))
                try:
                    result = _renew_source(state)
                except Exception as error:
                    print(f"稿件占用续期失败：{error}", flush=True)
                    return
                if not result["renewed"]:
                    return
        heartbeat = Thread(target=renew, daemon=True)
        heartbeat.start()
        try:
            return work(*args, **kwargs)
        except BaseException:
            _return_failed_source(state_path)
            raise
        finally:
            stopped.set()
            heartbeat.join()
    return wrapped


def _renew_source(state: dict) -> dict:
    return renew_source_script(aweme_id=str(state["source"]["aweme_id"]), workflow="finance",
                               reservation_token=str(state["reservation"]["reservation_token"]),
                               reservation_minutes=SOURCE_RESERVATION_MINUTES)


def _submit_production(state_path: Path, state: dict, production_source: str) -> dict:
    config = finance_get_config()

    def work(progress=None):
        from workflows.finance.tools.materials import prepare_image_materials

        current = _read_state(state["workflow_id"])
        draft = json.loads(Path(current["draft_path"]).read_text(encoding="utf-8"))
        image_root = state_path.parent / "generated-images"
        image_root.mkdir(parents=True, exist_ok=True)
        if progress:
            progress("从 R2 下载定稿分镜图片")
        restored = restore_storyboard_images(draft["source_aweme_id"], draft["storyboard"], image_root)
        shot_count = len([row for row in draft["storyboard"].splitlines() if row.strip()])
        shot_ids = [f"shot-{i:03d}" for i in range(1, shot_count + 1)]
        missing = [shot_id for shot_id in shot_ids if shot_id not in restored]
        if missing:
            raise WorkflowStepError("定稿分镜图片未齐全，请先生成并登记：" + "、".join(missing))
        if progress:
            progress("准备配音和分镜时间轴")
        current["stage"] = "preparing"
        _save_state(state_path, current)
        prepare_storyboard(current["draft_path"], tts_config=config["tts_config"],
                           material_strategy=MATERIAL_GENERATED_IMAGES)
        materials = prepare_image_materials(current["draft_path"], [restored[shot_id] for shot_id in shot_ids])
        current.update({"material_manifest_path": materials["manifest_path"], "stage": "rendering"})
        _save_state(state_path, current)
        result = d._finish_video_and_commit_source_usage(current["draft_path"],
            production_config=config["production_config"], material_manifest_path=materials["manifest_path"],
            production_source=production_source, progress=progress)
        if progress:
            progress("上传成片和发布资产到 R2")
        remote = upload_finance_assets_to_r2(result["manifest_path"])
        current["stage"] = "completed"
        _save_state(state_path, current)
        return {**result, "r2": remote, "stage": "completed", "workflow_id": current["workflow_id"]}

    task = runner_submit_task(cache_dir=state_path.parent, run_id=state["run_id"],
                              step="production", fn=_release_on_failure(state_path, work))
    _save_state(state_path.with_name("production-task.json"), {"task_path": task["task_path"]})
    return {"workflow_id": state["workflow_id"], "status": task["status"]}


def finance_start_production(publish_date: str, content_part: int = 1, *, aweme_id: str = "",
                             production_source: str = "local_mcp") -> dict:
    """按日期和分片启动或恢复同一生产流程，只返回 workflow_id。"""
    date = calendar_date.fromisoformat(publish_date).isoformat()
    if content_part < 1:
        raise WorkflowStepError("内容分片必须为正整数")
    workflow_id = f"finance-{date.replace('-', '')}-part{content_part}"
    state_path = _state_path(workflow_id)
    if not state_path.exists():
        normalize_publish_date(date)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(state_path.with_suffix(".lock")):
        if state_path.exists():
            state = _read_state(workflow_id)
            if state.get("reservation") and state["stage"] != "completed" and not _renew_source(state)["renewed"]:
                _return_failed_source(state_path)
                state = _read_state(workflow_id)
            if aweme_id and state.get("source") and str(state["source"]["aweme_id"]) != aweme_id:
                raise WorkflowStepError("该日期生产任务已绑定其他稿件")
            if state["stage"] == "completed":
                return {"workflow_id": workflow_id, "stage": "completed"}
            if "draft_path" in state:
                return _submit_production(state_path, state, production_source)
        else:
            state = {"workflow_id": workflow_id, "run_id": f"run-{date.replace('-', '')}",
                     "publish_date": date, "content_part": content_part, "stage": "reserving"}
            _save_state(state_path, state)
        if "source" not in state:
            selected = a.finance_get_source_script(aweme_id)
            state.update({"source": selected["source"], "reservation": selected["reservation"]})
            _save_state(state_path, state)
        try:
            source, reservation = state["source"], state["reservation"]
            if aweme_id and str(source["aweme_id"]) != aweme_id:
                raise WorkflowStepError("稿件领取接口未返回指定稿件，请检查数据 API 部署版本")
            editorial = next(row["editorial"] for row in a.list_editorial_drafts(False)["records"]
                             if row["aweme_id"] == source["aweme_id"])
            if editorial.get("storyboard_status") == "pending":
                raise WorkflowStepError("正文已更新，分镜待同步，暂不能生产")
            cover_images = editorial.get("cover_images", {})
            if set(cover_images) != {"landscape", "portrait", "widescreen"} or any(
                    (asset["title"], asset["short_title"]) != (editorial["title"], editorial["short_title"])
                    for asset in cover_images.values()):
                raise WorkflowStepError("稿件缺少与当前标题一致的4:3、3:4、16:9三种比例封面成图，请由宿主完成封面生图并登记")
            if any(not editorial.get(key) for key in ('youtube_short_selection', 'youtube_description', 'youtube_hashtags')):
                raise WorkflowStepError('稿件缺少YouTube切片选择、长视频说明或10个标签，请宿主按Meta提示词补全定稿')
            draft = a.finance_save_draft(
                **{key: editorial[key] for key in ("topic", "article", "storyboard", "title", "short_title", "hashtags",
                   "cover_lines", "cover_highlights", "source_hook", "db_source_hook")},
                source_aweme_id=str(source["aweme_id"]), source_reservation_token=str(reservation["reservation_token"]),
                publish_date=date, content_part=content_part)
            draft_path = Path(draft["draft_path"])
            saved_draft = json.loads(draft_path.read_text(encoding="utf-8"))
            saved_draft["cover_images"] = cover_images
            saved_draft["ssml"] = editorial.get("ssml")
            saved_draft["micro_summary"] = editorial.get("micro_summary", "")
            for key in ("youtube_short_selection", "youtube_description", "youtube_hashtags"):
                saved_draft[key] = editorial[key]
            draft_path.write_text(json.dumps(saved_draft, ensure_ascii=False, indent=2), encoding="utf-8")
            state.update({"draft_path": draft["draft_path"], "stage": "preparing"})
            _save_state(state_path, state)
            return _submit_production(state_path, state, production_source)
        except BaseException:
            _return_failed_source(state_path)
            raise


def get_production(workflow_id: str) -> dict:
    """通过流程 ID 查询当前任务，不向调用方暴露内部状态和稿件路径。"""
    state = _read_state(workflow_id)
    task_file = _state_path(workflow_id).with_name("production-task.json")
    if not task_file.exists():
        return {"workflow_id": workflow_id, "stage": state["stage"], "done": False}
    task = poll_task(task_path=json.loads(task_file.read_text(encoding="utf-8"))["task_path"])
    return {key: value for key, value in task.items() if key != "task_path"} | {
        "workflow_id": workflow_id, "stage": state["stage"]}


async def _wait_phase(workflow_id: str) -> dict:
    while True:
        result = await asyncio.to_thread(get_production, workflow_id)
        if result.get("done"):
            if result["status"] != "succeeded":
                raise RuntimeError(str(result.get("error")))
            return result["result"]
        await asyncio.sleep(1)


def _save_state(path: Path, state: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


async def run(publish_date: str, content_part: int = 1, *,
              production_source: str = "local_mcp", aweme_id: str = "") -> dict:
    """读取定稿和 R2 分镜图片，等待完整生产交付。"""
    started = await asyncio.to_thread(finance_start_production, publish_date, content_part,
                                      aweme_id=aweme_id, production_source=production_source)
    manifest = await _wait_phase(started["workflow_id"])
    return {"manifest": manifest, "r2": manifest["r2"], "production_outputs": manifest["r2"]["production_outputs"]}
