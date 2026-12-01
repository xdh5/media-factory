"""优秀稿件全文存取，宿主按标题选稿后读取完整正文。"""

from tools.database.client import _request


def finance_list_writing_cases(cursor: str = "", limit: int = 100) -> dict:
    """列出案例ID、标题和正文长度供宿主选择，不搜索或返回片段。"""
    return _request("GET", "/v1/finance-writing-cases", query={"cursor": cursor, "limit": limit})


def finance_get_writing_case(case_id: str) -> dict:
    """读取选中案例的完整原文及来源元数据。"""
    return _request("GET", "/v1/finance-writing-cases", query={"id": case_id})


def finance_save_writing_cases(records: list[dict]) -> dict:
    """保存宿主审核的完整原文，每篇包含id、title、content、metadata。"""
    return _request("POST", "/v1/finance-writing-cases", body={"records": records})


def finance_start_collect_writing_cases(profile_url: str, count: int = 50, min_likes: int = 800, scan_limit: int = 200) -> dict:
    """按作者主页与真实点赞准备完整原文，宿主审核后保存；用finance_get_task查询。"""
    import time
    from tools.paths import PROJECT_CACHE_ROOT
    from tools.task_runner import submit_task
    from .writing_case_collection import collect_writing_cases

    if not 1 <= count <= 100 or not 1 <= scan_limit <= 1000 or min_likes < 0:
        raise ValueError("count必须为1～100，scan_limit为1～1000，min_likes不能小于0")
    run_id = f"writing-cases-{time.time_ns()}"
    directory = PROJECT_CACHE_ROOT / "writing-cases" / run_id
    def work(progress=None):
        return collect_writing_cases(profile_url, count, min_likes, scan_limit, directory, progress)
    return {**submit_task(cache_dir=directory, run_id=run_id, step="collect_writing_cases", fn=work),
            "poll_tool": "finance_get_task"}
