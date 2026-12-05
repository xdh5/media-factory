"""通过 Cloudflare D1 在时间窗口内查询和登记话题使用记录。"""

from __future__ import annotations

import hashlib
import re
import unicodedata

from .client import _request
from ._constants import DEFAULT_DEDUPLICATION_DAYS
from ._errors import DatabaseConflictError, TopicParameterError, DuplicateTopicError


def _validate_text(value: str, parameter: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TopicParameterError(parameter, f"{parameter} 必须是非空字符串")
    return value.strip()


def _validate_days(days: int) -> int:
    if isinstance(days, bool) or not isinstance(days, int) or days < 1:
        raise TopicParameterError("days", "days 必须是大于等于 1 的整数")
    return days


def _fingerprint(topic: str) -> str:
    normalized = unicodedata.normalize("NFKC", topic).lower()
    normalized = re.sub(r"[^\w\u4e00-\u9fff]+", "", normalized)
    if not normalized:
        raise TopicParameterError("topic", "topic 规范化后为空，请提供包含文字或数字的话题")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def list_recent_topics(workflow: str, days: int = DEFAULT_DEDUPLICATION_DAYS) -> list[dict]:
    """查询指定业务线近期占用的话题。"""
    payload = _request("GET", "/v1/topics", query={"workflow": _validate_text(workflow, "workflow"), "days": _validate_days(days)})
    return payload["records"]


def _topic_record(workflow: str, topic: str, publication_id: str, days: int) -> dict:
    """校验并组装话题登记字段。"""
    topic = _validate_text(topic, "topic")
    return {
        "workflow": _validate_text(workflow, "workflow"), "topic": topic,
        "publication_id": _validate_text(publication_id, "publication_id"),
        "fingerprint": _fingerprint(topic), "days": _validate_days(days),
    }


def _commit_topic_record(record: dict) -> dict:
    """提交话题记录，并转换话题重复错误。"""
    try:
        return _request("POST", "/v1/publications/commit", body=record)
    except DatabaseConflictError as exc:
        if exc.remote_code == "DUPLICATE_TOPIC":
            raise DuplicateTopicError(exc.message, exc.details) from exc
        raise


def record_topic_usage(workflow: str, topic: str, publication_id: str, *,
                       days: int = DEFAULT_DEDUPLICATION_DAYS) -> dict:
    """按业务标识和去重天数登记话题，重复提交同一编号不会重复写入。"""
    return _commit_topic_record(_topic_record(workflow, topic, publication_id, days))
