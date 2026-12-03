"""查询指定日期的语言视频生产计划与成片。"""

from media_factory_mcp.language_learning.tools.schemas import ProductionCheckResult, PublishDate, TargetLanguages
from workflows.language_learning.parameters import DEFAULT_TARGET_LANGUAGES
from mcp.types import ToolAnnotations
from workflows.language_learning.steps.packs import language_learning_check_production_output

from workflows.language_learning.errors.mapping import _map_error
from ..server import mcp


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
def language_learning_get_production_plan(publish_date: PublishDate, target_languages: TargetLanguages | None = None) -> ProductionCheckResult:
    """检查指定日期和目标语言是否已有成片。任一所选语言已有成片时返回 has_output=true，生产整批跳过；没有成片时制作全部配置版本。"""
    try:
        result = language_learning_check_production_output(
            publish_date,
            target_languages=target_languages or list(DEFAULT_TARGET_LANGUAGES),
        )
        return ProductionCheckResult(**result)
    except Exception as exc:
        raise _map_error(exc) from exc
