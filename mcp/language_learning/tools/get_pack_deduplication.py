"""查询制作词包所需的主题与词汇去重信息。"""

from media_factory_mcp.language_learning.services.packs import list_language_learning_pack_topics
from media_factory_mcp.language_learning.tools.schemas import PackDeduplication, TargetLanguages
from media_factory_mcp.language_learning.services.vocabulary import list_recent_words
from mcp.types import ToolAnnotations
from tools.cloudflare.database.topic_history import list_recent_topics
from workflows.language_learning.infrastructure.languages import normalize_target_languages
from tools.cloudflare.database._constants import DEFAULT_DEDUPLICATION_DAYS
from workflows.language_learning.infrastructure.vocabulary import DEFAULT_WORD_HISTORY_DAYS
from workflows.language_learning.steps.files import WORKFLOW_ID
from media_factory_mcp.language_learning.services.vocabulary import MINIMUM_NEW_PACK_WORDS

from workflows.language_learning.errors.mapping import _map_error
from ..server import mcp


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
def language_learning_get_pack_deduplication(target_languages: TargetLanguages) -> PackDeduplication:
    """制作新词包前按target_languages查询选题与词汇去重信息。返回已入库主题、近期已使用主题和英语词汇、各自统计天数及每包最低新词数量，供宿主选择主题和编写词表。"""
    try:
        target_languages = normalize_target_languages(target_languages)
        return PackDeduplication(
            recent_topics=[row["topic"] for row in list_recent_topics(WORKFLOW_ID, DEFAULT_DEDUPLICATION_DAYS)],
            pack_topics=list_language_learning_pack_topics(target_languages),
            deduplication_days=DEFAULT_DEDUPLICATION_DAYS,
            recent_words=list_recent_words(), word_history_days=DEFAULT_WORD_HISTORY_DAYS,
            minimum_new_words=MINIMUM_NEW_PACK_WORDS,
        )
    except Exception as exc:
        raise _map_error(exc) from exc
