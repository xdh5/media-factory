"""通用发布执行所需的进程和平台配置。"""

import os
from pathlib import Path
from tools.paths import PROJECT_INTEGRATIONS_ROOT

MEDIA_PUBLISHER_EXECUTABLE_ENV = "MEDIA_PUBLISHER_EXECUTABLE"
MEDIA_PUBLISHER_DIR_ENV = "MEDIA_PUBLISHER_DIR"
MEDIA_PUBLISHER_TIMEOUT_SECONDS = int(os.getenv("MEDIA_PUBLISHER_TIMEOUT_SECONDS", "14520"))
MEDIA_PUBLISHER_PLATFORM_CODES = {"bilibili":"blbl", "douyin":"dy", "kuaishou":"ks", "toutiao":"tt", "wechat_channels":"sph"}
MEDIA_PUBLISHER_CODE_PLATFORMS = {
    **{value:key for key,value in MEDIA_PUBLISHER_PLATFORM_CODES.items()},
    "哔哩哔哩":"bilibili", "抖音":"douyin", "快手":"kuaishou", "头条":"toutiao", "头条号":"toutiao", "视频号":"wechat_channels",
}


def media_publisher_root() -> Path:
    """读取 Publisher 的安装目录。"""
    return Path(os.getenv(MEDIA_PUBLISHER_DIR_ENV) or PROJECT_INTEGRATIONS_ROOT / "media-publisher").resolve()


def media_publisher_executable() -> str:
    """读取用户指定的 Publisher 可执行文件。"""
    return os.getenv(MEDIA_PUBLISHER_EXECUTABLE_ENV, "").strip()
