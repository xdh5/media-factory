"""财经作者管理、原稿采集、审核定稿与数据查询。"""

from media_factory_mcp.infrastructure.database._errors import DatabaseRequestError
from media_factory_mcp.infrastructure.database.client import _request


def get_source_script_stats(
    *,
    collection_code: str,
    workflow: str,
    reservation_minutes: int = 120,
) -> dict:
    """统计财经口播稿总数、可用数、占用数和已使用数。"""
    payload = _request(
        "GET",
        "/v1/douyin-research/scripts/stats",
        query={
            "collection_code": collection_code,
            "workflow": workflow,
            "reservation_minutes": reservation_minutes,
        },
    )
    required_counts = ("total_count", "available_count", "reserved_count", "used_count")
    if not isinstance(payload, dict) or any(
        type(payload.get(name)) is not int or payload[name] < 0 for name in required_counts
    ):
        raise DatabaseRequestError("口播稿统计接口缺少有效的数量字段")
    if (
        not isinstance(payload.get("collection_code"), str)
        or not isinstance(payload.get("workflow"), str)
        or type(payload.get("reservation_minutes")) is not int
        or not isinstance(payload.get("checked_at"), str)
    ):
        raise DatabaseRequestError("口播稿统计接口缺少有效的查询信息")
    classified_count = sum(
        payload[name] for name in ("available_count", "reserved_count", "used_count")
    )
    if classified_count + int(payload.get("pending_editorial_count") or 0) != payload["total_count"]:
        raise DatabaseRequestError("口播稿统计接口返回的分类数量与总数不一致")
    return payload


def list_saved_shot_images() -> list[dict]:
    """返回已入库的财经镜头图。"""
    payload = _request("GET", "/v1/finance-generated-images")
    if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
        raise DatabaseRequestError("财经镜头图接口缺少 records 数组")
    return payload["records"]


def save_shot_images(records: list[dict]) -> dict:
    """把生成好的财经镜头图写入图库。"""
    payload = _request(
        "POST",
        "/v1/finance-generated-images/commit",
        body={"records": records},
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
        raise DatabaseRequestError("财经镜头图写入接口缺少 records 数组")
    return payload


def list_used_editorial_drafts(run_ids: list[str]) -> list[dict]:
    """按生产批次读取已使用的财经定稿。"""
    payload = _request(
        "GET", "/v1/finance-editorial-drafts/used",
        query={"run_ids": ",".join(run_ids)},
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
        raise DatabaseRequestError("已使用定稿接口缺少 records 数组")
    return payload["records"]


def list_scenario_quiz_questions(*, days: int = 30) -> list[dict]:
    payload = _request("GET", "/v1/scenario-quiz-questions", query={"days": days})
    if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
        raise DatabaseRequestError("情境测试题库接口缺少 records 数组")
    return payload["records"]


def commit_scenario_quiz_question(record: dict) -> dict:
    payload = _request("POST", "/v1/scenario-quiz-questions/commit", body={"record": record})
    if not isinstance(payload, dict) or not isinstance(payload.get("record"), dict):
        raise DatabaseRequestError("情境测试题库写入接口缺少 record 对象")
    return payload["record"]


def write_editorial_drafts(records: list[dict]) -> dict:
    """保存已经完成校验的财经定稿。"""
    return _request("POST", "/v1/finance-editorial-drafts", body={"records": records})
