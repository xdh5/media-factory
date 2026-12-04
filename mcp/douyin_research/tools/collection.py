"""抖音作者、采集审核与任务查询入口。"""

from tools.task_runner import poll_task
from workflows.finance.errors.exceptions import WorkflowStepError

from ..schemas.collection import CopyReview
from ..workflows import source_authors as authors
from ..workflows.collect_copy import finance_start_collect_copy
from ..workflows.collect_author_copies import finance_start_collect_author_copies
from ..workflows.copy_review import finance_submit_copy_reviews, finance_start_continue_collect_author_copies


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


def finance_start_collection(share_text: str = "", profile_url: str = "", count: int = 0, context_path: str = "") -> dict:
    """采集单条分享链接，或指定作者的作品，或继续原任务，三选一。

    按作者采集时同时提供profile_url（作者主页、分享口令或账号ID）和count（1到300条），
    按最新作品优先去重采集，不要求作者已加入名单；其他模式不传count。
    返回任务标识，用douyin_research_get_task读取原文和审核要求，尚未入库。
    """
    if sum((bool(share_text), bool(profile_url), bool(context_path))) != 1:
        raise WorkflowStepError("必须且只能提供作品分享链接、作者主页或续采上下文")
    if profile_url:
        if not 1 <= count <= 300:
            raise WorkflowStepError("指定作者时须提供 1 到 300 的采集条数")
        return _task(finance_start_collect_author_copies(profile_url, count))
    if count != 0:
        raise WorkflowStepError("采集条数只能与指定作者一起提供")
    if context_path:
        return _task(finance_start_continue_collect_author_copies(context_path))
    if share_text:
        return _task(finance_start_collect_copy(share_text, "财经"))


def finance_finalize_collection(context_path: str, reviews: list[CopyReview]) -> dict:
    """校验并保存宿主审核的原文和定稿。要稿入库，弃稿记录原因；配额不足自动返回续采任务，直至completed=true。"""
    result = finance_submit_copy_reviews(context_path, reviews)
    if result.get("needs_more"):
        result["continuation"] = _task(finance_start_continue_collect_author_copies(context_path))
    return result


def douyin_research_get_task(task_path: str) -> dict:
    """查询原采集任务。done=true时检查status，成功读取result；result.completed=true才代表采集配额已完成。"""
    result = poll_task(task_path=task_path)
    if isinstance(result.get("result"), dict):
        result["result"] = _task(result["result"])
    return result
