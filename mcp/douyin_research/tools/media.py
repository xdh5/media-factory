"""多站点下载与本地视频转写的独立入口。"""

from uuid import uuid4

from media_factory_mcp.douyin_research.services.download_video import download
from media_factory_mcp.infrastructure.paths import PROJECT_CACHE_ROOT
from media_factory_mcp.infrastructure.task_runner import submit_task
from workflows.finance.errors.exceptions import WorkflowStepError

from ..services.transcription import transcribe_media, save_corrected_transcription


def douyin_research_download_video(share_text: str, output_path: str = "") -> dict:
    """只下载视频，不转写、不改文案、不写数据库。

    share_text为平台分享文字或视频链接；支持现有下载器的抖音、快手、B站、微博、小红书、
    YouTube、TikTok和视频号，平台需要的网络和授权配置沿用下载器要求。
    output_path可指定本地保存位置，省略则保存到研究缓存。
    返回后台任务标识，用douyin_research_get_task查询；成功后result包含video_path、平台、
    标题、描述、话题和封面地址。需要文字时，再将video_path交给独立转写工具。
    """
    if not share_text.strip():
        raise WorkflowStepError("请提供视频链接或分享文字")
    run_id = f"download-{uuid4().hex}"
    directory = PROJECT_CACHE_ROOT / "douyin_research" / run_id
    destination = output_path or str(directory / "video.mp4")
    result = submit_task(cache_dir=directory, run_id=run_id, step="download_video",
                         fn=lambda: download(share_text, destination))
    return {**result, "poll_tool": "douyin_research_get_task"}


def douyin_research_transcribe_video(media_path: str = "", language: str = "zh",
                                    transcription_path: str = "", corrected_text: str = "") -> dict:
    """把本地音视频转成文字，并接收宿主完成的错别字和标点校对结果，不下载、不写数据库。

    第一步传media_path（可使用下载结果中的video_path）和language，启动专用语音识别任务。
    用douyin_research_get_task查询，成功后读取result中的raw_text、correction_prompt及transcription_path。
    宿主按correction_prompt阅读全文，只修正错别字与标点，不改写、不删减。
    第二步再次调用本工具，只传原任务返回的transcription_path和完整corrected_text，
    保存校对后的文字并返回text_path；这一步不会再次识别视频，识别原文仍然保留。
    MCP不调用通用文本模型，后台识别完成不代表宿主校对已经完成。
    """
    if transcription_path:
        if media_path:
            raise WorkflowStepError("保存校对结果时只提供转写记录路径和校对文字")
        return save_corrected_transcription(transcription_path, corrected_text)
    if not media_path.strip() or corrected_text:
        raise WorkflowStepError("首次转写请提供本地视频路径；校对文字须与转写记录路径一起提交")
    run_id = f"transcribe-{uuid4().hex}"
    directory = PROJECT_CACHE_ROOT / "douyin_research" / run_id
    result = submit_task(cache_dir=directory, run_id=run_id, step="transcribe_video",
                         fn=lambda: transcribe_media(media_path, language, directory))
    return {**result, "poll_tool": "douyin_research_get_task"}
