"""读取制作词包所需的历史词库。"""

from media_factory_mcp.infrastructure.database._errors import DatabaseError
from media_factory_mcp.infrastructure.database._constants import DEFAULT_WORD_HISTORY_DAYS
from workflows.language_learning.errors.exceptions import VocabularyHistoryError
from media_factory_mcp.language_learning.services.packs import list_recent_words as records_list_recent_words

# 词包素材流程使用的固定词数和去重门槛。
PACK_WORD_COUNT = 10
MINIMUM_NEW_PACK_WORDS = (PACK_WORD_COUNT + 1) // 2


def list_recent_words() -> list[str]:
    """返回D1最近一百天使用过的英语词汇。"""
    try:
        return records_list_recent_words(DEFAULT_WORD_HISTORY_DAYS)
    except DatabaseError as exc:
        raise VocabularyHistoryError(
            f"读取 Cloudflare D1 最近 {DEFAULT_WORD_HISTORY_DAYS} 天单词历史失败：{exc.message}", exc.details,
        ) from exc
