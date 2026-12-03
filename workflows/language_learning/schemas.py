"""语言学习生产工作流的输入与结果结构。"""

from typing import TypedDict

from workflows.language_learning.parameters import VIDEO_FORMATS


class PendingOutput(TypedDict):
    """待生成的一种语言方向与视频格式。"""

    # 待生成内容对应的教学与目标语言方向。
    learning_mode: str
    # 待生成的视频版本。
    video_format: str
    # 待生成的视频分段序号。
    content_part: int


class ProductionPlan(TypedDict):
    """由生产计划步骤返回、供工作流执行的计划。"""

    # 计划生产日期，使用 YYYY-MM-DD 格式。
    publish_date: str
    # 本次选择的目标语言代码。
    target_languages: list[str]
    # 每个目标语言对应的教学语言代码。
    teaching_languages: dict[str, str]
    # 是否还有待制作的成片。
    should_generate: bool
    # 本次尚未生成的语言方向和视频版本。
    pending_outputs: list[PendingOutput]
    # 已有远端地址的成片记录，用于补产时保留。
    completed_outputs: list[dict]
    # 按语言和视频版本计算的计划成片总数。
    desired_output_count: int
    # 已有成片所属的生产批次标识。
    existing_run_id: str
    # 无需生产时返回的说明。
    skip_reason: str


class ProductionResult(TypedDict):
    """工作流完成制作和交付后的结果。"""

    # 本次生产批次标识。
    run_id: str
    # 成片和发布内容的清单。
    manifest: dict
    # 清单及相关文件的远端存储地址。
    r2: dict
    # 已登记的成片数据库记录。
    production_outputs: list[dict]
    # 本批词包的主题。
    topic: str
