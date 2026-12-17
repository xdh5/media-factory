"""财经生产参数、运行目录和资源位置。"""

from pathlib import Path

from tools.publishing.production_dates import (
    BEIJING_TIMEZONE as BEIJING_TIMEZONE,
)
from tools.publishing.production_dates import (
    normalize_publish_date as normalize_publish_date,
)
from tools.publishing.production_dates import (
    production_run_id as production_run_id,
)
from tools.publishing.production_dates import (
    publish_date_from_run_id as publish_date_from_run_id,
)

MCP_ID = "finance"
SOURCE_COLLECTION_CODE = "finance"
SOURCE_RESERVATION_MINUTES = 120
DRAFT_FILE_NAME = "draft.json"
STORYBOARD_CONTEXT_FILE_NAME = "storyboard-context.json"
STORYBOARD_TEXT_FILE_NAME = "storyboard.txt"

TOPIC_DEDUPLICATION_DAYS = 30
VIDEO_SIZE = "1920x1080"
VIDEO_RADIO = "16:9"
# 仅用于 Pexels 实拍镜头，0 保留原画面，1 使用完整磨砂效果。
PEXELS_FROST_OPACITY = 0.05
CONTENT_KIND = "finance"
FINANCE_PUBLICATION_TIMES = ("12:00", "18:00")
AUTOMATION_DAILY_OUTPUT_COUNT = len(FINANCE_PUBLICATION_TIMES)

ARTICLE_MAX_LINE_LENGTH = 60
SUBTITLE_PAGE_LENGTH = 15

# 财经生产参数由 workflow 统一维护。
DEFAULT_PRODUCTION_CONFIG = {
    "tts_config": {
        "voice": "fish:bc9e47fd83a04010ad6617ed54b92ee3",
        "rate": "+0%",
    },
    "production_config": {
        "bgm_path": "tools/video/static/bgm/nothing_to_fare.mp3",
        "bgm_gain": 0.168,
        "intro": "slide_in_shutter",
        "shot_stickers": ["rec", "brand_footer"],
    },
}





def production_dirs(run_id: str, content_part: int = 1) -> tuple[Path, Path]:
    """本次生产目录：(cache_dir, output_dir)。

    同一天第二条及以后（content_part >= 2）使用 run-YYYYMMDD-partN 后缀目录；
    run_id 本身保持 run-YYYYMMDD，供 D1 唯一键 (run_id, content_part) 使用。
    """
    rid = str(run_id).strip()
    part = int(content_part or 1)
    suffix = "" if part <= 1 else f"-part{part}"
    return (
        Path("cache") / MCP_ID / f"{rid}{suffix}",
        Path("cache/output") / MCP_ID / f"{rid}{suffix}",
    )
