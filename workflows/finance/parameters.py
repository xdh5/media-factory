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
from workflows.finance.production_config import DEFAULT_PRODUCTION_CONFIG, IMAGE_MOTION_EFFECTS, VIDEO_SIZE
VIDEO_RADIO = "16:9"
CONTENT_KIND = "finance"
AUTOMATION_DAILY_OUTPUT_COUNT = 1

# 正文在两类必做改动（品牌替换、连载指涉改写）之外允许措辞级改写。
# 原稿入库前已补标点并修正错别字，制作时视为文字和标点正确。
# 但大结构与信息量必须与原稿一致；
# 正文每行对应一个分镜，字幕显示层按词边界换行。
ARTICLE_MAX_LINE_LENGTH = 60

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
