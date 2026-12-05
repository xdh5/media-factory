"""共用文件下载与本地复用，不决定业务素材和保存位置。"""

from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from mimetypes import guess_type
from pathlib import Path
from tools.cloudflare.r2_files import download_file, upload_file


def download_asset(object_key: str, destination_path: str | Path, *, overwrite: bool = True) -> dict:
    """下载指定对象；调用方明确允许复用时保留已有文件。"""
    destination = Path(destination_path).expanduser().resolve()
    if not overwrite and destination.is_file():
        return {"key": object_key, "path": str(destination), "size": destination.stat().st_size, "reused": True}
    return {**download_file(object_key, destination), "reused": False}


def download_assets(assets: list[dict]) -> list[dict]:
    """按清单下载文件，相同对象和目标路径在本次调用中只下载一次。"""
    selected, destinations = {}, {}
    for asset in assets:
        key = asset["object_key"], str(Path(asset["destination_path"]).expanduser().resolve())
        if key[1] in destinations and destinations[key[1]] != key[0]:
            raise ValueError("不同素材不能下载到同一个目标文件")
        destinations[key[1]] = key[0]
        previous = selected.get(key)
        selected[key] = {**asset, "overwrite": asset.get("overwrite", True) or bool(previous and previous.get("overwrite", True))}
    def download(asset):
        return download_asset(asset["object_key"], asset["destination_path"], overwrite=asset["overwrite"])
    with ThreadPoolExecutor(max_workers=4) as workers:
        return list(workers.map(download, selected.values()))


def upload_public_video(file_path: str) -> dict:
    """需要公开链接时上传本地视频，按文件内容生成稳定的存储键。"""
    source = Path(file_path).expanduser().resolve()
    content_type = guess_type(source.name)[0]
    if not content_type or not content_type.startswith("video/"):
        raise ValueError(f"无法识别视频文件类型：{source.name}")
    with source.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    return upload_file(source, f"publishing/assets/{digest}{source.suffix.lower()}", content_type=content_type)
