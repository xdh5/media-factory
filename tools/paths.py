"""工作目录保存可写数据，安装包保存静态资源。"""

import os
from importlib.metadata import distribution
from pathlib import Path

def package_resource_path(*parts: str) -> Path:
    """定位已安装业务包里的字体、模板和提示词等只读资源。"""
    return Path(distribution("media-factory").locate_file(Path(*parts)))


PROJECT_ROOT = Path(os.getenv("MEDIA_FACTORY_WORKSPACE", Path.cwd())).expanduser().resolve()
PROJECT_CACHE_ROOT = PROJECT_ROOT / "cache"
PROJECT_OUTPUT_ROOT = PROJECT_CACHE_ROOT / "output"
PROJECT_TMP_ROOT = PROJECT_CACHE_ROOT / "tmp"
PROJECT_STATIC_ROOT = package_resource_path("tools", "video", "static")
PROJECT_INTEGRATIONS_ROOT = PROJECT_ROOT / "integrations"
