"""字幕字体目录解析。"""

from pathlib import Path

from ._constants import SUBTITLE_FONT_DIRECTORY


def resolve_fontsdir() -> Path:
    """返回包内字幕字体目录。"""
    return SUBTITLE_FONT_DIRECTORY
