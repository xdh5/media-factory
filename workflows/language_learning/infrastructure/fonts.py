"""提供语言工作流使用的 Noto 字体。"""

import shutil
import subprocess
from functools import lru_cache

from PIL import ImageFont


@lru_cache(maxsize=16)
def noto_font(language: str, size: int) -> ImageFont.FreeTypeFont:
    """按文字语言加载 Docker 中的 Noto Sans CJK 字体。"""
    family, font_language = {
        "zh": ("Noto Sans CJK SC", "zh"),
        "ko": ("Noto Sans CJK KR", "ko"),
        "ja": ("Noto Sans CJK JP", "ja"),
        "zh-TW": ("Noto Sans CJK TC", "zh-tw"),
    }.get(language, ("Noto Sans", language))
    fc_match = shutil.which("fc-match")
    if not fc_match:
        raise RuntimeError("找不到 fontconfig 的 fc-match，无法加载 Noto 字体")
    result = subprocess.run(
        [fc_match, "--format=%{family}|%{file}|%{index}", f"{family}:lang={font_language}:weight=bold"],
        check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout.strip()
    matched_family, filename, index = result.rsplit("|", 2)
    if "Noto Sans" not in matched_family or not filename:
        raise RuntimeError(f"系统未安装 {family} 字体")
    return ImageFont.truetype(filename, size=size, index=int(index or 0))
