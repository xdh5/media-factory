"""语言生产任务状态与成片交付结果。"""

from media_factory_mcp.infrastructure.task_runner import TaskNotFoundError as RunnerTaskNotFoundError, poll_task
from workflows.language_learning.errors.exceptions import TaskNotFoundError
from workflows.language_learning.errors.mapping import _map_error
from media_factory_mcp.language_learning.tools.schemas import LanguageTaskResult, TaskPath, TaskStatusResult
from mcp.types import ToolAnnotations
from ..server import mcp


def _task_result(result: dict) -> LanguageTaskResult:
    """将生产结果整理为成片交付回执。"""
    outputs = result["production_outputs"]
    return LanguageTaskResult(
        run_id=result["run_id"], topic=result["topic"],
        videos=result["manifest"]["videos"], production_outputs=outputs["records"] if isinstance(outputs, dict) else outputs,
        manifest_path=result["manifest"]["manifest_path"], manifest_url=result["r2"]["manifest"]["url"],
    )


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
def language_learning_poll_task(task_path: TaskPath) -> TaskStatusResult:
    """查询已启动的生产任务。返回执行状态、进度和耗时；成功时提供成片与交付地址，失败时提供错误原因。持续查询同一个task_path直到done为true。"""
    try:
        result = poll_task(task_path=task_path)
        if result["result"] is not None:
            result["result"] = _task_result(result["result"])
        return TaskStatusResult(**result)
    except RunnerTaskNotFoundError as exc:
        raise TaskNotFoundError(str(exc), {"task_path": task_path}) from exc
