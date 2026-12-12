"""视频内置资源目录与配置路径解析。"""

from pathlib import Path

VIDEO_STATIC_DIRECTORY = Path(__file__).resolve().parent / "static"
VIDEO_FONT_DIRECTORY = VIDEO_STATIC_DIRECTORY / "font"
VIDEO_SFX_DIRECTORY = VIDEO_STATIC_DIRECTORY / "sfx"


def resolve_video_resource_path(value: str | Path) -> Path:
    """内置资源按安装位置解析，自定义路径按当前工作目录解析。"""
    path = Path(value)
    resource_prefix = Path("tools/video/static")
    if not path.is_absolute() and path.is_relative_to(resource_prefix):
        return VIDEO_STATIC_DIRECTORY / path.relative_to(resource_prefix)
    return path.resolve()
