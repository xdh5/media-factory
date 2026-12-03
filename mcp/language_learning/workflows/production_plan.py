"""统一查询生产配置、词库和指定日期的生产状态。"""

from typing import Annotated

from pydantic import Field

from media_factory_mcp.language_learning.infrastructure.packs import list_language_learning_pack_topics
from media_factory_mcp.language_learning.schemas import LanguageLearningContext, PublishDate
from media_factory_mcp.language_learning.services.vocabulary import list_recent_words
from tools.database.production_records import list_production_outputs
from tools.database.topic_history import list_recent_topics
from workflows.language_learning.parameters import (
    MINIMUM_NEW_WORDS, TOPIC_DEDUPLICATION_DAYS, WORD_HISTORY_DAYS, WORKFLOW_ID,
)
from workflows.language_learning.tools.packs import (
    language_learning_get_automation_plan, language_learning_get_production_config,
)

from .tasks import _map_error


def language_learning_get_context(
    publish_date: Annotated[PublishDate | None, Field(description="可选的北京时间计划发布日期，格式为YYYY-MM-DD；填写后同时查询该日期的计划和成片")] = None,
) -> LanguageLearningContext:
    """制作词包或视频前查询统一生产参数、已入库主题和近期词库。指定publish_date时同时返回该日期的生产计划与全部成片记录，用于判断是否需要补产或交付。"""
    try:
        plan = language_learning_get_automation_plan(publish_date) if publish_date else None
        outputs = list_production_outputs(publish_date=publish_date, business_line=WORKFLOW_ID) if publish_date else []
        return LanguageLearningContext(
            production_config=language_learning_get_production_config(),
            recent_topics=[row["topic"] for row in list_recent_topics(WORKFLOW_ID, TOPIC_DEDUPLICATION_DAYS)],
            pack_topics=list_language_learning_pack_topics(),
            deduplication_days=TOPIC_DEDUPLICATION_DAYS,
            recent_words=list_recent_words(), word_history_days=WORD_HISTORY_DAYS,
            minimum_new_words=MINIMUM_NEW_WORDS, production_plan=plan, production_outputs=outputs,
        )
    except Exception as exc:
        raise _map_error(exc) from exc
