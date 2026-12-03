"""语言生产任务状态与成片交付结果。"""

from tools.task_runner import TaskNotFoundError as RunnerTaskNotFoundError, poll_task
from workflows.language_learning.errors.exceptions import TaskNotFoundError
from workflows.language_learning.errors.mapping import _map_error
from media_factory_mcp.language_learning.schemas import LanguageTaskResult, TaskPath, TaskStatusResult


def _task_result(result: dict) -> LanguageTaskResult:
    """将生产和预览结果整理为统一成片回执。"""
    if result.get("preview_only"):
        return LanguageTaskResult(
            run_id=result["run_id"], topic=result["topic"], pack_id=result["pack_id"], preview_only=True,
            words=result["words"], videos=[result["video"]], production_outputs=[], manifest_path=None, manifest_url=None,
        )
    outputs = result["production_outputs"]
    return LanguageTaskResult(
        run_id=result["run_id"], topic=result["topic"], pack_id=None, preview_only=False, words=[],
        videos=result["manifest"]["videos"], production_outputs=outputs["records"] if isinstance(outputs, dict) else outputs,
        manifest_path=result["manifest"]["manifest_path"], manifest_url=result["r2"]["manifest"]["url"],
    )


def language_learning_poll_task(task_path: TaskPath) -> TaskStatusResult:
    """查询已启动的生产或预览任务。返回执行状态、进度和耗时；成功时提供成片、词表与交付地址，失败时提供错误原因。持续查询同一个task_path直到done为true。"""
    try:
        result = poll_task(task_path=task_path)
        if result["result"] is not None:
            result["result"] = _task_result(result["result"])
        return TaskStatusResult(**result)
    except RunnerTaskNotFoundError as exc:
        raise TaskNotFoundError(str(exc), {"task_path": task_path}) from exc
