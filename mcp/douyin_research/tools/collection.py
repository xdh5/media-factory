"""抖音作者、作品获取与任务查询入口。"""

from tools.task_runner import poll_task
from workflows.finance.errors.exceptions import WorkflowStepError

from ..workflows import source_authors as authors
from ..workflows.collect_copy import finance_start_collect_copy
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


def finance_start_collection(share_text: str = "", profile_url: str = "", count: int = 0) -> dict:
    """获取单条作品，或指定作者的指定条数作品，下载转写后直接保存研究原文。

    按作者获取时提供profile_url（主页、分享口令或账号ID）和count（1到300条），
    按最新作品优先去重选择，不要求作者已加入名单；单条链接不传count。
    返回任务标识，用douyin_research_get_task读取原文、保存数量和失败明细，无需审核提交。
    """
    if bool(share_text) == bool(profile_url):
        raise WorkflowStepError("必须且只能提供作品分享链接或作者主页")
    if profile_url:
        if not 1 <= count <= 300:
            raise WorkflowStepError("指定作者时须提供 1 到 300 的作品条数")
        return _task(finance_start_collect_author_copies(profile_url, count))
    if count != 0:
        raise WorkflowStepError("作品条数只能与指定作者一起提供")
    return _task(finance_start_collect_copy(share_text))


def douyin_research_get_task(task_path: str) -> dict:
    """查看作品下载、转写和入库的执行进度，完成后读取研究原文与保存结果。

    获取作品是后台任务。先调用finance_start_collection，再将返回的task_path传给本工具反复查询，
    不要重复启动获取任务。运行中查看progress；done=true表示任务已结束，须继续检查status。
    status=succeeded时，从result读取作品原文、实际获取和入库数量、重复数量及逐条失败原因；
    result.completed表示是否达到指定条数，后台任务结束不代表每条作品都已成功。
    status=failed时读取error中的失败原因。
    """
    return poll_task(task_path=task_path)
