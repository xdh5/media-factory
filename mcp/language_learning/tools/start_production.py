"""启动语言视频的完整生产与交付。"""

from media_factory_mcp.language_learning.tools.schemas import PublishDate, TargetLanguages, TaskSubmission
from mcp.types import ToolAnnotations
from workflows.language_learning.workflow import start_production
from ..server import mcp


@mcp.tool(annotations=ToolAnnotations(openWorldHint=True))
def language_learning_start_production(publish_date: PublishDate, target_languages: TargetLanguages | None = None) -> TaskSubmission:
    """按计划日期生产所选语言的全部版本。已有成片时整批跳过；失败后再次启动会创建新任务，从头执行。"""
    return TaskSubmission(**start_production(publish_date, target_languages))
