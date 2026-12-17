"""按生产批次读取财经定稿，准备与发送共用同一套校验。"""

import json
from pathlib import Path

from .production_dates import publish_date_from_run_id


_ILLUSTRATIONS = [f"article-illustration-{i}.png" for i in range(1, 4)]
_COPY_FILES = {
    "douyin": ["publish-copy.txt"],
    "kuaishou": ["publish-copy.txt"],
    "wechat_channels": ["publish-copy.txt"],
    "toutiao": ["publish-copy.txt"],
    "bilibili": ["youtube-description.txt"],
    "youtube": ["youtube-description.txt"],
    "toutiao_article": ["toutiao-article.json", *_ILLUSTRATIONS],
    "toutiao_micro": ["micro-summary.txt"],
}


def _directory(record: dict) -> Path:
    publish_date_from_run_id(record["run_id"])
    return Path("cache/publishing") / record["run_id"] / "finance" / str(int(record["content_part"])) / "final-copy"


def finance_copy_assets(entry: dict) -> list[dict]:
    record = entry["record"]
    if record["business_line"] != "finance":
        return []
    directory = _directory(record)
    part = int(record["content_part"])
    remote = record["run_id"] + (f"-part{part}" if part > 1 else "")
    return [{"object_key": f"runs/finance/{remote}/{name}", "destination_path": str(directory / name),
             "overwrite": True} for name in ["manifest.json", *_COPY_FILES[entry["platform"]]]]


def _check_topics(copy: str, prefix: str, separator: str, tags: list, count: int) -> None:
    topics = [tag.lstrip("#") for tag in tags]
    if (not prefix.strip() or len(topics) != count or len(set(topics)) != count
            or any(not tag or len(tag.split()) != 1 for tag in topics)
            or not copy.startswith(prefix + separator)
            or copy[len(prefix + separator):].split(" ") != ["#" + tag for tag in topics]):
        raise ValueError(f"财经定稿正文或 {count} 个话题与清单不一致")


def _final_fields(directory: Path, manifest: dict, platform: str) -> dict:
    title = manifest["title"]
    path = directory / _COPY_FILES[platform][0]
    copy = path.read_text(encoding="utf-8").rstrip("\r\n")
    if platform == "toutiao_article":
        article = json.loads(copy)
        paragraphs = article["paragraphs"]
        if (article["title"] != title
                or [p["text"] for p in paragraphs] != [s.strip() for s in manifest["article"].splitlines() if s.strip()]
                or [p["image"] for p in paragraphs if p.get("image")] != _ILLUSTRATIONS):
            raise ValueError("头条文章标题、段落或插图与定稿不一致")
        return {"article_path": str(path.resolve())}
    if platform == "toutiao_micro":
        if not copy.strip() or copy != manifest["micro_summary"]:
            raise ValueError("微头条摘要与定稿不一致")
        return {"text": copy}

    if manifest.get("source_kind") == "rewrite" and platform in {"douyin", "kuaishou", "wechat_channels"}:
        if not manifest["short_title"].strip() or manifest["publish_copy"] != manifest["short_title"]:
            raise ValueError("财经整理稿发布文案须与定稿短标题一致")
        tags = []
    else:
        tags = manifest["hashtags"]
        _check_topics(manifest["publish_copy"], manifest["short_title"], " ", tags, 4)
    if platform in {"youtube", "bilibili"}:
        _check_topics(copy, manifest["youtube_description"].rstrip(), "\n\n", manifest["youtube_hashtags"], 10)
        if platform == "youtube":
            if not manifest.get("youtube_title"):
                raise ValueError("财经定稿缺少 youtube_title，请在制作阶段补齐后再发布")
            title = manifest["youtube_title"]
            _check_topics(title, manifest["title"], " ", tags, 4)
            return {"title": title, "description": copy}
    elif copy != manifest["publish_copy"]:
        raise ValueError("publish-copy.txt 与财经定稿清单不一致")
    fields = {"title": title, "description": copy, "tags": " ".join(tag.lstrip("#") for tag in tags)}
    if platform == "wechat_channels":
        fields["short_title"] = manifest["short_title"]
    return fields


def check_finance_copy(target: dict, record: dict, *, prepare: bool = False) -> None:
    """准备时只填入定稿字段，提交时逐项比对，禁止补写或覆盖。"""
    if record["business_line"] != "finance":
        return
    directory = _directory(record)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if (manifest["run_id"] != record["run_id"] or int(manifest["content_part"]) != int(record["content_part"])
            or not manifest["title"].strip() or manifest["title"] != record["title"]):
        raise ValueError("财经发布批次、分段或标题与定稿不一致")
    fields = _final_fields(directory, manifest, target["platform"])
    for key in ("title", "short_title", "bt2", "description", "tags", "article_path", "text"):
        if prepare and key not in target:
            continue
        if target.get(key) != fields.get(key):
            raise ValueError(f"财经 {target['platform']} 的 {key} 与定稿不一致，已阻止发布")
    if prepare:
        target.update(fields)
