"""下载、转写并直接保存抖音研究原文。"""

from pathlib import Path

from media_factory_mcp.douyin_research.services.transcribe import transcribe
from media_factory_mcp.douyin_research.services.download_video import download
from workflows.finance.errors.exceptions import WorkflowStepError
from ..infrastructure.collection import save_transcribed_scripts


def collect_copy(share_text: str, cache_dir: str | Path, *, source: dict | None = None) -> dict:
    """保存单条作品原文，保留未校听状态，不生成财经定稿。"""
    root = Path(cache_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    downloaded = download(share_text, root / "video.mp4")
    if downloaded["platform"] != "抖音":
        raise WorkflowStepError("作品链接必须来自抖音")
    video_id = str(downloaded["video_id"])
    recognized = transcribe(downloaded["video_path"], language="zh", filename=f"抖音作品{video_id}")
    original = str(recognized.get("raw_text") or recognized.get("text") or "").strip()
    if not original:
        raise WorkflowStepError("作品转写为空，未写入数据库")
    metadata = source or {}
    record = {
        "aweme_id": video_id,
        "collection_code": "douyin_research",
        "collection_name": "抖音研究",
        "search_keyword": "author_homepage" if source else "direct_link",
        "search_rank": metadata.get("search_rank", 1),
        "author_name": metadata.get("author_name") or "未知作者",
        "published_at": metadata.get("published_at", ""),
        "caption": metadata.get("title") or downloaded.get("title") or "无文案",
        "transcript_raw": original,
        "aweme_url": f"https://www.douyin.com/video/{video_id}",
        "cover_url": metadata.get("cover_url") or downloaded.get("cover_url") or "",
    }
    saved = save_transcribed_scripts([record])
    return {"requested_count": 1, "collected_count": 1, "saved_count": saved["inserted_count"],
            "duplicate_count": saved["duplicate_count"], "completed": True, "records": [record],
            "transcription_status": "原始转写，未校听", "failures": []}
