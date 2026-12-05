"""按记录选择成片并确定明确的下载位置，不包含业务版本和文件名规则。"""

from pathlib import Path
from urllib.parse import unquote, urlparse


def select_outputs(records: list[dict], content_kinds: list[str]) -> list[dict]:
    """合并同一成片的来源记录，保留全部已有标识供发布查重。"""
    grouped = {}
    for record in records:
        if record["content_kind"] not in content_kinds:
            continue
        key = record["business_line"], record["run_id"], record["content_kind"], int(record.get("content_part") or 1)
        grouped.setdefault(key, []).append(record)
    selected = []
    for rows in grouped.values():
        available = [row for row in rows if row.get("r2_url") or
                     (row.get("local_path") and Path(row["local_path"]).is_file())]
        if not available:
            continue
        row = max(available, key=lambda value: bool(value.get("r2_url")))
        selected.append({**row, "publication_id_aliases": list(dict.fromkeys(value["production_id"] for value in rows))})
    return sorted(selected, key=lambda row: (row["run_id"], row["content_kind"], int(row.get("content_part") or 1)))


def output_asset(record: dict, directory: Path) -> tuple[Path, list[dict]]:
    """复用记录中已有文件，缺失时按记录中的远端地址下载。"""
    local_path = record.get("local_path")
    if local_path and Path(local_path).is_file():
        return Path(local_path).resolve(), []
    key = unquote(urlparse(record["r2_url"]).path.lstrip("/"))
    if not key or key.endswith("/"):
        raise ValueError("成片地址缺少文件名")
    destination = directory / Path(key).name
    return destination, [{"object_key": key, "destination_path": str(destination),
                          "parameter": "file", "overwrite": False}]
