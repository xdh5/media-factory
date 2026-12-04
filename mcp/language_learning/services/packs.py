"""语言预制词包入库与词汇历史接口。"""

from media_factory_mcp.infrastructure.database._errors import DatabaseRequestError
from media_factory_mcp.infrastructure.database.client import _request


def list_recent_words(days: int) -> list[str]:
    payload = _request("GET", "/v1/words/recent", query={"days": days})
    if not isinstance(payload, dict) or not isinstance(payload.get("words"), list):
        raise DatabaseRequestError("单词历史接口缺少 words 数组")
    return [str(item) for item in payload["words"]]


def list_language_learning_pack_topics(target_languages: list[str]) -> list[str]:
    """读取 D1 中所有已入库预制图包的主题。"""
    payload = _request("GET", "/v1/language-learning-packs/topics", query={"target_languages": ",".join(target_languages)})
    if not isinstance(payload, dict) or not isinstance(payload.get("topics"), list):
        raise DatabaseRequestError("语言词包主题接口缺少 topics 数组")
    return payload["topics"]


def commit_language_learning_pack(pack: dict) -> dict:
    """写入一个已验收的语言学习词包。"""
    payload = _request("POST", "/v1/language-learning-packs/commit", body={"pack": pack})
    if not isinstance(payload, dict) or not isinstance(payload.get("pack"), dict):
        raise DatabaseRequestError("语言词包写入接口缺少 pack 对象")
    return payload["pack"]
