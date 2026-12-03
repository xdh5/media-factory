"""按完整案例校验并存取作者风格；内容分析和写作由宿主执行。"""

import hashlib
import json
import re

from tools.database.client import _request
from tools.paths import PROJECT_DATA_ROOT
from tools.resources import package_resource_path


DIMENSIONS = ("title_craft", "opening_craft", "rhythm", "language_style", "ending_craft")


def tag_sample(record):
    """从原始发布文案读取话题，保留出现顺序，不根据正文补造。"""
    metadata = record["metadata"]
    for field in ("source_title", "description", "title"):
        value = metadata.get(field)
        if isinstance(value, str):
            tags = list(dict.fromkeys(re.findall(r"#([^\s#]+)", value)))
            if tags:
                return {"case_id": record["id"], "field": f"metadata.{field}", "raw_text": value, "tags": tags}
    values = metadata.get("hashtags")
    if isinstance(values, list) and values and all(isinstance(value, str) for value in values):
        tags = list(dict.fromkeys(value.strip().lstrip("#") for value in values if value.strip().lstrip("#")))
        return {"case_id": record["id"], "field": "metadata.hashtags", "raw_text": values, "tags": tags}
    return {"case_id": record["id"], "field": None, "raw_text": None, "tags": []}


def _prompt(name):
    return package_resource_path("media_factory_mcp", "finance", "prompts", name).read_text(encoding="utf-8")


def read_methodology(name):
    if name not in {"analysis-framework", "style-profile-schema", "writing-skill-template"}:
        raise ValueError("请选择 analysis-framework、style-profile-schema 或 writing-skill-template")
    return _prompt(f"style-alchemy/{name}.md")


def load_samples(author, case_ids=None, limit=40):
    if not author.strip() or not 5 <= limit <= 50:
        raise ValueError("须指定作者，样本上限为5到50篇")
    rows, cursor = [], ""
    while True:
        page = _request("GET", "/v1/finance-writing-cases", query={"author": author.strip(), "limit": 50, "cursor": cursor, "full": "1"})
        rows.extend(page["records"])
        cursor = page["next_cursor"]
        if not cursor:
            break
    if case_ids:
        selected = set(case_ids)
        rows = [row for row in rows if row["id"] in selected]
        if {row["id"] for row in rows} != selected:
            raise ValueError("所选案例不属于本次作者或不存在")
    if len(rows) < 5:
        raise ValueError(f"该作者只有{len(rows)}篇案例，至少需要5篇完整样本")
    identities = set()
    for record in rows:
        metadata = record["metadata"]
        identity = metadata.get("source_profile_url") or metadata.get("sec_user_id")
        if not identity:
            raise ValueError(f"案例{record['id']}缺少作者主页或账号ID")
        identities.add(identity.rstrip("/"))
    if len(identities) != 1:
        raise ValueError("名称对应多个作者，请使用具体主页或账号ID")
    identity = identities.pop()
    records = sorted(rows, key=lambda row: row["id"], reverse=True)[:limit]
    metadata = records[0]["metadata"]
    display_name = metadata.get("author_name") or metadata.get("author") or author
    profile_id = "author-" + hashlib.sha256(identity.encode()).hexdigest()[:12]
    manifest = [{"case_id": row["id"], "title": row["title"],
                 "content_sha256": hashlib.sha256(row["content"].encode()).hexdigest(),
                 "tag_source_sha256": hashlib.sha256(json.dumps(tag_sample(row), ensure_ascii=False, sort_keys=True).encode()).hexdigest()} for row in records]
    return {"author_id": identity, "display_name": display_name, "profile_url": metadata.get("source_profile_url") or identity,
            "profile_id": profile_id, "sample_count": len(records), "sample_manifest": manifest, "samples": records}


def prepare_style(author, case_ids=None, limit=40):
    result = load_samples(author, case_ids, limit)
    return {**result, "tag_samples": [tag_sample(row) for row in result["samples"]],
            "instructions": _prompt("author-style-distillation.md"),
            "methodology": json.loads(_prompt("style-alchemy/source.json")),
            "references": [f"finance://author-style/{name}" for name in ("analysis-framework", "style-profile-schema", "writing-skill-template")],
            "sample_quality": "少于15篇时按现有样本标注局限；ASR状态保留，不声称逐条校听"}


def save_style(author, case_ids, style_profile, analysis_report, writing_skill, make_default=False):
    if not case_ids or len(case_ids) != len(set(case_ids)):
        raise ValueError("须提交本次实际阅读且不重复的案例ID")
    prepared = load_samples(author, case_ids, 50)
    profile = dict(style_profile)
    if profile.get("profile_id") != prepared["profile_id"] or profile.get("sample_count") != prepared["sample_count"]:
        raise ValueError("风格标识和样本数须与准备结果一致")
    if profile.get("source_manifest") != prepared["sample_manifest"]:
        raise ValueError("样本内容已变化或未提交准备时的来源指纹，请重新准备")
    if any(not isinstance(profile.get(name), dict) or not profile[name] for name in DIMENSIONS):
        raise ValueError("风格档案须包含五个完整分析维度")
    samples = {row["id"]: row for row in prepared["samples"]}
    evidence = profile.get("evidence", [])
    for item in evidence:
        field = item.get("field", "content")
        if (item.get("dimension") not in DIMENSIONS or field not in {"title", "content"}
                or not item.get("quote") or item["quote"] not in samples.get(item.get("case_id"), {}).get(field, "")):
            raise ValueError("风格依据须引用本次样本中的连续原文")
    for dimension in DIMENSIONS:
        if len({item["case_id"] for item in evidence if item["dimension"] == dimension}) < 2:
            raise ValueError(f"{dimension}至少需要两篇不同案例的原文依据")
    if "tag_craft" in profile:
        craft = profile["tag_craft"]
        sources = {row["id"]: tag_sample(row) for row in prepared["samples"]}
        available = sum(bool(row["tags"]) for row in sources.values())
        if craft.get("sample_count") != len(samples) or craft.get("tagged_sample_count") != available:
            raise ValueError("标签样本数须与原始发布文案一致")
        seen = set()
        for item in craft.get("evidence", []):
            source = sources.get(item.get("case_id"))
            if not source or not source["tags"] or item.get("field") != source["field"] or item.get("tags") != source["tags"]:
                raise ValueError("标签依据须与本次案例原始话题及顺序一致")
            seen.add(item["case_id"])
        if len(seen) < min(2, available):
            raise ValueError("标签规律至少需要两篇有原始话题的案例依据；不足时如实记录")
    name = f"write-as-{prepared['profile_id']}"
    if not writing_skill.startswith("---\n") or f"name: {name}\n" not in writing_skill or "references/style_profile.yaml" not in writing_skill:
        raise ValueError("写作Skill须包含正确名称的frontmatter并读取风格档案")
    if not analysis_report.strip():
        raise ValueError("分析报告不能为空")
    profile.update(display_name=prepared["display_name"], schema_version="1.0")
    profile["methodology"] = json.loads(_prompt("style-alchemy/source.json"))
    profile["source_manifest"] = prepared["sample_manifest"]
    body = {key: prepared[key] for key in ("author_id", "display_name", "profile_url", "sample_manifest")}
    body.update(style_profile=profile, analysis_report=analysis_report, writing_skill=writing_skill, make_default=make_default)
    _request("POST", "/v1/finance-author-styles", body=body)
    return get_style(prepared["author_id"])


def _resolve_saved_author(author):
    records = _request("GET", "/v1/finance-author-styles")["records"]
    matches = [row for row in records if author in {row["author_id"], row["profile_url"], row["display_name"], row["display_name"].lstrip("@")}
               or author.lstrip("@") == row["display_name"].lstrip("@")]
    if len(matches) != 1:
        raise ValueError("作者风格不存在或名称不唯一，请先准备并保存，或传入具体主页")
    return matches[0]["author_id"]


def get_style(author=""):
    query = {"author_id": _resolve_saved_author(author)} if author else {"default": "1"}
    record = _request("GET", "/v1/finance-author-styles", query=query)["record"]
    directory = PROJECT_DATA_ROOT / "finance" / "author-styles" / record["style_profile"]["profile_id"]
    reference = directory / "references"
    reference.mkdir(parents=True, exist_ok=True)
    # JSON 是合法的 YAML 1.2 文档，保持存储和导出使用同一份结构。
    (reference / "style_profile.yaml").write_text(json.dumps(record["style_profile"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (directory / "SKILL.md").write_text(record["writing_skill"], encoding="utf-8")
    (directory / "analysis-report.md").write_text(record["analysis_report"], encoding="utf-8")
    return {**record, "skill_path": str(directory / "SKILL.md"), "profile_path": str(reference / "style_profile.yaml"),
            "report_path": str(directory / "analysis-report.md")}


def writing_context(author=""):
    record = get_style(author)
    return {**record, "instructions": _prompt("editorial-write.md"),
            "metadata_instructions": _prompt("editorial-metadata.md"),
            "mode": "write", "message": "宿主读取写作Skill和风格档案后，结合本次主题与原稿独立写作；MCP不调用模型"}
