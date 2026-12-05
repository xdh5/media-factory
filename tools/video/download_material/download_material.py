"""按下载地址保存素材，返回本地文件路径。"""

import subprocess
import tempfile
from pathlib import Path


def download_material(
    url: str,
    output_path: str | Path,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 600,
) -> str:
    """下载文件，不搜索素材或处理媒体内容。

    Args:
        url: 素材的 HTTP 或 HTTPS 下载地址。
        output_path: 本地保存路径，文件存在时覆盖。
        headers: 请求头，用于下载地址要求的鉴权等信息。
        timeout: 整次下载的最长秒数，默认 600 秒。

    Returns:
        下载完成后的本地文件绝对路径。
    """
    destination = Path(output_path).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".part", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        command = [
            "curl", "--location", "--fail", "--silent", "--show-error",
            "--proto", "=http,https", "--proto-redir", "=http,https",
            "--max-time", str(timeout), "--output", str(temporary),
        ]
        for name, value in (headers or {}).items():
            command.extend(["--header", f"{name}: {value}"])
        command.extend(["--url", url])
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout + 5)
        if result.returncode:
            raise RuntimeError(f"素材下载失败：{result.stderr.strip()}")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return str(destination)
