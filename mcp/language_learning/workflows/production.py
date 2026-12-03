"""语言视频完整生产与原词包预览交付接口。"""

from typing import Annotated, Literal

from pydantic import Field

from media_factory_mcp.language_learning.schemas import (
    LearningMode, PreviewDeliveryResult, PublishDate, TaskPath, TaskSubmission, VideoFormat,
)
from workflows.language_learning.production import start_production, start_existing_preview, deliver_existing_preview


def language_learning_start_production(publish_date: PublishDate) -> TaskSubmission:
    """为指定计划日期启动视频生产：领取库存词包、拼卡、配音、生成中英与韩英原版及问答版，上传并登记成片。返回后台任务路径；已有完整成片时返回跳过原因。用poll_task查询交付结果。"""
    return TaskSubmission(**start_production(publish_date))


def language_learning_start_existing_preview(
    publish_date: PublishDate,
    learning_mode: Annotated[LearningMode, Field(description="预览语言方向：en-zh为中英，en-ko为韩英")] = "en-zh",
    video_format: Annotated[VideoFormat, Field(description="预览版本：standard为原版，quiz为倒计时问答版")] = "quiz",
    tts_provider: Annotated[Literal["edge", "azure"], Field(description="预览使用的语音合成服务")] = "edge",
) -> TaskSubmission:
    """使用指定日期绑定的原词包重新制作一个语言方向、一个版本的本地预览。返回后台任务路径，用poll_task取得预览；宿主验收后可调用deliver_existing_preview正式交付。"""
    return TaskSubmission(**start_existing_preview(publish_date, learning_mode, video_format, tts_provider))


def language_learning_deliver_existing_preview(task_path: TaskPath) -> PreviewDeliveryResult:
    """将宿主已验收的成功预览上传到远端存储，并更新对应版本的正式成片登记。传入预览任务路径，返回交付清单地址、上传文件和成片记录。"""
    result = deliver_existing_preview(task_path)
    outputs = result["production_outputs"]
    result["production_outputs"] = outputs["records"] if isinstance(outputs, dict) else outputs
    return PreviewDeliveryResult(**result)
