"""读取制作词包所需的历史词库。"""

from tools.database._errors import DatabaseError
from workflows.language_learning.parameters import WORD_HISTORY_DAYS
from workflows.language_learning.errors.exceptions import VocabularyHistoryError
from media_factory_mcp.language_learning.infrastructure.packs import list_recent_words as records_list_recent_words


def list_recent_words() -> list[str]:
    """返回D1最近一百天使用过的英语词汇。"""
    try:
        return records_list_recent_words(WORD_HISTORY_DAYS)
    except DatabaseError as exc:
        raise VocabularyHistoryError(
            f"读取 Cloudflare D1 最近 {WORD_HISTORY_DAYS} 天单词历史失败：{exc.message}", exc.details,
        ) from exc
