"""语言完整生产任务的 MCP 接口。"""
from workflows.language_learning.production import start_production, start_existing_preview, deliver_existing_preview


def language_learning_start_production(publish_date: str) -> dict:
    """启动语言生产 workflow，查询返回的 task_path 获取交付结果。"""
    return start_production(publish_date)


def language_learning_start_existing_preview(publish_date: str, learning_mode: str = "en-zh", video_format: str = "quiz", tts_provider: str = "edge") -> dict:
    """从日期原词包制作本地验收片，不上传或登记发布产物。"""
    return start_existing_preview(publish_date, learning_mode, video_format, tts_provider)


def language_learning_deliver_existing_preview(task_path: str) -> dict:
    """将已验收的原词包预览上传并更新正式成片登记。"""
    return deliver_existing_preview(task_path)
