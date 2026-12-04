"""作者风格档案的本地读写与默认选择。"""

import json
from datetime import datetime, timezone

from tools.paths import PROJECT_DATA_ROOT

STYLE_ROOT = PROJECT_DATA_ROOT / "douyin_research" / "author-styles"


def _default_author() -> str:
    path = STYLE_ROOT / "default.json"
    return json.loads(path.read_text(encoding="utf-8"))["author_id"] if path.is_file() else ""


def list_styles() -> dict:
    """列出本地已保存的作者档案。"""
    default = _default_author()
    records = []
    for path in sorted(STYLE_ROOT.glob("*/record.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        records.append({key: record[key] for key in (
            "author_id", "display_name", "profile_url", "profile_id", "updated_at",
        )} | {"sample_count": len(record["sample_manifest"]), "is_default": int(record["author_id"] == default)})
    return {"records": records, "storage_directory": str(STYLE_ROOT)}


def _resolve_author(author: str) -> dict:
    identity = author.strip() if author else _default_author()
    if not identity:
        raise ValueError("尚未设置本地默认作者，请先保存档案并设置默认作者")
    matches = [record for record in list_styles()["records"]
               if identity in {record["author_id"], record["profile_url"], record["profile_id"]}
               or identity.lstrip("@") == record["display_name"].lstrip("@")]
    if len(matches) != 1:
        raise ValueError("本地作者档案不存在或昵称不唯一，请使用作者主页或风格标识")
    return matches[0]


def get_style(author: str = "") -> dict:
    """读取本地元数据、风格档案、分析报告和写作技能。"""
    selected = _resolve_author(author)
    directory = STYLE_ROOT / selected["profile_id"]
    record = json.loads((directory / "record.json").read_text(encoding="utf-8"))
    profile_path = directory / "references" / "style_profile.yaml"
    skill_path = directory / "SKILL.md"
    report_path = directory / "analysis-report.md"
    return {**record, "is_default": selected["is_default"],
            "style_profile": json.loads(profile_path.read_text(encoding="utf-8")),
            "analysis_report": report_path.read_text(encoding="utf-8"),
            "writing_skill": skill_path.read_text(encoding="utf-8"),
            "profile_path": str(profile_path), "skill_path": str(skill_path), "report_path": str(report_path)}


def set_default(author: str) -> dict:
    """在本地记录默认作者。"""
    selected = _resolve_author(author)
    (STYLE_ROOT / "default.json").write_text(
        json.dumps({"author_id": selected["author_id"]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    return get_style()


def save_local_style(record: dict, *, make_default: bool = False) -> dict:
    """将已校验的蒸馏结果写入本地目录，原文样本不另存库。"""
    profile_id = record["style_profile"]["profile_id"]
    directory = STYLE_ROOT / profile_id
    reference = directory / "references"
    reference.mkdir(parents=True, exist_ok=True)
    record_path = directory / "record.json"
    now = datetime.now(timezone.utc).isoformat()
    created_at = json.loads(record_path.read_text(encoding="utf-8"))["created_at"] if record_path.exists() else record.get("created_at", now)
    metadata = {key: record[key] for key in ("author_id", "display_name", "profile_url", "sample_manifest")}
    metadata.update(profile_id=profile_id, created_at=created_at, updated_at=now)
    (reference / "style_profile.yaml").write_text(
        json.dumps(record["style_profile"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    (directory / "SKILL.md").write_text(record["writing_skill"], encoding="utf-8")
    (directory / "analysis-report.md").write_text(record["analysis_report"], encoding="utf-8")
    record_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if make_default:
        return set_default(record["author_id"])
    return get_style(record["author_id"])
