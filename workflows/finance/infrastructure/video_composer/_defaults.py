"""财经视频从首镜开始使用统一的字幕版式。"""

from __future__ import annotations

# 正文字幕居中，逐字从左到右扫过金黄色。
DEFAULT_SUBTITLE_STYLE = {
    "preset": "karaoke", "highlight_color": "#FFD54A", "canvas_width_ratio": 0.97,
}

DEFAULT_SUBTITLE_POSITION = {"alignment": 5, "margin_vertical_ratio": 0}
