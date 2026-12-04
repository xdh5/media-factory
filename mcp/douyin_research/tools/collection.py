"""抖音作者、作品获取与任务查询入口。"""

from tools.task_runner import poll_task
from workflows.finance.errors.exceptions import WorkflowStepError

from ..workflows import source_authors as authors
from ..workflows.collect_author_copies import finance_start_collect_author_copies


def _task(result: dict) -> dict:
    """返回本服务的后台任务查询入口。"""
    return {**result, "poll_tool": "douyin_research_get_task"} if "task_path" in result else result


def finance_manage_authors(action: str = "list", profile_url: str = "", display_name: str = "") -> dict:
    """管理抖音采集作者。action为list、add、remove，增删后返回最新名单。"""
    if action == "list":
        return authors.finance_list_source_authors()
    if action == "add":
        changed = authors.finance_add_source_author(profile_url, display_name)
    elif action == "remove":
        changed = authors.finance_remove_source_author(profile_url)
    else:
        raise WorkflowStepError("作者操作必须为 list、add 或 remove")
    return {**changed, **authors.finance_list_source_authors()}


def finance_start_collection(profile_url: str, count: int) -> dict:
    """获取指定抖音作者的指定条数作品，下载转写后直接保存研究原文。

    按作者获取时提供profile_url（主页、分享口令或账号ID）和count（1到300条），
    按最新作品优先去重选择，不要求作者已加入名单。
    返回任务标识，用douyin_research_get_task读取原文、保存数量和失败明细，无需审核提交。
    """
    if not profile_url.strip() or not 1 <= count <= 300:
        raise WorkflowStepError("请提供作者主页和 1 到 300 的作品条数")
    return _task(finance_start_collect_author_copies(profile_url, count))


def douyin_research_get_task(task_path: str) -> dict:
    """查看下载、转写、作者作品获取或自己账号指标读取的后台进度，完成后读取对应结果。

    先启动下载、转写、作者作品或账号指标任务，再将返回的task_path传给本工具反复查询，
    不要重复启动获取任务。运行中查看progress；done=true表示任务已结束，须继续检查status。
    status=succeeded时，下载任务从result读取video_path；转写任务读取识别原文和校对要求，
    由宿主校对后通过原转写工具保存；作者任务读取原文、实际数量及失败原因。
    自己账号的指标任务读取result.works，其中包含作品信息、发布时间和平台原始指标。
    作者任务的result.completed表示是否达到指定条数，后台结束不代表每条作品都成功或文字已经校对。
    status=failed时读取error中的失败原因。
    """
    return poll_task(task_path=task_path)
