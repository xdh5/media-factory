"""启动语言视频的完整生产与交付。"""

from media_factory_mcp.language_learning.tools.schemas import PublishDate, TargetLanguages, TaskSubmission
from mcp.types import ToolAnnotations
from workflows.language_learning.workflow import start_production
from ..server import mcp


@mcp.tool(annotations=ToolAnnotations(openWorldHint=True))
def language_learning_start_production(publish_date: PublishDate, target_languages: TargetLanguages | None = None) -> TaskSubmission:
    """按计划日期启动生产。target_languages 默认中文和韩语，也可传已配置语言代码；每种语言制作 parameters.py 中配置的视频版本。返回后台任务路径，用 poll_task 查询结果。"""
    return TaskSubmission(**start_production(publish_date, target_languages))
