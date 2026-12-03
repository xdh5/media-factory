"""语言学习成片交付清单与 R2 产物登记。"""

from __future__ import annotations
import json
from pathlib import Path
from tools.r2_files import upload_file, upload_manifest
from tools.database.production_records import commit_production_outputs
from tools.database.topic_history import record_topic_usage as commit_topic
from workflows.language_learning.config import WORKFLOW_ID, video_content_kind, video_production_id
from tools.database._constants import DEFAULT_DEDUPLICATION_DAYS, DEFAULT_WORD_HISTORY_DAYS
from workflows.language_learning.errors.exceptions import PublishError
from workflows.language_learning.config import target_language_from_mode, language_name
from workflows.language_learning.steps.packs import build_database_word_entries

PUBLISH_MANIFEST_FILENAME = "publish-manifest.json"


def build_video_title(
    mode: str,
    topic: str,
    words: list[dict],
    video_format: str,
    run_id: str = "",
) -> str:
    """按教学语言生成标题，原版与问答版沿用同一标题。"""
    language = target_language_from_mode(mode)
    if language == "zh":
        return f"{len(words)} Essential {topic.strip().title()} Words in Chinese"
    name = language_name(language)
    return f"{name}｜{words[0]['chinese']}的{name}怎么说？"



def _normalized_tags(tags: list[str]) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        name = str(tag or "").strip().lstrip("#")
        key = name.casefold()
        if name and key not in seen:
            seen.add(key)
            names.append(name)
    return names


def _hashtags(tags: list[str]) -> str:
    return " ".join(f"#{name}" for name in _normalized_tags(tags))


def _video_parts(video: dict, *, empty_error: str) -> list[dict]:
    parts = []
    for index, part in enumerate(video.get("video_parts") or [], 1):
        path = Path(part["output_path"]).resolve()
        if not path.is_file():
            raise PublishError(f"待发布视频不存在：{path}")
        parts.append({
            "content_part": int(part.get("part") or index),
            "output_path": str(path),
            "title": part["title"],
            "word_start": part.get("word_start"),
            "word_end": part.get("word_end"),
            "duration": part.get("duration"),
        })
    if not parts:
        raise PublishError(empty_error)
    return parts


def _video_format(payload: dict) -> str:
    return str(payload.get("video_format") or "standard").strip() or "standard"


def _item_key(item: dict) -> str:
    return f"{item.get('learning_mode') or ''}:{_video_format(item)}"


def attach_publish_manifest(video_result: dict, words_by_mode: dict, publish_config: dict[str, dict]) -> dict:
    """给成片补上交付清单；这里只记录内容元数据，不包含平台和账号路由。"""
    topic = str(video_result.get("topic") or "").strip()
    delivery_items = []
    for video in video_result.get("videos") or []:
        mode = str(video.get("learning_mode") or "")
        video_format = _video_format(video)
        config = publish_config[mode]
        parts = _video_parts(video, empty_error=f"{mode} 没有可发布的视频文件")
        title = parts[0]["title"]
        delivery_items.append({
            "learning_mode": mode,
            "video_format": video_format,
            "title": title,
            "tags": list(config.get("tags") or []),
            "short_title": str(config.get("short_title") or title),
            "videos": parts,
        })
    if not delivery_items:
        return {**video_result, "status": "done"}
    output_dir = Path(video_result["output_dir"]).resolve()
    manifest_path = output_dir / PUBLISH_MANIFEST_FILENAME
    kept_items = []
    new_keys = {
        f"{video.get('learning_mode') or ''}:{_video_format(video)}"
        for video in (video_result.get("videos") or [])
    }
    if manifest_path.is_file():
        previous = _load_manifest(manifest_path)
        for item in previous.get("items") or []:
            if _item_key(item) not in new_keys:
                kept_items.append(item)
    items = [*kept_items, *delivery_items]
    status = "produced"
    database_entries = build_database_word_entries(words_by_mode)
    minimum_new_words = max(1, (len(database_entries) + 1) // 2)
    manifest = {
        "status": status,
        "topic": topic,
        "run_id": video_result.get("run_id"),
        "publish_date": video_result.get("publish_date"),
        "production_source": video_result.get("production_source", "local_mcp"),
        "cache_dir": video_result.get("cache_dir"),
        "output_dir": str(output_dir),
        "items": items,
        "database_commit": {
            "workflow": WORKFLOW_ID,
            "publication_id": f"{WORKFLOW_ID}:{video_result.get('run_id')}",
            "run_id": video_result.get("run_id"),
            "topic": topic,
            "days": DEFAULT_DEDUPLICATION_DAYS,
            "history_days": DEFAULT_WORD_HISTORY_DAYS,
            "minimum_new_words": minimum_new_words,
            "entries": database_entries,
        },
    }
    if manifest["production_source"] == "local_mcp":
        manifest["database_commit_result"] = _commit_manifest_database(manifest)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        **video_result,
        "status": status,
        "manifest_path": str(manifest_path),
        "delivery_items": delivery_items,
    }


def _load_manifest(manifest_path: str | Path) -> dict:
    path = Path(manifest_path).resolve()
    if not path.is_file():
        raise PublishError(f"发布清单不存在：{path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PublishError(f"读取发布清单失败：{path}。{error}") from error
    if not isinstance(payload, dict) or not payload.get("items"):
        raise PublishError(f"发布清单无效：{path}")
    return payload


def upload_publish_assets_to_r2(
    manifest_path: str | Path,
    subject_sheet_path: str | Path | None = None,
    learning_modes: list[str] | None = None,
) -> dict:
    """上传语言成片、可选主题图和发布清单，并把公网地址写回本地清单。"""
    path = Path(manifest_path).resolve()
    manifest = _load_manifest(path)
    run_id = str(manifest.get("run_id") or "").strip()
    if not run_id:
        raise PublishError("发布清单缺少 run_id，无法生成 R2 对象路径")
    uploaded: list[dict] = []
    output_records = []
    production_source = str(manifest.get("production_source") or "local_mcp").strip()
    selected_modes = {str(value).strip() for value in (learning_modes or []) if str(value).strip()}
    for item in manifest.get("items") or []:
        mode = str(item.get("learning_mode") or "unknown").strip() or "unknown"
        if selected_modes and mode not in selected_modes:
            continue
        video_format = _video_format(item)
        content_kind = video_content_kind(mode, video_format)
        for index, video in enumerate(item.get("videos") or [], 1):
            index = int(video.get("content_part") or index)
            if video.get("video_url"):
                uploaded.append({"kind": "video", "source_name": Path(str(video.get("r2_key") or "")).name, "learning_mode": mode, "video_format": video_format, "url": video["video_url"], "key": video["r2_key"]})
                continue
            video_path = Path(str(video.get("output_path") or "")).resolve()
            stored = upload_file(
                video_path,
                f"runs/{WORKFLOW_ID}/{run_id}/{content_kind}/{index:02d}-{video_path.name}",
                content_type="video/mp4",
            )
            video["video_url"] = stored["url"]
            video["r2_key"] = stored["key"]
            uploaded.append({"kind": "video", "source_name": video_path.name, "learning_mode": mode, "video_format": video_format, **stored})
            output_records.append({
                    "production_id": video_production_id(production_source, run_id, mode, video_format, index),
                    "run_id": run_id,
                    "publish_date": str(manifest.get("publish_date") or "").strip(),
                    "business_line": WORKFLOW_ID,
                    "content_kind": content_kind,
                    "content_part": index,
                    "title": str(video.get("title") or item.get("title") or "").strip(),
                    "hashtags": _hashtags(list(item.get("tags") or [])),
                    "source": production_source,
                    "local_path": str(video_path) if production_source == "local_mcp" else None,
                    "r2_url": stored["url"],
                    "r2_expires_at": None,
                })
    if subject_sheet_path:
        sheet_path = Path(subject_sheet_path).resolve()
        suffix = sheet_path.suffix.lower()
        content_type = "image/png" if suffix == ".png" else "image/jpeg"
        stored = upload_file(
            sheet_path,
            f"runs/{WORKFLOW_ID}/{run_id}/subject-sheet{suffix or '.png'}",
            content_type=content_type,
        )
        manifest["subject_sheet_url"] = stored["url"]
        manifest["subject_sheet_r2_key"] = stored["key"]
        uploaded.append({"kind": "subject_sheet", "source_name": sheet_path.name, **stored})
    manifest["r2_uploaded"] = True
    manifest["production_outputs"] = commit_production_outputs(output_records) if output_records else []
    if production_source == "github_workflow":
        manifest["database_commit_result"] = _commit_manifest_database(manifest)
    stored_manifest = upload_manifest(
        path, manifest, f"runs/{WORKFLOW_ID}/{run_id}/publish-manifest.json",
    )
    uploaded.append({"kind": "manifest", "source_name": PUBLISH_MANIFEST_FILENAME, **stored_manifest})
    delivery_manifest = {
        "workflow": WORKFLOW_ID,
        "run_id": run_id,
        "topic": str(manifest.get("topic") or ""),
        "publish_date": str(manifest.get("publish_date") or ""),
        "r2_files": [
            {
                "source_name": str(item.get("source_name") or ""),
                "key": item.get("key"),
                "url": item.get("url"),
                "kind": item.get("kind"),
            }
            for item in uploaded
        ],
    }
    delivery_path = path.parent / "r2-manifest.json"
    delivery_path.write_text(json.dumps(delivery_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    stored_delivery = upload_file(
        delivery_path,
        f"runs/{WORKFLOW_ID}/{run_id}/r2-manifest.json",
        content_type="application/json",
    )
    return {
        "manifest_path": str(path),
        "manifest_url": stored_delivery["url"],
        "subject_sheet_url": manifest.get("subject_sheet_url"),
        "uploaded": [*uploaded, {"kind": "delivery_manifest", **stored_delivery}],
        "production_outputs": manifest["production_outputs"],
    }


def _commit_manifest_database(manifest: dict) -> dict:
    """成片产出成功后，幂等写入正式话题和实际词表。"""
    payload = manifest.get("database_commit")
    if not isinstance(payload, dict):
        raise PublishError("发布清单缺少 database_commit，无法写入正式内容历史")
    return commit_topic(
        str(payload.get("workflow") or ""),
        str(payload.get("topic") or ""),
        str(payload.get("publication_id") or ""),
        days=int(payload.get("days") or DEFAULT_DEDUPLICATION_DAYS),
        entries=list(payload.get("entries") or []),
        history_days=int(payload.get("history_days") or DEFAULT_WORD_HISTORY_DAYS),
        minimum_new_words=int(payload["minimum_new_words"]),
    )
