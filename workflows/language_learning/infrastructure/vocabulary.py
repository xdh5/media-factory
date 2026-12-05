"""语言词汇历史查询与成片词表登记。"""

from tools.cloudflare.database._errors import DatabaseRequestError
from tools.cloudflare.database.client import _request
from tools.cloudflare.database.topic_history import _topic_record, _commit_topic_record
from workflows.language_learning.steps.files import WORKFLOW_ID

# 语言词包统计已使用词汇的时间范围。
DEFAULT_WORD_HISTORY_DAYS = 100


def list_recent_words(days: int = DEFAULT_WORD_HISTORY_DAYS) -> list[str]:
    """查询指定天数内已经使用过的英语词汇。"""
    payload = _request("GET", "/v1/words/recent", query={"days": days})
    if not isinstance(payload, dict) or not isinstance(payload.get("words"), list):
        raise DatabaseRequestError("单词历史接口缺少 words 数组")
    return [str(item) for item in payload["words"]]


def record_vocabulary_usage(topic: str, publication_id: str, *, days: int,
                            entries: list[dict], history_days: int,
                            minimum_new_words: int) -> dict:
    """将语言话题与实际词表一次性入库，按新词门槛检查重复词汇。"""
    if history_days < 1 or minimum_new_words < 1:
        raise ValueError("词汇历史天数和最低新词数量必须为正整数")
    record = _topic_record(WORKFLOW_ID, topic, publication_id, days)
    record.update(entries=entries, history_days=history_days, minimum_new_words=minimum_new_words)
    return _commit_topic_record(record)
