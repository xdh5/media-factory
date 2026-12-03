"""查询指定日期的语言视频生产计划与成片。"""

from media_factory_mcp.language_learning.tools.schemas import ProductionPlanResult, PublishDate, TargetLanguages
from workflows.language_learning.parameters import DEFAULT_TARGET_LANGUAGES
from mcp.types import ToolAnnotations
from tools.database.production_records import list_production_outputs
from workflows.language_learning.config import WORKFLOW_ID, normalize_publish_date
from workflows.language_learning.steps.packs import language_learning_get_production_plan as build_production_plan

from workflows.language_learning.errors.mapping import _map_error
from ..server import mcp


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
def language_learning_get_production_plan(publish_date: PublishDate, target_languages: TargetLanguages | None = None) -> ProductionPlanResult:
    """查询指定日期的成片生产计划。target_languages 默认取 production parameters 中的语言列表，也可传已配置语言代码。返回所选语言的待制版本和已有成片。"""
    try:
        publish_date = normalize_publish_date(publish_date)
        outputs = list_production_outputs(publish_date=publish_date, business_line=WORKFLOW_ID)
        return ProductionPlanResult(
            production_plan=build_production_plan(publish_date, target_languages=target_languages or list(DEFAULT_TARGET_LANGUAGES), production_outputs=outputs),
            production_outputs=outputs,
        )
    except Exception as exc:
        raise _map_error(exc) from exc
