"""通用发布任务的提交和进度查询。"""

from .publisher import prepare_requests, publish_request
from .batch_jobs import launch_batch, read_batch, batch_summary
from .concurrency import publication_lock_keys, publication_slot
from .publications import validate_prepared_publications


def start_batch(prepared: dict) -> dict:
    """接收完整准备结果，后台统一检查账号、发送内容并自动保存回执。"""
    validate_prepared_publications(prepared)
    publications = prepared["publications"]
    if not publications:
        return {"status": "skipped", "notice": "所选内容均已发布或预约，无需再次发送"}
    plans = prepare_requests(publications)
    groups = sorted({plan["request"]["account_group"] for plan in plans})
    result = launch_batch({"publications": publications, "records": prepared["records"],
                           "existing": prepared["existing"], "account_groups": groups})
    return {**result,"all_accounts_ready":None,"notice":"发布任务已创建，后台先检查全部目标账号，通过后开始发布"}


def execute_publications(publications: list[dict], progress=None, ready=None, before_publish=None):
    """后台任务和自动任务共用执行入口，全部账号通过后才发送第一条。"""
    if progress:
        progress("正在检查本次全部目标账号")
    plans = prepare_requests(publications, verify=True, progress=progress)
    if ready:
        ready()
    if progress:
        progress("**全部账号已登录，开始发布**")
    for index, plan in enumerate(plans):
        if progress:
            progress(f"正在处理第{index + 1}/{len(plans)}份发布清单")
        keys = {key for account in plan["accounts"] for key in publication_lock_keys(account)}
        # 调用方保存本条回执后才释放锁，避免另一任务在回执入库前重复发送。
        with publication_slot(tuple(keys)):
            if before_publish is not None and not before_publish(index):
                yield index, {"status": "skipped", "published": [], "failed": [], "skipped": True}
            else:
                yield index, publish_request(plan, progress)


def batch_status(job_path: str, detailed: bool = False) -> dict:
    """读取任务进度，完整结果包含 Publisher 的原始回执。"""
    data = read_batch(job_path)
    return data if detailed else batch_summary(data)
